"""Verbinden, Freigabe einlösen, abrufen - der Ablauf zwischen Enable Banking und der Datenbank.

Entschieden wird in ``psd2`` (rein); hier wird geholt, übersetzt und
gespeichert. Der Router und der nächtliche Zeitplan rufen dieselben
Funktionen auf.
"""

from __future__ import annotations

import asyncio
import datetime as dt
import logging
import os
import uuid
from collections.abc import Callable
from typing import Any

from homepi_core import ServiceContext, ServiceError
from homepi_core.fremddienste import verschluesselung
from sqlalchemy.ext.asyncio import AsyncSession

from . import abgleich, psd2
from . import bankspeicher as bks
from . import buchungsspeicher as bs
from .enablebanking import BankFehler, EnableBanking
from .modelle import Bankzugang, Psd2Konto
from .schemas import BankkontoAnlegen, Kontoabruf, RueckkehrErgebnis
from .uebernahme import uebernehmen

log = logging.getLogger(__name__)

#: So lange gilt eine offene Anfrage. Wer länger bei der Bank bleibt, fängt neu an.
ANFRAGE_GILT = dt.timedelta(hours=1)

#: Tests setzen hier einen Client mit nachgebautem Server ein.
Klient = Callable[[str, str], EnableBanking]
KLIENT: Klient = lambda app_id, pem: EnableBanking(app_id, pem)  # noqa: E731

_SPERRE = asyncio.Lock()


class KeineApp(ServiceError):
    status = 409
    title = "Keine Enable-Banking-App"


class AnfrageUnbekannt(ServiceError):
    status = 409
    title = "Rückkehr passt zu keiner Anfrage"


class AbrufLaeuft(ServiceError):
    status = 409
    title = "Abruf läuft schon"


async def klient_fuer(sitzung: AsyncSession, benutzer_id: uuid.UUID) -> EnableBanking:
    app = await bks.app(sitzung, benutzer_id)
    if app is None:
        raise KeineApp("Erst die eigene Enable-Banking-App hinterlegen.")
    pem = verschluesselung.entschluessle(app.schluessel, os.environ)
    if pem is None:
        raise KeineApp(
            "Der gespeicherte Schlüssel lässt sich nicht mehr lesen - "
            "wurde HOMEPI_SCHLUESSEL geändert? Bitte die .pem neu hinterlegen."
        )
    return KLIENT(app.app_id, pem)


# ------------------------------------------------------------- Einlösen


def _gueltig_bis(antwort: dict[str, Any], jetzt: dt.datetime) -> dt.datetime:
    zugriff = antwort.get("access")
    roh = zugriff.get("valid_until") if isinstance(zugriff, dict) else None
    if isinstance(roh, str):
        try:
            wert = dt.datetime.fromisoformat(roh)
            return wert if wert.tzinfo else wert.replace(tzinfo=dt.UTC)
        except ValueError:
            pass
    return psd2.freigabe_bis(jetzt, None)


async def einloesen(
    sitzung: AsyncSession, benutzer_id: uuid.UUID, code: str, zustand: str, jetzt: dt.datetime
) -> RueckkehrErgebnis:
    zugang = await bks.zum_zustand(sitzung, psd2.zustand_hash(zustand))
    if (
        zugang is None
        or zugang.benutzer_id != benutzer_id
        or zugang.angefragt < jetzt - ANFRAGE_GILT
    ):
        raise AnfrageUnbekannt(
            "Diese Rückkehr von der Bank passt zu keiner offenen Anfrage. Bitte neu verbinden."
        )
    async with await klient_fuer(sitzung, benutzer_id) as eb:
        antwort = await eb.sitzung(code)

        zugang.sitzung_id = str(antwort["session_id"])
        zugang.zustand_hash = None
        zugang.gueltig_bis = _gueltig_bis(antwort, jetzt)
        zugang.letzter_fehler = ""

        namen = await _konten_verknuepfen(sitzung, zugang, antwort.get("accounts") or [])

        for alt in await bks.ohne_konten(sitzung, benutzer_id, zugang.bank, zugang.id):
            if alt.sitzung_id:
                try:
                    await eb.sitzung_beenden(alt.sitzung_id)
                except BankFehler as fehler:
                    log.info("Haushaltsbuch: alte Sitzung nicht beendet: %s", fehler.detail)
            await bks.zugang_loeschen(sitzung, alt)

        abruf = await _zugang_abrufen(sitzung, eb, zugang, jetzt)
    return RueckkehrErgebnis(bank=zugang.bank, konten=namen, abruf=abruf)


async def _konten_verknuepfen(
    sitzung: AsyncSession, zugang: Bankzugang, konten: list[Any]
) -> list[str]:
    vorhanden = await bs.bankkonten(sitzung)
    namen = []
    for roh in konten:
        if not isinstance(roh, dict) or not roh.get("uid"):
            continue
        kennung = roh.get("account_id")
        iban = (
            str(kennung.get("iban") or "").replace(" ", "").upper()
            if isinstance(kennung, dict)
            else ""
        )
        konto = next((k for k in vorhanden if iban and k.iban == iban), None)
        if konto is None:
            name = psd2.kontoname(
                zugang.bank, iban, str(roh.get("product") or ""), (k.name for k in vorhanden)
            )
            konto = await bs.bankkonto_anlegen(
                sitzung, BankkontoAnlegen(name=name, bank=zugang.bank[:40], iban=iban)
            )
            vorhanden.append(konto)
        await bks.konto_verknuepfen(sitzung, str(roh["uid"]), zugang.id, konto.id)
        namen.append(konto.name)
    return namen


# ---------------------------------------------------------------- Abrufen


async def _konto_abrufen(
    sitzung: AsyncSession,
    eb: EnableBanking,
    zugang: Bankzugang,
    verknuepft: Psd2Konto,
    heute: dt.date,
) -> Kontoabruf:
    konto = await bs.bankkonto(sitzung, verknuepft.bankkonto_id)
    ab = psd2.abrufbeginn(
        heute,
        await bs.letzter_tag(sitzung, konto.id, "psd2"),
        await bs.letzter_tag(sitzung, konto.id, "datei"),
    )
    rohe, _ = psd2.umsaetze(await eb.umsaetze(verknuepft.uid, ab))
    ergebnis = await uebernehmen(sitzung, konto, rohe, quelle="psd2")
    stand = psd2.saldo(await eb.salden(verknuepft.uid), heute=heute)
    if stand is not None and abgleich.saldo_uebernehmen(konto.saldo_am, stand[1]):
        await bs.saldo_setzen(sitzung, konto, stand[0], stand[1])
    return Kontoabruf(
        bank=zugang.bank,
        bankkonto_id=konto.id,
        bankkonto=konto.name,
        neu=ergebnis.neu,
        doppelt=ergebnis.doppelt,
        offen=ergebnis.offen,
    )


async def _zugang_abrufen(
    sitzung: AsyncSession, eb: EnableBanking, zugang: Bankzugang, jetzt: dt.datetime
) -> list[Kontoabruf]:
    ergebnisse = []
    fehler = ""
    for verknuepft in [k for k in await bks.konten(sitzung) if k.zugang_id == zugang.id]:
        try:
            ergebnisse.append(await _konto_abrufen(sitzung, eb, zugang, verknuepft, jetzt.date()))
        except BankFehler as gescheitert:
            fehler = gescheitert.detail or ""
            ergebnisse.append(Kontoabruf(bank=zugang.bank, fehler=fehler))
            if gescheitert.abgelaufen:
                zugang.gueltig_bis = jetzt
                break
    zugang.letzter_abruf = jetzt
    zugang.letzter_fehler = fehler[:300]
    return ergebnisse


async def alle_abrufen(sitzung: AsyncSession, jetzt: dt.datetime) -> list[Kontoabruf]:
    """Jede gültige Freigabe, jede mit der App dessen, der sie erteilt hat."""
    if _SPERRE.locked():
        raise AbrufLaeuft("Die Konten werden gerade schon abgerufen. Gleich noch einmal laden.")
    async with _SPERRE:
        ergebnisse: list[Kontoabruf] = []
        for zugang, _ in await bks.zugaenge(sitzung):
            if psd2.freigabe(zugang.gueltig_bis, jetzt) not in ("aktiv", "laeuft_ab"):
                continue
            try:
                eb = await klient_fuer(sitzung, zugang.benutzer_id)
            except KeineApp as fehlt:
                grund = fehlt.detail or "Keine Enable-Banking-App"
                zugang.letzter_fehler = grund[:300]
                ergebnisse.append(Kontoabruf(bank=zugang.bank, fehler=grund))
                continue
            async with eb:
                ergebnisse += await _zugang_abrufen(sitzung, eb, zugang, jetzt)
        return ergebnisse


async def nachts(kontext: ServiceContext) -> None:
    assert kontext.db is not None
    async with kontext.db.session() as sitzung:
        ergebnisse = await alle_abrufen(sitzung, dt.datetime.now(dt.UTC))
    neu = sum(e.neu for e in ergebnisse)
    fehler = [e.fehler for e in ergebnisse if e.fehler]
    log.info("Haushaltsbuch: Bankabruf %d neu, %d Fehler", neu, len(fehler))
