"""HTTP für Vorschläge, Jahr und Statistik.

Alles hier wird bei jeder Anfrage neu aus den Buchungen gerechnet - es gibt
keinen gespeicherten Vorschlag, der veralten könnte. Gespeichert wird nur,
was jemand weggeklickt hat.
"""

from __future__ import annotations

import datetime as dt
from typing import Annotated

from fastapi import APIRouter, Query, status
from homepi_core.deps import DbSitzung

from . import auswertung, speicher
from . import buchungsspeicher as bs
from .abgleich import BuchungSicht
from .buchungsrouter import NUR_VERWALTER, Jahr, Zahlen, _alle_neu_zuordnen
from .schemas import (
    Jahresstand,
    PostenAnlegen,
    Statistik,
    Vorschlag,
    VorschlagAnnehmen,
    VorschlagErgebnis,
    VorschlagIgnorieren,
)

router = APIRouter()

#: Wie weit Vorschläge und Statistik zurückblicken. Zwei Jahre reichen für
#: jährliche Posten und die Fixkostenquote über 24 Monate.
RUECKBLICK_TAGE = 2 * 366 + 31


async def _buchungen_seit(sitzung: DbSitzung, von: dt.date) -> list[BuchungSicht]:
    zeilen = await bs.buchungen_zwischen(sitzung, von, dt.date(2100, 1, 1))
    return [bs.sicht(z) for z in zeilen]


async def _vorschlaege(sitzung: DbSitzung, *, mit_ignorierten: bool = False) -> list[Vorschlag]:
    heute = dt.date.today()
    buchungen = await _buchungen_seit(sitzung, heute - dt.timedelta(days=RUECKBLICK_TAGE))
    _, _, kategorien, posten = await speicher.sichten(sitzung)
    ignoriert = frozenset() if mit_ignorierten else await bs.ignorierte(sitzung)
    return auswertung.vorschlaege(buchungen, posten, kategorien, ignoriert)


@router.get("/vorschlaege", summary="Feste Posten, die die Buchungen nahelegen")
async def vorschlaege(sitzung: DbSitzung, zahlen: Zahlen = True) -> list[Vorschlag]:
    liste = await _vorschlaege(sitzung)
    return liste if zahlen else auswertung.vorschlaege_ohne_zahlen(liste)


@router.post(
    "/vorschlaege/annehmen",
    summary="Vorschlag annehmen: Posten anlegen, ändern oder stilllegen",
    dependencies=NUR_VERWALTER,
)
async def vorschlag_annehmen(daten: VorschlagAnnehmen, sitzung: DbSitzung) -> VorschlagErgebnis:
    v = next((v for v in await _vorschlaege(sitzung) if v.schluessel == daten.schluessel), None)
    if v is None:
        raise auswertung.VorschlagUnbekannt(
            "Diesen Vorschlag gibt es nicht mehr - die Buchungen haben sich inzwischen geändert."
        )
    konto_id = daten.konto_id
    if konto_id is None and v.bankkonto_id is not None:
        konto_id = (await bs.bankkonto(sitzung, v.bankkonto_id)).konto_id
    aenderung = auswertung.annahme(v, konto_id, daten.kategorie_id, daten.name)

    if isinstance(aenderung, PostenAnlegen):
        posten = await speicher.posten_anlegen(sitzung, aenderung)
        await bs.regel_anlegen(sitzung, auswertung.regel_fuer(v, posten.id, posten.kategorie_id))
    else:
        assert v.posten_id is not None  # geändert und entfallen hängen an einem Posten
        posten = await speicher.posten_aendern(sitzung, v.posten_id, aenderung)
    return VorschlagErgebnis(
        art=v.art, posten_id=posten.id, neu_zugeordnet=await _alle_neu_zuordnen(sitzung)
    )


@router.post(
    "/vorschlaege/ignorieren",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Vorschlag nicht mehr zeigen",
    dependencies=NUR_VERWALTER,
)
async def vorschlag_ignorieren(daten: VorschlagIgnorieren, sitzung: DbSitzung) -> None:
    await bs.ignorieren(sitzung, daten.schluessel)


@router.get("/jahr", summary="Ein Jahr: Monate, Budgets als Heatmap, Vorjahr")
async def jahr(sitzung: DbSitzung, jahr: Jahr = None, zahlen: Zahlen = True) -> Jahresstand:
    j = jahr or dt.date.today().year
    zeilen = await bs.buchungen_zwischen(sitzung, dt.date(j - 1, 1, 1), dt.date(j, 12, 31))
    _, _, kategorien, _ = await speicher.sichten(sitzung)
    budgets = {b.kategorie_id: b.betrag for b in await bs.budgets(sitzung)}
    stand = auswertung.jahresstand(j, [bs.sicht(z) for z in zeilen], budgets, kategorien)
    return stand if zahlen else auswertung.jahr_ohne_zahlen(stand)


@router.get("/statistik", summary="Verteilungen, Wochentage, Fixkosten und Auffälligkeiten")
async def statistik(
    sitzung: DbSitzung,
    zahlen: Zahlen = True,
    stichtag: Annotated[
        dt.date | None, Query(description="Vorgabe: heute. Für Tests und Rückblicke.")
    ] = None,
) -> Statistik:
    heute = stichtag or dt.date.today()
    buchungen = await _buchungen_seit(sitzung, heute - dt.timedelta(days=RUECKBLICK_TAGE))
    buchungen = [b for b in buchungen if b.tag <= heute]
    _, _, kategorien, posten = await speicher.sichten(sitzung)
    budgets = {b.kategorie_id: b.betrag for b in await bs.budgets(sitzung)}
    stat = auswertung.statistik(heute, buchungen, budgets, kategorien, posten)
    return stat if zahlen else auswertung.statistik_ohne_zahlen(stat)
