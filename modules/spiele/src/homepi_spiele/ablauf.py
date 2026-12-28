"""Legt Fragen fuer das Quiz des Tages nach - etwa einmal im Monat.

Alle sechs Stunden ein Blick: Reicht der Vorrat noch eine Woche, passiert
nichts. Sonst fragt das Modul Gemini nach den fehlenden Tagen, bis gut
einen Monat im Voraus. Ohne Schluessel oder bei leerem Kontingent bleibt
es beim eingebauten Vorrat - gespielt werden kann immer.
"""

from __future__ import annotations

import datetime as dt
import logging
from collections.abc import Callable
from zoneinfo import ZoneInfo

from homepi_core import Aufgabe, ServiceError
from homepi_core.service import ServiceContext
from sqlalchemy.ext.asyncio import AsyncSession

from . import ki, speicher, tagesfragen

log = logging.getLogger(__name__)

TAKT = dt.timedelta(hours=6)
ZEITZONE = ZoneInfo("Europe/Berlin")
#: Mehr Anfragen auf einmal nicht - der Rest kommt beim naechsten Takt.
HOECHSTENS = 4
AUFHEBEN = dt.timedelta(days=60)

#: Austauschbar, damit die Tests kein Netz brauchen.
verbinde: Callable[[str], ki.Dienste] = ki.Dienste


async def nachlegen(sitzung: AsyncSession, heute: dt.date) -> int:
    """Fuellt den Vorrat auf. Gibt zurueck, fuer wie viele Tage neu."""
    schluessel = await speicher.schluessel(sitzung)
    if not schluessel:
        return 0
    bis = heute + dt.timedelta(days=tagesfragen.VORRAT_TAGE)
    vorhanden = await speicher.tage_mit_fragen(sitzung, heute, bis)
    fehlend = tagesfragen.fehlende_tage(heute, vorhanden)
    if not fehlend:
        return 0
    gestellt = await speicher.letzte_fragen(sitzung, 90)
    neu = 0
    async with verbinde(schluessel) as dienste:
        for start in range(0, len(fehlend), tagesfragen.JE_ANFRAGE)[:HOECHSTENS]:
            tage = fehlend[start : start + tagesfragen.JE_ANFRAGE]
            try:
                antwort = await dienste.fragen(tagesfragen.auftrag(len(tage), gestellt))
            except ServiceError as fehler:
                log.info("Spiele: keine neuen Tagesfragen - %s", fehler.detail)
                break
            fragen = tagesfragen.verteile(antwort, tage)
            await speicher.speichere_tagesfragen(sitzung, fragen)
            await sitzung.commit()
            gestellt = [str(f["frage"]) for liste in fragen.values() for f in liste] + gestellt
            neu += len(fragen)
    await speicher.alte_tagesfragen_loeschen(sitzung, heute - AUFHEBEN)
    log.info("Spiele: %s Tage Quizfragen nachgelegt", neu)
    return neu


async def _regelmaessig(kontext: ServiceContext) -> None:
    heute = dt.datetime.now(ZEITZONE).date()
    async with kontext.require_db().session() as sitzung:
        await nachlegen(sitzung, heute)
        # Spiele des Tages vergleicht man am selben Abend - eine Woche reicht.
        await speicher.alte_tagesteile_loeschen(sitzung, heute - dt.timedelta(days=7))


NACHLEGEN = Aufgabe(name="spiele-tagesfragen", alle=TAKT, ausfuehren=_regelmaessig)
