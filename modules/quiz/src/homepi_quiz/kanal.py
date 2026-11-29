"""Benachrichtigung: eine Aenderung an einer Runde weckt alle offenen Streams.

Weder Fachlogik noch Datenbank - nur das Wecken. Die Streams schicken
daraufhin nur "es hat sich etwas geaendert"; den Stand holt sich jedes
Geraet ueber dieselben Endpunkte wie bisher, mit denselben Pruefungen.

Im Prozess, ohne Postgres-NOTIFY: Das Gateway laeuft mit einem Worker
(``WEB_CONCURRENCY`` = 1). Wer das erhoeht, bekommt Pushes nur noch
innerhalb eines Workers - die Geraete fragen deshalb zusaetzlich in einem
ruhigen Takt nach und verpassen hoechstens Sekunden, nie einen Stand.

Eine Versionsnummer je Runde statt eines blossen Weckrufs: Kommt eine
Aenderung, waehrend ein Stream gerade schickt statt wartet, steht sie beim
naechsten Warten als hoehere Version schon da und geht nicht verloren.
"""

from __future__ import annotations

import asyncio
import contextlib
import uuid
from collections import deque

#: So viele Reaktionen haelt der Kanal je Runde vor. Wer lange weg war,
#: bekommt die letzten paar, nicht hunderte auf einmal.
REAKTIONSPUFFER = 5


class Kanal:
    def __init__(self) -> None:
        self._versionen: dict[uuid.UUID, int] = {}
        self._wecker: dict[uuid.UUID, asyncio.Event] = {}
        self._codes: dict[str, uuid.UUID] = {}
        # Reaktionen: kein neuer Stand, nur ein kurzer Gruss an die Tafel.
        # Eigener Zaehler, damit die Handys deswegen nicht nachladen.
        self._reaktionen: dict[uuid.UUID, deque[tuple[int, str]]] = {}
        self._reaktionszaehler: dict[uuid.UUID, int] = {}
        self._letzte_reaktion: dict[uuid.UUID, float] = {}

    def version(self, runde_id: uuid.UUID) -> int:
        return self._versionen.get(runde_id, 0)

    def merke(self, code: str, runde_id: uuid.UUID) -> None:
        """Welcher Code zu welcher Runde gehoert - Spieler-Endpunkte kennen
        nur den Code, die Leitung nur die Kennung."""
        self._codes[code.upper()] = runde_id

    def melden(self, runde_id: uuid.UUID) -> None:
        self._versionen[runde_id] = self.version(runde_id) + 1
        self._wecken(runde_id)

    def _wecken(self, runde_id: uuid.UUID) -> None:
        wecker = self._wecker.pop(runde_id, None)
        if wecker is not None:
            wecker.set()

    def reaktionsstand(self, runde_id: uuid.UUID) -> int:
        return self._reaktionszaehler.get(runde_id, 0)

    def reagieren(self, runde_id: uuid.UUID, zeichen: str) -> None:
        nummer = self.reaktionsstand(runde_id) + 1
        self._reaktionszaehler[runde_id] = nummer
        self._reaktionen.setdefault(runde_id, deque(maxlen=REAKTIONSPUFFER)).append(
            (nummer, zeichen)
        )
        self._wecken(runde_id)

    def reaktionen_seit(self, runde_id: uuid.UUID, seit: int) -> list[str]:
        return [z for n, z in self._reaktionen.get(runde_id, ()) if n > seit]

    def letzte_reaktion(self, spieler_id: uuid.UUID) -> float | None:
        return self._letzte_reaktion.get(spieler_id)

    def reaktion_merken(self, spieler_id: uuid.UUID, zeit: float) -> None:
        self._letzte_reaktion[spieler_id] = zeit

    def melden_code(self, code: str) -> None:
        runde_id = self._codes.get(code.upper())
        if runde_id is not None:
            self.melden(runde_id)

    def vergessen(self, runde_id: uuid.UUID) -> None:
        self._versionen.pop(runde_id, None)
        self._reaktionen.pop(runde_id, None)
        self._reaktionszaehler.pop(runde_id, None)
        self._wecken(runde_id)
        for code in [c for c, r in self._codes.items() if r == runde_id]:
            del self._codes[code]

    async def naechste(
        self, runde_id: uuid.UUID, gesehen: int, *, warte: float, reaktion: int | None = None
    ) -> int:
        """Wartet, bis die Runde eine neuere Version als ``gesehen`` hat,
        hoechstens ``warte`` Sekunden. Liefert die Version - unveraendert,
        wenn nichts passiert ist (dann schickt der Stream ein Lebenszeichen).

        Mit ``reaktion`` (dem zuletzt gesehenen Reaktionsstand) weckt auch
        eine neue Reaktion - nur fuer die Tafel, die sie zeigt."""

        def neu() -> bool:
            return self.version(runde_id) != gesehen or (
                reaktion is not None and self.reaktionsstand(runde_id) != reaktion
            )

        uhr = asyncio.get_running_loop()
        ende = uhr.time() + warte
        # Eine Schleife: Eine Reaktion weckt auch Streams, die keine wollen -
        # die warten dann weiter, aber nicht laenger als ``warte``.
        while not neu() and (rest := ende - uhr.time()) > 0:
            wecker = self._wecker.setdefault(runde_id, asyncio.Event())
            with contextlib.suppress(TimeoutError):
                await asyncio.wait_for(wecker.wait(), rest)
        return self.version(runde_id)


#: Der eine Kanal dieses Prozesses.
kanal = Kanal()
