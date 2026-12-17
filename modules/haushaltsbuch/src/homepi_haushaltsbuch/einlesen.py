"""Kontoauszüge lesen: CSV jeder Bank und camt.053. Rein - keine DB, kein await.

Jede Quelle, die später dazukommt (PSD2 über Enable Banking), liefert dieselbe
``RoheBuchung``. Dadurch muss der Abgleich nie wissen, woher eine Buchung
stammt - und ein Fehler in einem Leser bleibt in diesem Leser.

Die Banken schreiben ihre CSV-Dateien, wie es ihnen gefällt: Vorspann mit
IBAN und Kontostand, Semikolon oder Komma, Windows- oder UTF-8-Kodierung,
deutsche oder englische Spaltennamen. Statt eines Lesers je Bank gibt es
deshalb einen, der die Kopfzeile sucht und die Spalten an ihren Namen
erkennt. Wer einen neuen Aufbau findet, ergänzt ``SPALTEN`` - und einen Test.
"""

from __future__ import annotations

import csv
import datetime as dt
import hashlib
import io
import re
import xml.etree.ElementTree as ET
from collections import Counter
from collections.abc import Iterable, Sequence
from dataclasses import dataclass, field
from decimal import Decimal, InvalidOperation

from homepi_core import ServiceError

#: Mehr liest niemand von Hand durch, und eine Bankdatei über zwölf Monate
#: bleibt weit darunter. Die Grenze schützt den Pi vor einer falschen Datei.
GROESSTE_DATEI = 5 * 1024 * 1024


class DateiUnlesbar(ServiceError):
    status = 422
    title = "Datei nicht lesbar"


@dataclass(frozen=True)
class RoheBuchung:
    tag: dt.date
    betrag: Decimal
    name: str = ""
    iban: str = ""
    zweck: str = ""
    glaeubiger_id: str = ""
    mandat: str = ""
    fingerabdruck: str = ""


@dataclass
class Eingelesen:
    format: str
    buchungen: list[RoheBuchung] = field(default_factory=list)
    iban: str | None = None
    saldo: Decimal | None = None
    saldo_am: dt.date | None = None
    #: Vorgemerkte und unlesbare Zeilen. Sie stehen in der Antwort, damit
    #: niemand rätselt, warum die Datei 40 Zeilen hatte und 38 ankamen.
    uebersprungen: int = 0


# ------------------------------------------------------------- Einzelwerte

_NICHT_ZAHL = re.compile(r"[^\d.,+-]")


def betrag(text: str) -> Decimal:
    """'1.234,56-', '\u221212,00', '-13.99', '1,234.50', '+3.420,00 EUR' ..."""
    roh = text.strip().replace("\u2212", "-").replace("\u00a0", "")
    negativ = roh.endswith("-") or roh.startswith("-")
    ziffern = _NICHT_ZAHL.sub("", roh).strip("+-")
    if "," in ziffern and "." in ziffern:
        # Das Zeichen, das zuletzt kommt, trennt die Nachkommastellen.
        tausender = "." if ziffern.rfind(",") > ziffern.rfind(".") else ","
        ziffern = ziffern.replace(tausender, "").replace(",", ".")
    elif "," in ziffern:
        ziffern = ziffern.replace(".", "").replace(",", ".")
    elif ziffern.count(".") == 1 and len(ziffern.rsplit(".", 1)[1]) == 3:
        # "1.240" ist in einem deutschen Auszug ein Tausender, kein Komma.
        ziffern = ziffern.replace(".", "")
    try:
        wert = Decimal(ziffern)
    except InvalidOperation:
        raise DateiUnlesbar(f"Betrag '{text}' ist keine Zahl") from None
    return -wert if negativ else wert


_DATUMSFORMATE = ("%d.%m.%Y", "%d.%m.%y", "%Y-%m-%d", "%d/%m/%Y", "%Y-%m-%dT%H:%M:%S")


def datum(text: str) -> dt.date:
    roh = text.strip()[:19]
    for muster in _DATUMSFORMATE:
        try:
            return dt.datetime.strptime(roh, muster).date()
        except ValueError:
            continue
    raise DateiUnlesbar(f"Datum '{text}' ist nicht lesbar")


def _iban(text: str) -> str:
    return re.sub(r"\s", "", text).upper()


def _fingerabdruecke(buchungen: Sequence[RoheBuchung]) -> list[RoheBuchung]:
    """Ein Abdruck je Buchung, der beim zweiten Import derselbe ist.

    Zwei gleiche Zeilen in einer Datei - zwei Kaffee, selber Tag, selber
    Preis - bekommen eine laufende Nummer. Sonst hielte die Datenbank die
    zweite für einen doppelten Import und verwürfe sie.
    """
    gesehen: Counter[str] = Counter()
    fertig = []
    for b in buchungen:
        schluessel = "|".join((b.tag.isoformat(), str(b.betrag), b.name, b.iban, b.zweck, b.mandat))
        gesehen[schluessel] += 1
        abdruck = hashlib.sha256(f"{schluessel}|{gesehen[schluessel]}".encode()).hexdigest()
        fertig.append(
            RoheBuchung(
                tag=b.tag,
                betrag=b.betrag,
                name=b.name,
                iban=b.iban,
                zweck=b.zweck,
                glaeubiger_id=b.glaeubiger_id,
                mandat=b.mandat,
                fingerabdruck=abdruck,
            )
        )
    return fertig


# --------------------------------------------------------------------- CSV


def _schluessel(text: str) -> str:
    klein = text.lower()
    for alt, neu in (("ä", "ae"), ("ö", "oe"), ("ü", "ue"), ("ß", "ss")):
        klein = klein.replace(alt, neu)
    klein = re.sub(r"\((€|eur)\)", "eur", klein)
    return re.sub(r"[^a-z]", "", klein)


#: Spaltenname (vereinfacht) → Bedeutung. Die Reihenfolge der Bedeutungen
#: ist egal, ein Name gehört genau zu einer.
SPALTEN: dict[str, tuple[str, ...]] = {
    "datum": ("buchungsdatum", "buchungstag", "buchung", "datum", "date", "bookingdate"),
    "betrag": ("betrag", "betrageur", "umsatz", "amount", "betragineur", "umsatzineur"),
    "soll": ("soll", "sollbetrag"),
    "haben": ("haben", "habenbetrag"),
    "empfaenger": (
        "zahlungsempfaengerin",
        "zahlungsempfaenger",
        "empfaenger",
        "beguenstigter",
        "senderempfaenger",
        "auftraggeberempfaenger",
        "beguenstigterzahlungspflichtiger",
        "name",
        "gegenpartei",
        "partnername",
    ),
    "zahler": ("zahlungspflichtigerin", "zahlungspflichtiger", "auftraggeber"),
    "beschreibung": ("beschreibung", "description"),
    "iban": (
        "iban",
        "ibankontonr",
        "kontonummeriban",
        "gegenkontoiban",
        "ibangegenkonto",
        "partneriban",
    ),
    "zweck": ("verwendungszweck", "zweck", "purpose", "reference"),
    "glaeubiger": ("glaeubigerid", "glaeubigeridentifikation", "creditorid"),
    "mandat": ("mandatsreferenz", "mandat", "mandatereference"),
    "status": ("status",),
}
_BEDEUTUNG = {name: bedeutung for bedeutung, namen in SPALTEN.items() for name in namen}


def _dekodieren(roh: bytes) -> str:
    if roh.startswith(b"\xef\xbb\xbf"):
        return roh[3:].decode("utf-8")
    try:
        return roh.decode("utf-8")
    except UnicodeDecodeError:
        # Was nicht UTF-8 ist, kommt von einer deutschen Bank fast immer als
        # Windows-1252 - und dort gibt es keine Bytefolge, die scheitert.
        return roh.decode("cp1252")


def _spalten(zeile: Sequence[str]) -> dict[str, int] | None:
    belegt: dict[str, int] = {}
    for stelle, kopf in enumerate(zeile):
        bedeutung = _BEDEUTUNG.get(_schluessel(kopf))
        if bedeutung and bedeutung not in belegt:
            belegt[bedeutung] = stelle
    hat_betrag = "betrag" in belegt or ("soll" in belegt and "haben" in belegt)
    return belegt if "datum" in belegt and hat_betrag else None


def _kopf_finden(text: str) -> tuple[list[list[str]], int, dict[str, int]]:
    for trenner in (";", ",", "\t"):
        zeilen = list(csv.reader(io.StringIO(text), delimiter=trenner))
        for stelle, zeile in enumerate(zeilen[:30]):
            spalten = _spalten(zeile)
            if spalten:
                return zeilen, stelle, spalten
    raise DateiUnlesbar(
        "Keine Kopfzeile mit Buchungsdatum und Betrag gefunden. "
        "Ist das ein Umsatz-Export im CSV-Format?"
    )


_IBAN_MUSTER = re.compile(r"\b([A-Z]{2}\d{2}(?:\s?[A-Z0-9]){11,30})\b")
_DATUM_MUSTER = re.compile(r"\d{2}\.\d{2}\.\d{2,4}")


def _vorspann(zeilen: Iterable[Sequence[str]], ergebnis: Eingelesen) -> None:
    for zeile in zeilen:
        text = " ".join(zeile)
        if ergebnis.iban is None and (treffer := _IBAN_MUSTER.search(text)):
            ergebnis.iban = _iban(treffer.group(1))
        if "kontostand" in text.lower() and len(zeile) >= 2:
            try:
                ergebnis.saldo = betrag(zeile[-1])
            except DateiUnlesbar:
                continue
            if tag := _DATUM_MUSTER.search(text):
                ergebnis.saldo_am = datum(tag.group(0))


def _feld(zeile: Sequence[str], spalten: dict[str, int], bedeutung: str) -> str:
    stelle = spalten.get(bedeutung)
    if stelle is None or stelle >= len(zeile):
        return ""
    return zeile[stelle].strip()


def _csv(text: str) -> Eingelesen:
    zeilen, kopf, spalten = _kopf_finden(text)
    ergebnis = Eingelesen(format="csv")
    _vorspann(zeilen[:kopf], ergebnis)

    roh: list[RoheBuchung] = []
    for zeile in zeilen[kopf + 1 :]:
        if not any(zelle.strip() for zelle in zeile):
            continue
        if _feld(zeile, spalten, "status").lower().startswith("vorgemerkt"):
            ergebnis.uebersprungen += 1
            continue
        try:
            tag = datum(_feld(zeile, spalten, "datum"))
            if "betrag" in spalten:
                wert = betrag(_feld(zeile, spalten, "betrag"))
            else:
                soll = _feld(zeile, spalten, "soll")
                wert = -abs(betrag(soll)) if soll else betrag(_feld(zeile, spalten, "haben"))
        except DateiUnlesbar:
            # Fußzeilen ("Summe", "Alter Kontostand") sehen aus wie Buchungen
            # ohne Datum. Sie zählen, damit man sie bemerkt.
            ergebnis.uebersprungen += 1
            continue

        # Zwei Namensspalten (DKB): die Gegenseite ist, wer nicht man selbst
        # ist - beim Eingang der Zahler, beim Ausgang der Empfänger.
        name = _feld(zeile, spalten, "empfaenger")
        if "zahler" in spalten and (wert > 0 or not name):
            name = _feld(zeile, spalten, "zahler") or name
        beschreibung = _feld(zeile, spalten, "beschreibung")
        zweck = _feld(zeile, spalten, "zweck")
        if not name:
            name = beschreibung
        elif not zweck:
            zweck = beschreibung

        roh.append(
            RoheBuchung(
                tag=tag,
                betrag=wert,
                name=name,
                iban=_iban(_feld(zeile, spalten, "iban")),
                zweck=zweck,
                glaeubiger_id=_feld(zeile, spalten, "glaeubiger"),
                mandat=_feld(zeile, spalten, "mandat"),
            )
        )
    ergebnis.buchungen = _fingerabdruecke(roh)
    return ergebnis


# -------------------------------------------------------------------- camt


def _lokal(element: ET.Element) -> str:
    return element.tag.rsplit("}", 1)[-1]


def _kind(element: ET.Element | None, *pfad: str) -> ET.Element | None:
    for name in pfad:
        if element is None:
            return None
        element = next((k for k in element if _lokal(k) == name), None)
    return element


def _text(element: ET.Element | None, *pfad: str) -> str:
    ziel = _kind(element, *pfad)
    return (ziel.text or "").strip() if ziel is not None else ""


def _alle(element: ET.Element, name: str) -> list[ET.Element]:
    return [k for k in element.iter() if _lokal(k) == name]


def _vorzeichen(element: ET.Element, wert: str) -> Decimal:
    zahl = Decimal(wert)
    return -zahl if _text(element, "CdtDbtInd") == "DBIT" else zahl


def _tag(element: ET.Element | None) -> dt.date:
    text = _text(element, "Dt") or _text(element, "DtTm")
    return datum(text)


def _partei(element: ET.Element | None) -> str:
    if element is None:
        return ""
    return next((t.text.strip() for t in _alle(element, "Nm") if t.text), "")


def _camt(text: str) -> Eingelesen:
    if "<!DOCTYPE" in text or "<!ENTITY" in text:
        raise DateiUnlesbar("XML mit DOCTYPE wird nicht gelesen - ein Kontoauszug braucht keins")
    try:
        wurzel = ET.fromstring(text)
    except ET.ParseError as fehler:
        raise DateiUnlesbar(f"XML ist beschädigt: {fehler}") from None

    ergebnis = Eingelesen(format="camt.053")
    auszug = next(iter(_alle(wurzel, "Stmt") or _alle(wurzel, "Rpt")), None)
    if auszug is None:
        raise DateiUnlesbar("Kein camt-Kontoauszug: es fehlt der Abschnitt Stmt")

    ergebnis.iban = _iban(_text(auszug, "Acct", "Id", "IBAN")) or None
    for saldo in (k for k in auszug if _lokal(k) == "Bal"):
        if _text(saldo, "Tp", "CdOrPrtry", "Cd") in ("CLBD", "CLAV"):
            ergebnis.saldo = _vorzeichen(saldo, _text(saldo, "Amt"))
            ergebnis.saldo_am = _tag(_kind(saldo, "Dt"))
            break

    roh: list[RoheBuchung] = []
    for eintrag in (k for k in auszug if _lokal(k) == "Ntry"):
        status = _text(eintrag, "Sts", "Cd") or _text(eintrag, "Sts")
        if status != "BOOK":
            ergebnis.uebersprungen += 1
            continue
        wert = _vorzeichen(eintrag, _text(eintrag, "Amt"))
        details = _kind(eintrag, "NtryDtls", "TxDtls")
        parteien = _kind(details, "RltdPties")
        gegen = "Cdtr" if wert < 0 else "Dbtr"
        zweck = (
            " ".join((t.text or "").strip() for t in _alle(details, "Ustrd") if details is not None)
            if details is not None
            else ""
        )
        glaeubiger = ""
        if parteien is not None:
            glaeubiger = _text(parteien, "CdtrSchmeId", "Id", "PrvtId", "Othr", "Id")
        roh.append(
            RoheBuchung(
                tag=_tag(_kind(eintrag, "BookgDt")),
                betrag=wert,
                name=_partei(_kind(parteien, gegen)),
                iban=_iban(_text(parteien, f"{gegen}Acct", "Id", "IBAN")),
                zweck=zweck,
                glaeubiger_id=glaeubiger or _text(details, "Refs", "CdtrSchmeId"),
                mandat=_text(details, "Refs", "MndtId"),
            )
        )
    ergebnis.buchungen = _fingerabdruecke(roh)
    return ergebnis


# ------------------------------------------------------------------ Eingang


def lies(inhalt: bytes, dateiname: str) -> Eingelesen:
    """Erkennt das Format am Inhalt, nicht an der Endung."""
    if not inhalt.strip():
        raise DateiUnlesbar("Die Datei ist leer")
    if len(inhalt) > GROESSTE_DATEI:
        raise DateiUnlesbar("Die Datei ist größer als 5 MB - ist das ein Kontoauszug?")
    text = _dekodieren(inhalt)
    if text.lstrip().startswith("<"):
        return _camt(text)
    del dateiname  # Nur für spätere Meldungen; das Format sagt der Inhalt.
    return _csv(text)
