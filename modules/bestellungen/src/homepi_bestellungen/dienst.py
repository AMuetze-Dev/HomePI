"""Die Entscheidungen dieses Artefakts. Rein: keine Datenbank, kein await."""

from __future__ import annotations

import datetime as dt
import json
import re
import uuid
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass

from cryptography.fernet import Fernet, InvalidToken
from homepi_core import ServiceError


class VerkaeuferUnbekannt(ServiceError):
    status = 404
    title = "Verkäufer unbekannt"


class ProduktUnbekannt(ServiceError):
    status = 404
    title = "Produkt unbekannt"


class BestellungUnbekannt(ServiceError):
    status = 404
    title = "Bestellung unbekannt"


class NameVergeben(ServiceError):
    status = 409
    title = "Gibt es schon"


class NichtsAusgewaehlt(ServiceError):
    status = 409
    title = "Noch nichts ausgewählt"


class DateiUnbrauchbar(ServiceError):
    status = 422
    title = "Datei nicht lesbar"


class SchluesselFehlt(ServiceError):
    status = 503
    title = "Zugangsdaten nicht verfügbar"


class SchluesselPasstNicht(ServiceError):
    status = 503
    title = "Zugangsdaten nicht lesbar"


# ── Namen und Mengen ──────────────────────────────────────────────────────


def normalisiere(text: str) -> str:
    return " ".join(text.split())


def vergleich(text: str) -> str:
    """Woran zwei Namen als derselbe gelten: ohne Gross/klein und Leerraum."""
    return normalisiere(text).casefold()


def menge_text(menge: float) -> str:
    return f"{menge:.2f}".rstrip("0").rstrip(".").replace(".", ",")


def dateiname(verkaeufer: str, datum: dt.date) -> str:
    sauber = normalisiere(re.sub(r'[\\/:*?"<>|\x00-\x1f]', "", verkaeufer))
    return f"Bestellung {sauber} {datum.isoformat()}.pdf"


# ── Bestellen ─────────────────────────────────────────────────────────────


def pruefe_auswahl(mengen: Iterable[float]) -> None:
    if not any(m > 0 for m in mengen):
        raise NichtsAusgewaehlt("Es ist noch kein Produkt ausgewählt.")


def ist_dieselbe_bestellung(letzte: dt.date, *, offen: bool, heute: dt.date) -> bool:
    """Haelt ein neues PDF die letzte Bestellung fest oder eine neue?

    Wer nach dem PDF noch etwas aendert, soll keine zweite Bestellung im
    Archiv haben. Nur am selben Tag: wer das Zuruecksetzen vergisst,
    ueberschriebe sonst naechste Woche die Bestellung von heute.
    """
    return offen and letzte == heute


def pruefe_zugehoerig(gehoert: uuid.UUID, verkaeufer_id: uuid.UUID) -> None:
    if gehoert != verkaeufer_id:
        raise BestellungUnbekannt("Diese Bestellung gehört zu einem anderen Verkäufer.")


# ── Zugangsdaten verschluesseln ───────────────────────────────────────────

#: Aus der Umgebung und nicht aus der Datenbank: sonst laege er neben dem,
#: was er schuetzt.
SCHLUESSEL_VARIABLE = "BESTELLUNGEN_SCHLUESSEL"


def schluessel_aus(umgebung: Mapping[str, str]) -> bytes:
    roh = umgebung.get(SCHLUESSEL_VARIABLE, "").strip()
    if not roh:
        raise SchluesselFehlt(
            "Zugangsdaten und Kundennummern lassen sich gerade nicht speichern: Auf dem "
            f"Server fehlt der Schlüssel ({SCHLUESSEL_VARIABLE}). Bestellen geht trotzdem."
        )
    return roh.encode()


def verschluesseln(angaben: Mapping[str, str], schluessel: bytes) -> str:
    klartext = json.dumps(dict(angaben), ensure_ascii=False).encode()
    try:
        return str(Fernet(schluessel).encrypt(klartext).decode())
    except (ValueError, TypeError) as fehler:
        raise SchluesselFehlt(
            f"{SCHLUESSEL_VARIABLE} ist kein gültiger Fernet-Schlüssel (32 Byte, urlsicher base64)."
        ) from fehler


def entschluesseln(geheim: str, schluessel: bytes) -> dict[str, str]:
    try:
        roh = json.loads(Fernet(schluessel).decrypt(geheim.encode()))
    except (InvalidToken, ValueError, TypeError) as fehler:
        raise SchluesselPasstNicht(
            f"Die gespeicherten Zugangsdaten passen nicht zum Schlüssel ({SCHLUESSEL_VARIABLE}) "
            "auf dem Server. Bestellen geht trotzdem."
        ) from fehler
    return {str(k): str(v) for k, v in roh.items()}


# ── Excel-Blaetter deuten ─────────────────────────────────────────────────

MAX_NAME = 200
MAX_PACKUNG = 100

_PRODUKT = re.compile(r"(produkt|artikel|ware)(e|n|s)?(name|bezeichnung)?|bezeichnung")
_PACKUNG = re.compile(r"(verpackung|packung|gebinde|einheit|größe|vpe).*")
_MENGE = re.compile(r"(menge|anzahl|bestellmenge|stückzahl).*")
_KUNDENNUMMER = re.compile(
    r"^(?:kunden[\s-]*(?:nummer|nr)|kd[\s.-]*nr|kndr|knr|kundnr)\b\.?\s*:?\s*(.*)$",
    re.IGNORECASE,
)
#: So weit unten darf die Ueberschrift hoechstens stehen.
_KOPFZEILEN = 30


@dataclass(frozen=True, slots=True)
class Blatt:
    """Ein Tabellenblatt, wie es in der Datei steht."""

    name: str
    zeilen: Sequence[Sequence[object]]


@dataclass(frozen=True, slots=True)
class Ware:
    name: str
    packung: str

    @property
    def merkmal(self) -> tuple[str, str]:
        return vergleich(self.name), vergleich(self.packung)


def pruefe_neu(ware: Ware, vorhandene: Iterable[Ware]) -> None:
    if any(w.merkmal == ware.merkmal for w in vorhandene):
        zusatz = f" ({ware.packung})" if ware.packung else ""
        raise NameVergeben(f"„{ware.name}“{zusatz} steht schon in der Liste.")


@dataclass(frozen=True, slots=True)
class Deutung:
    """Was ein Blatt bedeutet. Der Verkaeufer heisst wie das Blatt."""

    verkaeufer: str
    kundennummer: str
    waren: tuple[Ware, ...]
    hinweise: tuple[str, ...]


def zelltext(wert: object) -> str:
    if wert is None:
        return ""
    if isinstance(wert, float):
        return str(int(wert)) if wert.is_integer() else str(wert).replace(".", ",")
    if isinstance(wert, dt.date):  # auch datetime
        return wert.strftime("%d.%m.%Y")
    return normalisiere(str(wert))


def ist_leer(blatt: Blatt) -> bool:
    return not any(zelltext(z) for zeile in blatt.zeilen for z in zeile)


def _spalte(zeile: Sequence[str], muster: re.Pattern[str]) -> int | None:
    for i, text in enumerate(zeile):
        if muster.fullmatch(re.sub(r"[^\w]", "", text.casefold())):
            return i
    return None


def _finde_kundennummer(zeilen: list[list[str]]) -> tuple[str, set[tuple[int, int]]]:
    """Die Nummer und die Zellen, aus denen sie stammt."""
    for z, zeile in enumerate(zeilen):
        for s, text in enumerate(zeile):
            treffer = _KUNDENNUMMER.match(text)
            if treffer is None:
                continue
            zellen = {(z, s)}
            if wert := treffer.group(1).strip():
                return wert, zellen
            for rechts in range(s + 1, len(zeile)):
                if zeile[rechts]:
                    return zeile[rechts], zellen | {(z, rechts)}
            if z + 1 < len(zeilen) and s < len(zeilen[z + 1]) and zeilen[z + 1][s]:
                return zeilen[z + 1][s], zellen | {(z + 1, s)}
            return "", zellen
    return "", set()


def deute(blatt: Blatt) -> Deutung:
    zeilen = [[zelltext(w) for w in zeile] for zeile in blatt.zeilen]
    kundennummer, belegt = _finde_kundennummer(zeilen)
    hinweise: list[str] = []

    kopf, name_s, packung_s, menge_s = -1, 0, None, None
    for i, zeile in enumerate(zeilen[:_KOPFZEILEN]):
        gefunden = _spalte(zeile, _PRODUKT)
        if gefunden is not None:
            kopf, name_s = i, gefunden
            packung_s, menge_s = _spalte(zeile, _PACKUNG), _spalte(zeile, _MENGE)
            break
    else:
        packung_s = 1
        hinweise.append(
            "Keine Überschrift „Produkt“ gefunden: Die erste Spalte gilt als Produkt, "
            "die zweite als Verpackung."
        )

    waren: dict[tuple[str, str], Ware] = {}
    daneben = False
    for z in range(kopf, len(zeilen)) if kopf >= 0 else range(len(zeilen)):
        zeile = zeilen[z]
        bekannt = {name_s, packung_s, menge_s}
        daneben = daneben or any(
            text and s not in bekannt and (z, s) not in belegt for s, text in enumerate(zeile)
        )
        if z == kopf:
            continue
        name = zeile[name_s] if name_s < len(zeile) and (z, name_s) not in belegt else ""
        if not name:
            continue
        packung = zeile[packung_s] if packung_s is not None and packung_s < len(zeile) else ""
        ware = Ware(name[:MAX_NAME], packung[:MAX_PACKUNG])
        waren.setdefault(ware.merkmal, ware)

    if daneben:
        hinweise.append("Angaben, die daneben stehen, werden nicht übernommen.")
    return Deutung(normalisiere(blatt.name), kundennummer, tuple(waren.values()), tuple(hinweise))


# ── Abgleich mit dem, was schon da ist ────────────────────────────────────


@dataclass(frozen=True, slots=True)
class BestandWare:
    id: uuid.UUID
    ware: Ware
    geloescht: bool = False


@dataclass(frozen=True, slots=True)
class Bestand:
    id: uuid.UUID
    name: str
    kundennummer: str
    geloescht: bool
    waren: tuple[BestandWare, ...]


@dataclass(frozen=True, slots=True)
class Plan:
    """Was beim Einlesen eines Blattes geschieht. Geloescht wird nie etwas."""

    #: Name des Blattes - daran waehlt der Benutzer aus, was er uebernimmt.
    blatt: str
    verkaeufer: str
    #: Der vorhandene Verkaeufer, sonst None.
    verkaeufer_id: uuid.UUID | None
    #: Nur gesetzt, wenn noch keine eingetragen ist.
    kundennummer: str
    neu: tuple[Ware, ...]
    #: Frueher entfernte Produkte, die wieder in der Liste stehen.
    wieder: tuple[uuid.UUID, ...]
    vorhanden: int
    hinweise: tuple[str, ...]


def _zusammengelegt(deutungen: Iterable[Deutung]) -> list[Deutung]:
    """Zwei Blaetter, die sich nur in der Schreibweise unterscheiden, sind ein
    Verkaeufer."""
    ergebnis: dict[str, Deutung] = {}
    for d in deutungen:
        merkmal = vergleich(d.verkaeufer)
        vorher = ergebnis.get(merkmal)
        if vorher is None:
            ergebnis[merkmal] = d
            continue
        waren = {w.merkmal: w for w in (*d.waren, *vorher.waren)}
        ergebnis[merkmal] = Deutung(
            vorher.verkaeufer,
            vorher.kundennummer or d.kundennummer,
            tuple(waren.values()),
            tuple(dict.fromkeys((*vorher.hinweise, *d.hinweise))),
        )
    return list(ergebnis.values())


def abgleich(deutungen: Iterable[Deutung], bestand: Iterable[Bestand]) -> list[Plan]:
    # Entfernte zuerst, damit ein lebender gleichen Namens sie ueberschreibt.
    sortiert = sorted(bestand, key=lambda b: not b.geloescht)
    nach_name = {vergleich(b.name): b for b in sortiert}

    plaene: list[Plan] = []
    for d in _zusammengelegt(deutungen):
        b = nach_name.get(vergleich(d.verkaeufer))
        waren = sorted(b.waren, key=lambda w: not w.geloescht) if b else []
        nach_merkmal = {w.ware.merkmal: w for w in waren}
        treffer = [nach_merkmal.get(w.merkmal) for w in d.waren]
        plaene.append(
            Plan(
                blatt=d.verkaeufer,
                verkaeufer=b.name if b else d.verkaeufer,
                verkaeufer_id=b.id if b else None,
                kundennummer="" if b and b.kundennummer else d.kundennummer,
                neu=tuple(w for w, t in zip(d.waren, treffer, strict=True) if t is None),
                wieder=tuple(t.id for t in treffer if t is not None and t.geloescht),
                vorhanden=sum(1 for t in treffer if t is not None and not t.geloescht),
                hinweise=d.hinweise,
            )
        )
    return plaene
