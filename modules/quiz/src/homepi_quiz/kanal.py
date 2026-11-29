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


class Kanal:
    def __init__(self) -> None:
        self._versionen: dict[uuid.UUID, int] = {}
        self._wecker: dict[uuid.UUID, asyncio.Event] = {}
        self._codes: dict[str, uuid.UUID] = {}

    def version(self, runde_id: uuid.UUID) -> int:
        return self._versionen.get(runde_id, 0)

    def merke(self, code: str, runde_id: uuid.UUID) -> None:
        """Welcher Code zu welcher Runde gehoert - Spieler-Endpunkte kennen
        nur den Code, die Leitung nur die Kennung."""
        self._codes[code.upper()] = runde_id

    def melden(self, runde_id: uuid.UUID) -> None:
        self._versionen[runde_id] = self.version(runde_id) + 1
        wecker = self._wecker.pop(runde_id, None)
        if wecker is not None:
            wecker.set()

    def melden_code(self, code: str) -> None:
        runde_id = self._codes.get(code.upper())
        if runde_id is not None:
            self.melden(runde_id)

    def vergessen(self, runde_id: uuid.UUID) -> None:
        self._versionen.pop(runde_id, None)
        wecker = self._wecker.pop(runde_id, None)
        if wecker is not None:
            wecker.set()
        for code in [c for c, r in self._codes.items() if r == runde_id]:
            del self._codes[code]

    async def naechste(self, runde_id: uuid.UUID, gesehen: int, *, warte: float) -> int:
        """Wartet, bis die Runde eine neuere Version als ``gesehen`` hat,
        hoechstens ``warte`` Sekunden. Liefert die Version - unveraendert,
        wenn nichts passiert ist (dann schickt der Stream ein Lebenszeichen)."""
        if self.version(runde_id) != gesehen:
            return self.version(runde_id)
        wecker = self._wecker.setdefault(runde_id, asyncio.Event())
        with contextlib.suppress(TimeoutError):
            await asyncio.wait_for(wecker.wait(), warte)
        return self.version(runde_id)


#: Der eine Kanal dieses Prozesses.
kanal = Kanal()
