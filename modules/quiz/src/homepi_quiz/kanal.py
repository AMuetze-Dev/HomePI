"""Benachrichtigung: eine Aenderung an einer Runde weckt alle offenen Streams.

Das Wecken selbst ist der ``Weckkanal`` aus ``homepi_core.kanal`` - dort steht,
warum im Prozess und warum mit Versionsnummer. Hier kommen nur die Reaktionen
dazu: kein neuer Stand, nur ein kurzer Gruss an die Tafel.
"""

from __future__ import annotations

import uuid
from collections import deque

from homepi_core.kanal import Weckkanal

#: So viele Reaktionen haelt der Kanal je Runde vor. Wer lange weg war,
#: bekommt die letzten paar, nicht hunderte auf einmal.
REAKTIONSPUFFER = 5


class Kanal(Weckkanal):
    def __init__(self) -> None:
        super().__init__()
        # Eigener Zaehler, damit die Handys wegen einer Reaktion nicht nachladen.
        self._reaktionen: dict[uuid.UUID, deque[tuple[int, str]]] = {}
        self._reaktionszaehler: dict[uuid.UUID, int] = {}
        self._letzte_reaktion: dict[uuid.UUID, float] = {}

    def reaktionsstand(self, runde_id: uuid.UUID) -> int:
        return self._reaktionszaehler.get(runde_id, 0)

    def reagieren(self, runde_id: uuid.UUID, zeichen: str) -> None:
        nummer = self.reaktionsstand(runde_id) + 1
        self._reaktionszaehler[runde_id] = nummer
        self._reaktionen.setdefault(runde_id, deque(maxlen=REAKTIONSPUFFER)).append(
            (nummer, zeichen)
        )
        self.wecken(runde_id)

    def reaktionen_seit(self, runde_id: uuid.UUID, seit: int) -> list[str]:
        return [z for n, z in self._reaktionen.get(runde_id, ()) if n > seit]

    def letzte_reaktion(self, spieler_id: uuid.UUID) -> float | None:
        return self._letzte_reaktion.get(spieler_id)

    def reaktion_merken(self, spieler_id: uuid.UUID, zeit: float) -> None:
        self._letzte_reaktion[spieler_id] = zeit

    def vergessen(self, runde_id: uuid.UUID) -> None:
        self._reaktionen.pop(runde_id, None)
        self._reaktionszaehler.pop(runde_id, None)
        super().vergessen(runde_id)

    async def naechste(
        self, runde_id: uuid.UUID, gesehen: int, *, warte: float, reaktion: int | None = None
    ) -> int:
        """Wie beim Weckkanal - mit ``reaktion`` (dem zuletzt gesehenen
        Reaktionsstand) weckt auch eine neue Reaktion. Nur fuer die Tafel."""

        def neu() -> bool:
            return self.version(runde_id) != gesehen or (
                reaktion is not None and self.reaktionsstand(runde_id) != reaktion
            )

        await self.warten(runde_id, neu, warte=warte)
        return self.version(runde_id)


#: Der eine Kanal dieses Prozesses.
kanal = Kanal()
