"""HTTP für Bankkonten, Buchungen, Regeln, Budgets und die Ansicht je Benutzer.

Hängt am selben Router wie der Plan (siehe router.py) und damit hinter
derselben Rechteprüfung: Lesen darf, wer ein Recht hat, ändern der
Verwalter. Die eigene Ansicht darf jeder setzen - sie gehört ihm.
"""

from __future__ import annotations

import base64
import binascii
import calendar
import datetime as dt
import uuid
from typing import Annotated

from fastapi import APIRouter, Query, status
from homepi_core.auth import AktuellerBenutzer, Rolle, erfordert
from homepi_core.deps import DbSitzung

from . import abgleich, einlesen, speicher
from . import buchungsspeicher as bs
from .schemas import (
    AnsichtAusgabe,
    AnsichtSetzen,
    BankkontoAendern,
    BankkontoAnlegen,
    BankkontoAusgabe,
    BuchungAusgabe,
    BuchungZuordnen,
    BudgetAusgabe,
    BudgetSetzen,
    Einleseergebnis,
    Einlesen,
    Monatsstand,
    RegelAusgabe,
)

router = APIRouter()

NUR_VERWALTER = [erfordert("haushaltsbuch", Rolle.VERWALTER)]
Monat = Annotated[int | None, Query(ge=1, le=12, description="Vorgabe: der laufende Monat")]
Jahr = Annotated[int | None, Query(ge=2000, le=2100)]
Zahlen = Annotated[
    bool, Query(description="false: keine Eurobeträge in der Antwort - für Vorführungen")
]


def _monatsgrenzen(jahr: int | None, monat: int | None) -> tuple[int, int, dt.date, dt.date]:
    heute = dt.date.today()
    j, m = jahr or heute.year, monat or heute.month
    return j, m, dt.date(j, m, 1), dt.date(j, m, calendar.monthrange(j, m)[1])


async def _alle_neu_zuordnen(sitzung: DbSitzung) -> int:
    """Nach einer neuen Regel: alles Automatische noch einmal durch die Regeln."""
    _, _, kategorien, posten = await speicher.sichten(sitzung)
    regeln = [bs.regel_sicht(r) for r in await bs.regeln(sitzung)]
    eigene = frozenset(k.iban for k in await bs.bankkonten(sitzung) if k.iban)
    geaendert = 0
    for zeile in await bs.buchungen_automatisch(sitzung):
        neu = abgleich.zuordnen(bs.sicht(zeile), regeln, posten, kategorien, eigene)
        if (neu.art.value, neu.kategorie_id, neu.posten_id) != (
            zeile.zuordnung,
            zeile.kategorie_id,
            zeile.posten_id,
        ):
            await bs.zuordnung_setzen(sitzung, zeile, neu)
            geaendert += 1
    return geaendert


# ------------------------------------------------------------------ Monat


@router.get("/monat", summary="Der Monat: Ist gegen Plan, Budgets, feste Posten")
async def monat(
    sitzung: DbSitzung, jahr: Jahr = None, monat: Monat = None, zahlen: Zahlen = True
) -> Monatsstand:
    j, m, von, bis = _monatsgrenzen(jahr, monat)
    buchungen = [bs.sicht(b) for b in await bs.buchungen_zwischen(sitzung, von, bis)]
    _, _, kategorien, posten = await speicher.sichten(sitzung)
    budgets = {b.kategorie_id: b.betrag for b in await bs.budgets(sitzung)}
    stand = abgleich.monatsstand(j, m, dt.date.today(), buchungen, budgets, kategorien, posten)
    return stand if zahlen else abgleich.ohne_zahlen(stand)


# ------------------------------------------------------------- Ansicht


@router.get("/ansicht", summary="Die eigene Ansicht: einfach oder detailliert")
async def ansicht(sitzung: DbSitzung, benutzer: AktuellerBenutzer) -> AnsichtAusgabe:
    zeile = await bs.ansicht(sitzung, benutzer.id)
    return AnsichtAusgabe.model_validate(zeile, from_attributes=True) if zeile else AnsichtAusgabe()


@router.put("/ansicht", summary="Die eigene Ansicht merken")
async def ansicht_setzen(
    daten: AnsichtSetzen, sitzung: DbSitzung, benutzer: AktuellerBenutzer
) -> AnsichtAusgabe:
    zeile = await bs.ansicht_setzen(sitzung, benutzer.id, daten)
    return AnsichtAusgabe.model_validate(zeile, from_attributes=True)


# ------------------------------------------------------------ Bankkonten


@router.get("/bankkonten", summary="Alle Bankkonten mit Stand")
async def bankkonten(sitzung: DbSitzung) -> list[BankkontoAusgabe]:
    zahlen = await bs.kennzahlen(sitzung)
    return [
        BankkontoAusgabe.model_validate(k).model_copy(
            update=dict(
                zip(("buchungen", "letzte_buchung"), zahlen.get(k.id, (0, None)), strict=True)
            )
        )
        for k in await bs.bankkonten(sitzung)
    ]


@router.post(
    "/bankkonten",
    status_code=status.HTTP_201_CREATED,
    summary="Bankkonto anlegen",
    dependencies=NUR_VERWALTER,
)
async def bankkonto_anlegen(daten: BankkontoAnlegen, sitzung: DbSitzung) -> BankkontoAusgabe:
    if daten.konto_id is not None:
        await speicher.konto(sitzung, daten.konto_id)
    return BankkontoAusgabe.model_validate(await bs.bankkonto_anlegen(sitzung, daten))


@router.patch("/bankkonten/{bankkonto_id}", summary="Bankkonto ändern", dependencies=NUR_VERWALTER)
async def bankkonto_aendern(
    bankkonto_id: uuid.UUID, daten: BankkontoAendern, sitzung: DbSitzung
) -> BankkontoAusgabe:
    if daten.konto_id is not None:
        await speicher.konto(sitzung, daten.konto_id)
    return BankkontoAusgabe.model_validate(await bs.bankkonto_aendern(sitzung, bankkonto_id, daten))


@router.delete(
    "/bankkonten/{bankkonto_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Bankkonto mit allen Buchungen entfernen",
    dependencies=NUR_VERWALTER,
)
async def bankkonto_entfernen(bankkonto_id: uuid.UUID, sitzung: DbSitzung) -> None:
    await bs.bankkonto_loeschen(sitzung, bankkonto_id)


# ------------------------------------------------------------- Buchungen


@router.post(
    "/buchungen/einlesen",
    summary="Kontoauszug einlesen (CSV oder camt.053)",
    dependencies=NUR_VERWALTER,
)
async def buchungen_einlesen(daten: Einlesen, sitzung: DbSitzung) -> Einleseergebnis:
    try:
        roh = base64.b64decode(daten.inhalt, validate=True)
    except (binascii.Error, ValueError):
        raise einlesen.DateiUnlesbar("Die Datei kam beschädigt an. Bitte noch einmal.") from None
    gelesen = einlesen.lies(roh, daten.dateiname)

    konten = await bs.bankkonten(sitzung)
    wahl = abgleich.kontowahl(daten.bankkonto_id, gelesen.iban, [(k.id, k.iban) for k in konten])
    if wahl is None:
        iban = gelesen.iban or ""
        konto = await bs.bankkonto_anlegen(
            sitzung,
            BankkontoAnlegen(name=abgleich.kontoname(iban, (k.name for k in konten)), iban=iban),
        )
    else:
        konto = await bs.bankkonto(sitzung, wahl)

    neu = abgleich.neue(gelesen.buchungen, await bs.fingerabdruecke(sitzung, konto.id))
    _, _, kategorien, posten = await speicher.sichten(sitzung)
    regeln = [bs.regel_sicht(r) for r in await bs.regeln(sitzung)]
    eigene = frozenset(k.iban for k in konten if k.iban and k.id != konto.id)
    zuordnungen = [abgleich.zuordnen(b, regeln, posten, kategorien, eigene) for b in neu]
    await bs.buchungen_einfuegen(sitzung, konto.id, list(zip(neu, zuordnungen, strict=True)))

    if (
        gelesen.saldo is not None
        and gelesen.saldo_am is not None
        and abgleich.saldo_uebernehmen(konto.saldo_am, gelesen.saldo_am)
    ):
        await bs.saldo_setzen(sitzung, konto, gelesen.saldo, gelesen.saldo_am)

    tage = [b.tag for b in gelesen.buchungen]
    offen = sum(1 for z in zuordnungen if z.art is abgleich.Art.OFFEN)
    return Einleseergebnis(
        bankkonto_id=konto.id,
        bankkonto=konto.name,
        format=gelesen.format,
        neu=len(neu),
        doppelt=len(gelesen.buchungen) - len(neu),
        uebersprungen=gelesen.uebersprungen,
        zugeordnet=len(neu) - offen,
        offen=offen,
        von=min(tage, default=None),
        bis=max(tage, default=None),
    )


@router.get("/buchungen", summary="Buchungen eines Monats")
async def buchungen(
    sitzung: DbSitzung,
    jahr: Jahr = None,
    monat: Monat = None,
    offen: Annotated[bool, Query(description="nur, was noch keiner Regel zugeordnet ist")] = False,
    zahlen: Zahlen = True,
) -> list[BuchungAusgabe]:
    _, _, von, bis = _monatsgrenzen(jahr, monat)
    if offen:
        # Offenes ist nicht an den Monat gebunden: wer zuordnet, will alles sehen.
        von = dt.date(2000, 1, 1)
    zeilen = await bs.buchungen_zwischen(
        sitzung, von, bis if not offen else dt.date(2100, 1, 1), nur_offen=offen
    )
    ausgabe = [BuchungAusgabe.model_validate(z) for z in zeilen]
    return ausgabe if zahlen else [b.model_copy(update={"betrag": None}) for b in ausgabe]


@router.post(
    "/buchungen/neu-zuordnen",
    summary="Alles Automatische noch einmal durch die Regeln",
    dependencies=NUR_VERWALTER,
)
async def neu_zuordnen(sitzung: DbSitzung) -> dict[str, int]:
    return {"geaendert": await _alle_neu_zuordnen(sitzung)}


@router.patch(
    "/buchungen/{buchung_id}", summary="Buchung von Hand zuordnen", dependencies=NUR_VERWALTER
)
async def buchung_zuordnen(
    buchung_id: uuid.UUID, daten: BuchungZuordnen, sitzung: DbSitzung
) -> BuchungAusgabe:
    zeile = await bs.buchung(sitzung, buchung_id)
    _, _, kategorien, posten = await speicher.sichten(sitzung)
    wahl = abgleich.von_hand(daten.kategorie_id, daten.posten_id, kategorien, posten)
    if wahl is None:
        regeln = [bs.regel_sicht(r) for r in await bs.regeln(sitzung)]
        eigene = frozenset(k.iban for k in await bs.bankkonten(sitzung) if k.iban)
        wahl = abgleich.zuordnen(bs.sicht(zeile), regeln, posten, kategorien, eigene)
    await bs.zuordnung_setzen(sitzung, zeile, wahl)

    if daten.merken is not None:
        await bs.regel_anlegen(sitzung, abgleich.regel_aus(bs.sicht(zeile), daten.merken))
        await _alle_neu_zuordnen(sitzung)
    return BuchungAusgabe.model_validate(zeile)


# ---------------------------------------------------------------- Regeln


@router.get("/regeln", summary="Alle Zuordnungsregeln")
async def regeln(sitzung: DbSitzung) -> list[RegelAusgabe]:
    return [RegelAusgabe.model_validate(r) for r in await bs.regeln(sitzung)]


@router.delete(
    "/regeln/{regel_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Regel entfernen",
    dependencies=NUR_VERWALTER,
)
async def regel_entfernen(regel_id: uuid.UUID, sitzung: DbSitzung) -> None:
    await bs.regel_loeschen(sitzung, regel_id)
    await _alle_neu_zuordnen(sitzung)


# --------------------------------------------------------------- Budgets


@router.get("/budgets", summary="Monatsbudgets je Kategorie")
async def budgets(sitzung: DbSitzung) -> list[BudgetAusgabe]:
    return [BudgetAusgabe.model_validate(b) for b in await bs.budgets(sitzung)]


@router.put("/budgets/{kategorie_id}", summary="Budget setzen", dependencies=NUR_VERWALTER)
async def budget_setzen(
    kategorie_id: uuid.UUID, daten: BudgetSetzen, sitzung: DbSitzung
) -> BudgetAusgabe:
    await speicher.kategorie(sitzung, kategorie_id)
    return BudgetAusgabe.model_validate(await bs.budget_setzen(sitzung, kategorie_id, daten.betrag))


@router.delete(
    "/budgets/{kategorie_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Budget entfernen",
    dependencies=NUR_VERWALTER,
)
async def budget_entfernen(kategorie_id: uuid.UUID, sitzung: DbSitzung) -> None:
    await bs.budget_loeschen(sitzung, kategorie_id)
