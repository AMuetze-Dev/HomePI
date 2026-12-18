"""Umsätze aus dem Kontoinformationsdienst (PSD2) übersetzen. Rein - kein Netz, keine DB.

Enable Banking liefert JSON nach der Berlin-Group-Logik: Beträge ohne
Vorzeichen, die Richtung in ``credit_debit_indicator``. Hier wird daraus
dieselbe ``RoheBuchung``, die auch der Datei-Import liefert - der Abgleich
merkt keinen Unterschied.

Was hier steht, entscheidet; geholt wird in ``enablebanking.py``.
"""

from __future__ import annotations

import contextlib
import datetime as dt
import hashlib
import re
import secrets
from collections import Counter
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, replace
from decimal import Decimal, InvalidOperation
from typing import Any, Literal

from homepi_core import ServiceError

from .einlesen import RoheBuchung, fingerabdruecke

#: Rückblick beim ersten Abruf. Die Bank liefert mitunter weniger - dann
#: holt man den Rest einmal per Datei nach.
ERSTER_RUECKBLICK = dt.timedelta(days=365)
#: Späte Buchungen tragen manche Banken mit altem Buchungstag nach.
UEBERLAPPUNG = dt.timedelta(days=7)
#: Erinnern, bevor die Freigabe abläuft.
VORWARNUNG = dt.timedelta(days=7)
#: Länger gibt keine Bank frei; die meisten erlauben 180 Tage.
LAENGSTE_FREIGABE = dt.timedelta(days=180)
#: Wenn die Bank nichts sagt: das, was PSD2 mindestens zusichert.
UEBLICHE_FREIGABE = dt.timedelta(days=90)
#: Wohin die Bank nach der Freigabe zurückschickt.
RUECKKEHRPFAD = "/modul/haushaltsbuch/buchungen"

Freigabe = Literal["wartet", "aktiv", "laeuft_ab", "abgelaufen"]


class RueckkehrUngueltig(ServiceError):
    status = 422
    title = "Rückkehradresse ungültig"


# ------------------------------------------------------------- ein Umsatz

# SEPA-Gläubiger-ID: Land, Prüfziffern, Geschäftsbereich (meist ZZZ), Kennung.
_GLAEUBIGER = re.compile(r"\b([A-Z]{2}\d{2}[A-Z0-9]{3}[A-Z0-9]{1,28})\b")
_GLAEUBIGER_MIT_ZZZ = re.compile(r"\b([A-Z]{2}\d{2}ZZZ[A-Z0-9]{1,28})\b")
_CRED = re.compile(r"CRED[+:]\s*([A-Z]{2}\d{2}[A-Z0-9]{3}[A-Z0-9]{1,28})")
_MREF = re.compile(r"MREF[+:]\s*(\S{1,35})")


def _betrag(roh: Any) -> Decimal | None:
    if not isinstance(roh, Mapping):
        return None
    try:
        return abs(Decimal(str(roh.get("amount"))))
    except (InvalidOperation, ValueError):
        return None


def _tag(roh: Mapping[str, Any]) -> dt.date | None:
    for feld in ("booking_date", "value_date", "transaction_date"):
        wert = roh.get(feld)
        if isinstance(wert, str) and wert:
            try:
                return dt.date.fromisoformat(wert[:10])
            except ValueError:
                continue
    return None


def _text(roh: Any, feld: str) -> str:
    if isinstance(roh, Mapping):
        wert = roh.get(feld)
        if isinstance(wert, str):
            return wert.strip()
    return ""


def _iban(roh: Any) -> str:
    return re.sub(r"\s", "", _text(roh, "iban")).upper()


def _zweck(roh: Mapping[str, Any]) -> str:
    teile = roh.get("remittance_information")
    if isinstance(teile, str):
        return teile.strip()
    if isinstance(teile, list):
        return " ".join(str(t).strip() for t in teile if str(t).strip())
    return ""


def glaeubiger_id(zweck: str) -> str:
    """Die Gläubiger-ID einer Lastschrift - Enable Banking hat dafür kein Feld."""
    for muster in (_CRED, _GLAEUBIGER_MIT_ZZZ):
        if treffer := muster.search(zweck):
            return treffer.group(1)
    return ""


def mandat(zweck: str, referenz: str, schema: str) -> str:
    if schema == "SDDM" and referenz:
        return referenz[:35]
    if treffer := _MREF.search(zweck):
        return treffer.group(1)
    return ""


def umsatz(roh: Mapping[str, Any]) -> RoheBuchung | None:
    """Ein gebuchter Umsatz - oder ``None`` für Vorgemerktes und Unlesbares."""
    if roh.get("status") != "BOOK":
        return None
    betrag = _betrag(roh.get("transaction_amount"))
    tag = _tag(roh)
    richtung = roh.get("credit_debit_indicator")
    if betrag is None or tag is None or richtung not in ("CRDT", "DBIT"):
        return None
    # Bei einer Ausgabe interessiert, wer das Geld bekam; beim Eingang, wer es schickte.
    ausgabe = richtung == "DBIT"
    gegen, konto = ("creditor", "creditor_account") if ausgabe else ("debtor", "debtor_account")
    zweck = _zweck(roh)
    return RoheBuchung(
        tag=tag,
        betrag=-betrag if richtung == "DBIT" else betrag,
        name=_text(roh.get(gegen), "name"),
        iban=_iban(roh.get(konto)),
        zweck=zweck,
        glaeubiger_id=glaeubiger_id(zweck),
        mandat=mandat(zweck, _text(roh, "reference_number"), _text(roh, "reference_number_schema")),
    )


def umsaetze(liste: Iterable[Any]) -> tuple[list[RoheBuchung], int]:
    """Gebuchte Umsätze mit Fingerabdruck, und wie viele übersprungen wurden.

    Mit ``entry_reference`` ist der Abdruck die Referenz der Bank: Sie bleibt
    über Sitzungen hinweg gleich, auch wenn die Bank den Text anders
    umbricht. Ohne sie zählt der Inhalt - wie beim Datei-Import.
    """
    mit: list[RoheBuchung] = []
    ohne: list[RoheBuchung] = []
    uebersprungen = 0
    for roh in liste:
        b = umsatz(roh) if isinstance(roh, Mapping) else None
        if b is None:
            uebersprungen += 1
            continue
        referenz = _text(roh, "entry_reference")
        if referenz:
            abdruck = hashlib.sha256(f"eb|{referenz}".encode()).hexdigest()
            mit.append(replace(b, fingerabdruck=abdruck))
        else:
            ohne.append(b)
    return mit + fingerabdruecke(ohne), uebersprungen


def ohne_doppelte(
    neu: Sequence[RoheBuchung], vorhanden: Iterable[tuple[dt.date, Decimal]]
) -> list[RoheBuchung]:
    """Was aus der *anderen* Quelle schon da ist, nach Tag und Betrag.

    Datei und Bank schreiben denselben Umsatz verschieden auf, der
    Fingerabdruck hilft deshalb nicht. Tag und Betrag stimmen aber überein -
    und zwei Kaffee am selben Tag zählen als zwei.
    """
    rest = Counter(vorhanden)
    bleibt = []
    for b in neu:
        if rest[(b.tag, b.betrag)] > 0:
            rest[(b.tag, b.betrag)] -= 1
            continue
        bleibt.append(b)
    return bleibt


def abrufbeginn(
    heute: dt.date, letzter_abruf_tag: dt.date | None, letzter_datei_tag: dt.date | None
) -> dt.date:
    if letzter_abruf_tag is not None:
        return letzter_abruf_tag - UEBERLAPPUNG
    if letzter_datei_tag is not None:
        # Inklusive: der Auszug kann mitten am Tag erstellt worden sein.
        return letzter_datei_tag
    return heute - ERSTER_RUECKBLICK


_SALDOARTEN = ("CLBD", "ITBD", "XPCD", "ITAV", "CLAV")


def saldo(liste: Sequence[Any], *, heute: dt.date) -> tuple[Decimal, dt.date] | None:
    """Der gebuchte Stand, wenn die Bank ihn nennt - sonst der nächstbeste."""
    gueltige = [s for s in liste if isinstance(s, Mapping) and _betrag(s.get("balance_amount"))]
    if not gueltige:
        return None
    rang = {art: i for i, art in enumerate(_SALDOARTEN)}
    beste = min(gueltige, key=lambda s: rang.get(str(s.get("balance_type")), len(rang)))
    wert = Decimal(str(beste["balance_amount"]["amount"]))
    stichtag = heute
    if isinstance(beste.get("reference_date"), str):
        with contextlib.suppress(ValueError):
            stichtag = dt.date.fromisoformat(beste["reference_date"][:10])
    return wert, stichtag


# ------------------------------------------------------------- Freigabe


def freigabe(gueltig_bis: dt.datetime | None, jetzt: dt.datetime) -> Freigabe:
    if gueltig_bis is None:
        return "wartet"
    if gueltig_bis <= jetzt:
        return "abgelaufen"
    if gueltig_bis - jetzt <= VORWARNUNG:
        return "laeuft_ab"
    return "aktiv"


def freigabe_bis(jetzt: dt.datetime, hoechstdauer_s: int | None) -> dt.datetime:
    if not hoechstdauer_s:
        return jetzt + UEBLICHE_FREIGABE
    return jetzt + min(dt.timedelta(seconds=hoechstdauer_s), LAENGSTE_FREIGABE)


_HERKUNFT = re.compile(
    r"^(https://[a-z0-9]([a-z0-9.-]*[a-z0-9])?(:\d{1,5})?"
    r"|http://(localhost|127\.0\.0\.1)(:\d{1,5})?)$"
)


def rueckkehr(herkunft: str) -> str:
    """Die Adresse, zu der die Bank zurückschickt - nur zu einer Seite dieses Pi.

    Nur Herkunft (Schema, Name, Port), kein Pfad: den setzt der Pi selbst.
    Unverschlüsselt nur lokal, sonst ginge der Code im Klartext durchs Netz.
    """
    if not _HERKUNFT.match(herkunft):
        raise RueckkehrUngueltig(
            "Die Bank kann nur zu einer verschlüsselten Adresse (https) zurückkehren."
        )
    return herkunft + RUECKKEHRPFAD


def neuer_zustand() -> str:
    return secrets.token_urlsafe(32)


def zustand_hash(roh: str) -> str:
    """In der Datenbank steht nur der Hash - ein Abzug verrät keine offene Anfrage."""
    return hashlib.sha256(roh.encode()).hexdigest()


# ---------------------------------------------------------------- Banken


@dataclass(frozen=True)
class Bank:
    name: str
    land: str
    beta: bool = False
    hoechstdauer: int | None = None


def banken(antwort: Mapping[str, Any]) -> list[Bank]:
    liste = []
    for roh in antwort.get("aspsps") or []:
        if not isinstance(roh, Mapping) or "personal" not in (roh.get("psu_types") or []):
            continue
        dauer = roh.get("maximum_consent_validity")
        liste.append(
            Bank(
                name=str(roh.get("name", "")),
                land=str(roh.get("country", "")),
                beta=bool(roh.get("beta")),
                hoechstdauer=dauer if isinstance(dauer, int) else None,
            )
        )
    return sorted(liste, key=lambda b: b.name.casefold())


def kontoname(bank: str, iban: str, produkt: str, vergeben: Iterable[str]) -> str:
    """Ein Name für ein Konto, das mit der Freigabe zum ersten Mal auftaucht."""
    teile = [bank.strip(), produkt.strip()] + ([f"…{iban[-4:]}"] if iban else [])
    basis = " ".join(t for t in teile if t)[:70] or "Bankkonto"
    belegt = set(vergeben)
    name, nummer = basis, 2
    while name in belegt:
        name, nummer = f"{basis} ({nummer})", nummer + 1
    return name
