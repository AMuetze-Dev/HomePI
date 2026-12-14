"""Aufgaben, die ein Artefakt jeden Tag zur selben Uhrzeit braucht.

    from datetime import time
    from homepi_core import Aufgabe, Modul

    async def angebote_holen(kontext: ServiceContext) -> None: ...

    modul = Modul(
        id="einkaufsliste",
        titel="Einkaufsliste",
        router=router,
        aufgaben=(Aufgabe(name="angebote", uhrzeit=time(5, 0), ausfuehren=angebote_holen),),
    )

Der Zeitplaner läuft im Gateway-Prozess und nicht als eigener Container. Ein
Container, der einmal am Tag einen Endpunkt aufruft, bräuchte ein Dienstkonto,
ein Passwort in der Umgebung und eine eigene Zeile in jedem Compose-Stack -
für eine Arbeit, die das Gateway nebenbei erledigt.

Drei Dinge, an denen Zeitpläne erfahrungsgemäß scheitern, sind hier bedacht:

- **Zeitumstellung.** "Täglich um fünf" heißt fünf Uhr Ortszeit, auch am Tag
  mit 23 Stunden. Gerechnet wird deshalb in der Zone aus ``TZ``, nicht mit
  "plus 24 Stunden".
- **Uhrsprünge.** Ein Pi ohne Pufferbatterie startet mit falscher Uhrzeit und
  bekommt die richtige erst per NTP. Geschlafen wird deshalb in Happen von
  höchstens einer Viertelstunde; danach wird neu gerechnet.
- **Mehrere Worker.** Mit ``WEB_CONCURRENCY`` > 1 hätte jeder Worker seinen
  eigenen Zeitplaner. Eine Postgres-Advisory-Sperre je Aufgabe sorgt dafür,
  dass nur einer von ihnen tatsächlich arbeitet.

Eine Aufgabe, die scheitert, wird ins Log geschrieben und am nächsten Tag
erneut versucht. Den Zeitplaner hält sie nicht an.
"""

from __future__ import annotations

import asyncio
import logging
import zlib
from collections.abc import Awaitable, Callable, Sequence
from dataclasses import dataclass
from datetime import datetime, time, timedelta
from typing import TYPE_CHECKING
from zoneinfo import ZoneInfo

from sqlalchemy import text

if TYPE_CHECKING:
    from .service import ServiceContext

log = logging.getLogger(__name__)

#: Längster Schlaf am Stück. Danach wird die Uhr neu gelesen.
HAPPEN_SEKUNDEN = 900.0


@dataclass(frozen=True, slots=True)
class Aufgabe:
    """Etwas, das täglich zur Uhrzeit ``uhrzeit`` (Ortszeit) laufen soll."""

    name: str
    uhrzeit: time
    ausfuehren: Callable[[ServiceContext], Awaitable[None]]

    def __post_init__(self) -> None:
        if not self.name.strip():
            raise ValueError("Eine Aufgabe braucht einen Namen - er steht im Log und in der Sperre")


def naechster_lauf(jetzt: datetime, uhrzeit: time, zone: ZoneInfo) -> datetime:
    """Der nächste Zeitpunkt *nach* ``jetzt``, an dem es ``uhrzeit`` Ortszeit ist."""
    ortszeit = jetzt.astimezone(zone)
    lauf = datetime.combine(ortszeit.date(), uhrzeit, tzinfo=zone)
    if lauf <= ortszeit:
        lauf = datetime.combine(ortszeit.date() + timedelta(days=1), uhrzeit, tzinfo=zone)
    return lauf


Uhr = Callable[[], datetime]
Schlaf = Callable[[float], Awaitable[None]]


class Zeitplaner:
    def __init__(
        self,
        aufgaben: Sequence[tuple[str, Aufgabe]],
        kontext: ServiceContext,
        *,
        zone: ZoneInfo,
        uhr: Uhr | None = None,
        schlafen: Schlaf = asyncio.sleep,
    ) -> None:
        self._aufgaben = list(aufgaben)
        self._kontext = kontext
        self._zone = zone
        self._uhr: Uhr = uhr or (lambda: datetime.now(zone))
        self._schlafen = schlafen

    async def laufen(self) -> None:
        """Läuft, bis jemand den Task abbricht."""
        if not self._aufgaben:
            return

        faellig = [naechster_lauf(self._uhr(), a.uhrzeit, self._zone) for _, a in self._aufgaben]
        for (modul, aufgabe), wann in zip(self._aufgaben, faellig, strict=True):
            log.info("Aufgabe %s.%s zuerst am %s", modul, aufgabe.name, wann.isoformat())

        while True:
            # Bei gleicher Uhrzeit in der Reihenfolge, in der sie angemeldet sind.
            nummer = min(range(len(faellig)), key=lambda i: (faellig[i], i))
            while (rest := (faellig[nummer] - self._uhr()).total_seconds()) > 0:
                await self._schlafen(min(rest, HAPPEN_SEKUNDEN))

            modul, aufgabe = self._aufgaben[nummer]
            await self.einmal(modul, aufgabe)
            faellig[nummer] = naechster_lauf(self._uhr(), aufgabe.uhrzeit, self._zone)

    async def einmal(self, modul: str, aufgabe: Aufgabe) -> None:
        """Führt eine Aufgabe aus. Fehler landen im Log, nicht beim Aufrufer."""
        name = f"{modul}.{aufgabe.name}"
        try:
            if self._kontext.db is None:
                await aufgabe.ausfuehren(self._kontext)
            else:
                await self._mit_sperre(name, aufgabe)
        except Exception:
            log.exception(
                "Aufgabe %s ist gescheitert - nächster Versuch zur nächsten Uhrzeit", name
            )
        else:
            log.info("Aufgabe %s erledigt", name)

    async def _mit_sperre(self, name: str, aufgabe: Aufgabe) -> None:
        schluessel = zlib.crc32(name.encode())
        db = self._kontext.require_db()
        async with db.engine.connect() as verbindung:
            bekommen = await verbindung.scalar(
                text("SELECT pg_try_advisory_lock(:k)"), {"k": schluessel}
            )
            if not bekommen:
                log.info("Aufgabe %s läuft schon in einem anderen Worker", name)
                return
            try:
                await aufgabe.ausfuehren(self._kontext)
            finally:
                await verbindung.execute(text("SELECT pg_advisory_unlock(:k)"), {"k": schluessel})
