"""HTTP für den Bankabruf über Enable Banking.

Jede Person hinterlegt ihre eigene App und gibt ihre eigenen Konten frei -
die Bestätigung passiert ohnehin in ihrer Bank-App. Abrufen und Trennen darf
jeder Verwalter des Haushalts, denn die Buchungen gehören allen.
"""

from __future__ import annotations

import datetime as dt
import os
import uuid

from fastapi import APIRouter, status
from homepi_core.auth import AktuellerBenutzer
from homepi_core.deps import DbSitzung
from homepi_core.fremddienste import verschluesselung

from . import bankabruf, psd2
from . import bankspeicher as bks
from . import buchungsspeicher as bs
from .buchungsrouter import NUR_VERWALTER
from .enablebanking import BankFehler, SchluesselUngueltig, pruefe_app_id, pruefe_schluessel
from .schemas import (
    BankAdresse,
    BankAppSetzen,
    BankAppSicht,
    BankRueckkehr,
    BankSicht,
    Bankstand,
    BankVerbinden,
    Kontoabruf,
    RueckkehrErgebnis,
    ZugangSicht,
)

router = APIRouter(prefix="/bank")


def _jetzt() -> dt.datetime:
    return dt.datetime.now(dt.UTC)


@router.get("", summary="Eigene App und alle Bankverbindungen des Haushalts")
async def bankstand(sitzung: DbSitzung, benutzer: AktuellerBenutzer) -> Bankstand:
    jetzt = _jetzt()
    app = await bks.app(sitzung, benutzer.id)
    konten = {k.id: k.name for k in await bs.bankkonten(sitzung)}
    verknuepft = await bks.konten(sitzung)
    zugaenge = []
    for z, inhaber in await bks.zugaenge(sitzung):
        if z.sitzung_id is None:
            continue  # offene Anfrage, nie zurückgekommen
        zugaenge.append(
            ZugangSicht(
                id=z.id,
                bank=z.bank,
                inhaber=inhaber,
                eigen=z.benutzer_id == benutzer.id,
                freigabe=psd2.freigabe(z.gueltig_bis, jetzt),
                gueltig_bis=z.gueltig_bis,
                tage=max(0, (z.gueltig_bis - jetzt).days) if z.gueltig_bis else None,
                letzter_abruf=z.letzter_abruf,
                letzter_fehler=z.letzter_fehler,
                konten=sorted(konten[k.bankkonto_id] for k in verknuepft if k.zugang_id == z.id),
            )
        )
    return Bankstand(
        app=BankAppSicht(app_id=app.app_id) if app else None,
        hindernis=verschluesselung.hindernis(os.environ),
        zugaenge=zugaenge,
    )


@router.put("/app", summary="Eigene Enable-Banking-App hinterlegen", dependencies=NUR_VERWALTER)
async def app_setzen(
    daten: BankAppSetzen, sitzung: DbSitzung, benutzer: AktuellerBenutzer
) -> BankAppSicht:
    app_id = pruefe_app_id(daten.app_id)
    pruefe_schluessel(daten.schluessel)
    # Erst fragen, ob Enable Banking App und Schlüssel kennt - dann speichern.
    async with bankabruf.KLIENT(app_id, daten.schluessel) as eb:
        try:
            await eb.banken("DE")
        except BankFehler as fehler:
            if fehler.http in (401, 403):
                raise SchluesselUngueltig(
                    "Enable Banking kennt diese App-ID mit diesem Schlüssel nicht."
                ) from None
            raise
    verschluesselt = verschluesselung.verschluessle(daten.schluessel.strip(), os.environ)
    await bks.app_setzen(sitzung, benutzer.id, app_id, verschluesselt)
    return BankAppSicht(app_id=app_id)


@router.delete(
    "/app",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Eigene App entfernen",
    dependencies=NUR_VERWALTER,
)
async def app_entfernen(sitzung: DbSitzung, benutzer: AktuellerBenutzer) -> None:
    await bks.app_loeschen(sitzung, benutzer.id)


@router.get("/banken", summary="Banken, die sich verbinden lassen", dependencies=NUR_VERWALTER)
async def banken(sitzung: DbSitzung, benutzer: AktuellerBenutzer) -> list[BankSicht]:
    async with await bankabruf.klient_fuer(sitzung, benutzer.id) as eb:
        antwort = await eb.banken("DE")
    return [
        BankSicht(name=b.name, land=b.land, beta=b.beta, hoechstdauer=b.hoechstdauer)
        for b in psd2.banken(antwort if isinstance(antwort, dict) else {})
    ]


@router.post("/verbinden", summary="Freigabe bei einer Bank anfragen", dependencies=NUR_VERWALTER)
async def verbinden(
    daten: BankVerbinden, sitzung: DbSitzung, benutzer: AktuellerBenutzer
) -> BankAdresse:
    jetzt = _jetzt()
    rueckkehr = psd2.rueckkehr(daten.herkunft)
    await bks.offene_entfernen(sitzung, benutzer.id, jetzt - bankabruf.ANFRAGE_GILT)
    zustand = psd2.neuer_zustand()
    async with await bankabruf.klient_fuer(sitzung, benutzer.id) as eb:
        adresse = await eb.anfragen(
            bank=daten.bank,
            land=daten.land,
            gueltig_bis=psd2.freigabe_bis(jetzt, daten.hoechstdauer),
            zustand=zustand,
            rueckkehr=rueckkehr,
        )
    await bks.zugang_anlegen(
        sitzung, benutzer.id, daten.bank, daten.land, psd2.zustand_hash(zustand), jetzt
    )
    return BankAdresse(adresse=adresse)


@router.post("/rueckkehr", summary="Freigabe der Bank einlösen", dependencies=NUR_VERWALTER)
async def rueckkehr(
    daten: BankRueckkehr, sitzung: DbSitzung, benutzer: AktuellerBenutzer
) -> RueckkehrErgebnis:
    return await bankabruf.einloesen(sitzung, benutzer.id, daten.code, daten.zustand, _jetzt())


@router.post("/abrufen", summary="Alle Konten jetzt abrufen", dependencies=NUR_VERWALTER)
async def abrufen(sitzung: DbSitzung) -> list[Kontoabruf]:
    return await bankabruf.alle_abrufen(sitzung, _jetzt())


@router.delete(
    "/zugaenge/{zugang_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Bankverbindung trennen - die Buchungen bleiben",
    dependencies=NUR_VERWALTER,
)
async def trennen(zugang_id: uuid.UUID, sitzung: DbSitzung) -> None:
    zugang = await bks.zugang(sitzung, zugang_id)
    if zugang.sitzung_id:
        # Bei der Bank beenden, so gut es geht. Klappt das nicht (App weg,
        # Bank stumm), läuft die Freigabe von selbst ab - getrennt wird trotzdem.
        try:
            async with await bankabruf.klient_fuer(sitzung, zugang.benutzer_id) as eb:
                await eb.sitzung_beenden(zugang.sitzung_id)
        except (BankFehler, bankabruf.KeineApp):
            pass
    await bks.zugang_loeschen(sitzung, zugang)
