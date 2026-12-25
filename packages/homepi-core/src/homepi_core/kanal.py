"""Weckkanal: Eine Aenderung an einem Raum weckt alle offenen Streams.

Ein *Raum* ist, was mehrere Geraete gemeinsam ansehen: eine Quizrunde, ein
Spieltisch. Weder Fachlogik noch Datenbank - nur das Wecken. Die Streams
schicken daraufhin nur "es hat sich etwas geaendert"; den Stand holt sich
jedes Geraet ueber dieselben Endpunkte wie sonst, mit denselben Pruefungen.
Verdeckte Information (die eigenen Schiffe, die eigene Antwort) geht so nie
ueber den Stream.

Im Prozess, ohne Postgres-NOTIFY: Das Gateway laeuft mit einem Worker
(``WEB_CONCURRENCY`` = 1). Wer das erhoeht, bekommt Pushes nur noch
innerhalb eines Workers - die Geraete fragen deshalb zusaetzlich in einem
ruhigen Takt nach und verpassen hoechstens Sekunden, nie einen Stand.

Eine Versionsnummer je Raum statt eines blossen Weckrufs: Kommt eine
Aenderung, waehrend ein Stream gerade schickt statt wartet, steht sie beim
naechsten Warten als hoehere Version schon da und geht nicht verloren.

Die Oberflaeche dazu ist ``useLive`` in ``src/module/gemeinsam/live.ts``.
"""

from __future__ import annotations

import asyncio
import contextlib
import uuid
from collections.abc import AsyncIterator, Callable
from typing import Protocol

#: So lange haelt der Browser nach einem Abriss Abstand, bevor er neu verbindet.
WIEDERVERBINDEN_MS = 2000


class Weckkanal:
    def __init__(self) -> None:
        self._versionen: dict[uuid.UUID, int] = {}
        self._wecker: dict[uuid.UUID, asyncio.Event] = {}
        self._codes: dict[str, uuid.UUID] = {}

    def version(self, raum: uuid.UUID) -> int:
        return self._versionen.get(raum, 0)

    def merke(self, code: str, raum: uuid.UUID) -> None:
        """Welcher Code zu welchem Raum gehoert - Endpunkte ohne Konto kennen
        oft nur den Code."""
        self._codes[code.upper()] = raum

    def melden(self, raum: uuid.UUID) -> None:
        self._versionen[raum] = self.version(raum) + 1
        self.wecken(raum)

    def melden_code(self, code: str) -> None:
        raum = self._codes.get(code.upper())
        if raum is not None:
            self.melden(raum)

    def wecken(self, raum: uuid.UUID) -> None:
        """Alle Wartenden aufwecken, ohne die Version zu erhoehen - fuer
        Unterklassen, die auf mehr warten als auf einen neuen Stand."""
        wecker = self._wecker.pop(raum, None)
        if wecker is not None:
            wecker.set()

    def vergessen(self, raum: uuid.UUID) -> None:
        self._versionen.pop(raum, None)
        self.wecken(raum)
        for code in [c for c, r in self._codes.items() if r == raum]:
            del self._codes[code]

    async def warten(self, raum: uuid.UUID, neu: Callable[[], bool], *, warte: float) -> None:
        """Wartet, bis ``neu()`` wahr ist, hoechstens ``warte`` Sekunden.

        Eine Schleife: Ein Wecken, das diesen Wartenden nicht betrifft, laesst
        ihn weiter warten - aber nie laenger als ``warte``."""
        uhr = asyncio.get_running_loop()
        ende = uhr.time() + warte
        while not neu() and (rest := ende - uhr.time()) > 0:
            wecker = self._wecker.setdefault(raum, asyncio.Event())
            with contextlib.suppress(TimeoutError):
                await asyncio.wait_for(wecker.wait(), rest)

    async def naechste(self, raum: uuid.UUID, gesehen: int, *, warte: float) -> int:
        """Wartet, bis der Raum eine neuere Version als ``gesehen`` hat.
        Liefert die Version - unveraendert, wenn nichts passiert ist."""
        await self.warten(raum, lambda: self.version(raum) != gesehen, warte=warte)
        return self.version(raum)


class _Anfrage(Protocol):
    async def is_disconnected(self) -> bool: ...


async def ereignisse(
    anfrage: _Anfrage,
    kanal: Weckkanal,
    raum: uuid.UUID,
    *,
    dauer: float,
    lebenszeichen: float,
) -> AsyncIterator[str]:
    """Server-Sent Events: nur "es hat sich etwas geaendert" mit Version.

    Das erste Ereignis kommt sofort: Nach einem Wiederverbinden holt das
    Geraet so nach, was es verpasst hat. Nach ``dauer`` Sekunden endet der
    Strom von selbst, der Browser verbindet neu - so bleibt keine Verbindung
    ewig haengen, die der Proxy laengst vergessen hat.
    """
    uhr = asyncio.get_running_loop()
    ende = uhr.time() + dauer
    gesehen = kanal.version(raum)
    yield f"retry: {WIEDERVERBINDEN_MS}\nevent: stand\ndata: {gesehen}\n\n"
    while (rest := ende - uhr.time()) > 0:
        if await anfrage.is_disconnected():
            return
        neu = await kanal.naechste(raum, gesehen, warte=min(lebenszeichen, rest))
        if neu != gesehen:
            gesehen = neu
            yield f"event: stand\ndata: {gesehen}\n\n"
        else:
            yield ": lebenszeichen\n\n"
