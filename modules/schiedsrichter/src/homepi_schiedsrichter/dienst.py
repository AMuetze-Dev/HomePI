"""Die Entscheidungen dieses Artefakts.

REIN: keine Datenbank, kein await, keine Fixtures. Hier steht die ganze
Rechnung einer Spesenquittung - Fahrt, Mitfahrer, OePNV-Tarif, Spesen - und
was davon auf welchem Feld des Vordrucks landet.

Geld ist `Decimal` und wird erst am Ende auf Cent gerundet. Mit `float`
waere 0,1 + 0,2 nicht 0,3, und auf einer Quittung faellt jeder Cent auf.
"""

from __future__ import annotations

import datetime as dt
import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from decimal import ROUND_CEILING, ROUND_HALF_UP, Decimal
from typing import Literal
from urllib.parse import urlencode

from cryptography.fernet import Fernet, InvalidToken
from homepi_core import ServiceError

# ── Fehler ────────────────────────────────────────────────────────────────


class UngueltigeQuittung(ServiceError):
    status = 422
    title = "Quittung unvollständig"


class SpielUnbekannt(ServiceError):
    status = 404
    title = "Spiel unbekannt"


class AuftragUnbekannt(ServiceError):
    status = 404
    title = "Auftrag unbekannt"


class ZugangFehlt(ServiceError):
    status = 409
    title = "DFBnet-Zugang fehlt"


class SchluesselFehlt(ServiceError):
    status = 503
    title = "Schlüssel fehlt"


class SchluesselPasstNicht(ServiceError):
    status = 409
    title = "Schlüssel passt nicht"


class NurPruefdienst(ServiceError):
    status = 403
    title = "Nicht erlaubt"


class AuftragAbgeschlossen(ServiceError):
    status = 409
    title = "Auftrag abgeschlossen"


# ── Geld und Zahlen ───────────────────────────────────────────────────────

CENT = Decimal("0.01")


def euro(betrag: Decimal) -> Decimal:
    """Auf Cent, kaufmaennisch gerundet."""
    return betrag.quantize(CENT, rounding=ROUND_HALF_UP)


def _deutsch(zahl: str) -> str:
    """1,234.50 -> 1.234,50"""
    return zahl.replace(",", "_").replace(".", ",").replace("_", ".")


def euro_text(betrag: Decimal) -> str:
    return _deutsch(f"{euro(betrag):,.2f}")


def zahl_text(zahl: Decimal) -> str:
    """Ohne Nachkommastellen, wenn es eine ganze Zahl ist."""
    if zahl == zahl.to_integral_value():
        return f"{int(zahl)}"
    return _deutsch(f"{zahl.normalize():f}")


def km_text(km: Decimal) -> str:
    return f"{zahl_text(km)} km"


def satz_text(satz: Decimal) -> str:
    return f"× {euro_text(satz)} €"


# ── Die Quittung ──────────────────────────────────────────────────────────

ROLLEN: tuple[str, ...] = ("SR", "SRA1", "SRA2")
ROLLENNAMEN = {"SR": "Schiedsrichter", "SRA1": "Assistent 1", "SRA2": "Assistent 2"}

Verkehrsmittel = Literal["oepnv", "kfz", "mitfahrer"]
VERKEHRSMITTEL: tuple[str, ...] = ("oepnv", "kfz", "mitfahrer")


@dataclass(frozen=True, slots=True)
class Saetze:
    """Kilometersaetze. Ab Werk 0,30 EUR fuer den Fahrer und 0,03 EUR je
    Mitfahrer-km, gutgeschrieben dem Fahrer."""

    fahrer_km: Decimal = Decimal("0.30")
    mitfahrer_km: Decimal = Decimal("0.03")


@dataclass(frozen=True, slots=True)
class Fahrt:
    """Wie eine Person zum Spiel kam, und was sie an Spesen bekommt.

    - `oepnv`: der Fahrpreis `oepnv_betrag` (hin und zurueck).
    - `kfz`: `km_selbst` mal Fahrersatz.
    - `mitfahrer`: bei `mitfahrt_bei` fuer `km_mit` Kilometer. Der Fahrer
      bekommt dafuer den Mitfahrersatz, der Mitfahrer nichts. Faehrt er
      daneben ein Stueck selbst, steht das in `km_selbst`.
    """

    rolle: str
    verkehrsmittel: str
    oepnv_betrag: Decimal = Decimal(0)
    oepnv_text: str = ""
    km_selbst: Decimal = Decimal(0)
    mitfahrt_bei: str | None = None
    km_mit: Decimal = Decimal(0)
    fahrtkosten_von_hand: Decimal | None = None
    spesen: Decimal = Decimal(0)


@dataclass(frozen=True, slots=True)
class Posten:
    """Was eine Person bekommt, und wie es auf dem Vordruck steht."""

    rolle: str
    fahrtkosten: Decimal
    berechnet: Decimal
    von_hand: bool
    mitfahrer_km: Decimal
    mitfahrer_betrag: Decimal
    spesen: Decimal
    gesamt: Decimal
    #: Die vier Felder der Zeile "Fahrtkosten mit": Verkehrsmittel, Menge,
    #: Satz und eine zweite Zeile (Mitfahrer).
    zeile: tuple[str, str, str, str]


@dataclass(frozen=True, slots=True)
class Abrechnung:
    personen: list[Posten]
    gesamt: Decimal


def _pruefen(fahrten: Sequence[Fahrt]) -> dict[str, Fahrt]:
    je_rolle: dict[str, Fahrt] = {}
    for fahrt in fahrten:
        if fahrt.rolle not in ROLLEN:
            raise UngueltigeQuittung(
                f"Unbekannte Rolle {fahrt.rolle!r}: erlaubt sind SR, SRA1, SRA2"
            )
        if fahrt.rolle in je_rolle:
            raise UngueltigeQuittung(f"{fahrt.rolle} steht doppelt auf der Quittung")
        if fahrt.verkehrsmittel not in VERKEHRSMITTEL:
            raise UngueltigeQuittung(
                f"{fahrt.rolle}: unbekanntes Verkehrsmittel {fahrt.verkehrsmittel!r}"
            )
        werte = [fahrt.oepnv_betrag, fahrt.km_selbst, fahrt.km_mit, fahrt.spesen]
        if fahrt.fahrtkosten_von_hand is not None:
            werte.append(fahrt.fahrtkosten_von_hand)
        if any(w < 0 for w in werte):
            raise UngueltigeQuittung(f"{fahrt.rolle}: ein Betrag oder eine Strecke ist negativ")
        je_rolle[fahrt.rolle] = fahrt

    for fahrt in je_rolle.values():
        if fahrt.verkehrsmittel != "mitfahrer":
            continue
        fahrer = fahrt.mitfahrt_bei
        if not fahrer:
            raise UngueltigeQuittung(f"{fahrt.rolle} fährt mit - aber bei wem?")
        if fahrer == fahrt.rolle:
            raise UngueltigeQuittung(f"{fahrt.rolle} kann nicht bei sich selbst mitfahren")
        if fahrer not in je_rolle:
            raise UngueltigeQuittung(
                f"{fahrt.rolle} fährt bei {fahrer} mit, der ist nicht im Gespann"
            )
        if not _faehrt_selbst(je_rolle[fahrer]):
            raise UngueltigeQuittung(
                f"{fahrt.rolle} fährt bei {fahrer} mit, aber {fahrer} fährt nicht selbst"
            )
    return je_rolle


def _faehrt_selbst(fahrt: Fahrt) -> bool:
    return fahrt.verkehrsmittel == "kfz" or (
        fahrt.verkehrsmittel == "mitfahrer" and fahrt.km_selbst > 0
    )


def _zeile(fahrt: Fahrt, saetze: Saetze, mitfahrer_km: Decimal) -> tuple[str, str, str, str]:
    if fahrt.verkehrsmittel == "oepnv":
        # Hin und zurueck: zwei Fahrscheine, der Betrag ist beider Summe.
        einzeln = euro(fahrt.oepnv_betrag / 2)
        return ("ÖPNV", f"2x {euro_text(einzeln)} €", f"{euro_text(fahrt.oepnv_betrag)} €", "")
    zweite = (
        f"+ {km_text(mitfahrer_km)} Mitf. {satz_text(saetze.mitfahrer_km)}" if mitfahrer_km else ""
    )
    if fahrt.verkehrsmittel == "kfz":
        return ("Pkw", km_text(fahrt.km_selbst), satz_text(saetze.fahrer_km), zweite)
    bei = f"{km_text(fahrt.km_mit)} Mitf. bei {fahrt.mitfahrt_bei}"
    if fahrt.km_selbst > 0:
        return ("Pkw", km_text(fahrt.km_selbst), satz_text(saetze.fahrer_km), zweite or bei)
    return ("Mitfahrer", f"bei {fahrt.mitfahrt_bei}", km_text(fahrt.km_mit), zweite)


def abrechnen(fahrten: Sequence[Fahrt], saetze: Saetze) -> Abrechnung:
    """Die ganze Rechnung. Wirft `UngueltigeQuittung` mit einem Satz, der
    sagt, was nicht passt."""
    je_rolle = _pruefen(fahrten)

    mitgenommen: dict[str, Decimal] = {}
    for fahrt in je_rolle.values():
        if fahrt.verkehrsmittel == "mitfahrer" and fahrt.mitfahrt_bei:
            mitgenommen[fahrt.mitfahrt_bei] = (
                mitgenommen.get(fahrt.mitfahrt_bei, Decimal(0)) + fahrt.km_mit
            )

    personen: list[Posten] = []
    for rolle in ROLLEN:
        if rolle not in je_rolle:
            continue
        fahrt = je_rolle[rolle]
        mit_km = mitgenommen.get(rolle, Decimal(0))
        mit_betrag = euro(mit_km * saetze.mitfahrer_km)
        if fahrt.verkehrsmittel == "oepnv":
            berechnet = euro(fahrt.oepnv_betrag)
        else:
            berechnet = euro(fahrt.km_selbst * saetze.fahrer_km) + mit_betrag
        von_hand = fahrt.fahrtkosten_von_hand is not None
        fahrtkosten = (
            euro(fahrt.fahrtkosten_von_hand)
            if fahrt.fahrtkosten_von_hand is not None
            else berechnet
        )
        spesen = euro(fahrt.spesen)
        personen.append(
            Posten(
                rolle=rolle,
                fahrtkosten=fahrtkosten,
                berechnet=berechnet,
                von_hand=von_hand,
                mitfahrer_km=mit_km,
                mitfahrer_betrag=mit_betrag,
                spesen=spesen,
                gesamt=fahrtkosten + spesen,
                zeile=_zeile(fahrt, saetze, mit_km),
            )
        )
    return Abrechnung(personen=personen, gesamt=sum((p.gesamt for p in personen), Decimal(0)))


# ── OePNV ─────────────────────────────────────────────────────────────────

FUSSWEG = "Footpath"


def fahrzeit_ohne_fusswege(dauer: int, abschnitte: Sequence[tuple[str, int]]) -> int:
    """Die Fahrzeit, die fuer den Tarif zaehlt: ohne den Weg zur ersten und
    von der letzten Haltestelle. Ein Fussweg beim Umsteigen zaehlt mit."""
    if not abschnitte:
        return dauer
    if all(art == FUSSWEG for art, _ in abschnitte):
        return 0
    vorne = 0
    for art, minuten in abschnitte:
        if art != FUSSWEG:
            break
        vorne += minuten
    hinten = 0
    for art, minuten in reversed(abschnitte):
        if art != FUSSWEG:
            break
        hinten += minuten
    return max(0, dauer - vorne - hinten)


@dataclass(frozen=True, slots=True)
class Tarifstufe:
    name: str
    #: Bis zu wie vielen Tarifzonen sie reicht.
    zonen: int
    #: Wie lange der Fahrschein gilt.
    minuten: int
    preis: Decimal


#: VVO, Erwachsene, gueltig ab 1. April 2026
#: (https://www.vvo-online.de/de/tarif-tickets/tickets/fahrpreise-auf-einen-blick-118.cshtml).
TARIF_VVO: tuple[Tarifstufe, ...] = (
    Tarifstufe("Einzelfahrt TZ Dresden", 1, 60, Decimal("3.60")),
    Tarifstufe("Einzelfahrt 2 TZ", 2, 90, Decimal("6.30")),
    Tarifstufe("Einzelfahrt 3 TZ", 3, 120, Decimal("9.50")),
    Tarifstufe("Einzelfahrt Verbundraum", 99, 240, Decimal("12.60")),
)


@dataclass(frozen=True, slots=True)
class OepnvVorschlag:
    stufe: Tarifstufe
    zonen: int
    minuten: int
    #: Warum nicht der einfache Tarif - leer, wenn er gilt.
    grund: str

    @property
    def einfach(self) -> Decimal:
        return self.stufe.preis

    @property
    def betrag(self) -> Decimal:
        """Hin und zurueck."""
        return self.stufe.preis * 2

    @property
    def text(self) -> str:
        return f"2 × {self.stufe.name} à {euro_text(self.stufe.preis)} €"


def oepnv_vorschlag(
    zonen: int, minuten: int, tarif: Sequence[Tarifstufe] = TARIF_VVO
) -> OepnvVorschlag | None:
    """Der Fahrschein, der fuer Zonen **und** Fahrzeit reicht.

    Ueber 60 Minuten oder ueber die Grenze der Tarifzone Dresden hinaus gilt
    der hoehere Tarif. `None`, wenn keine Stufe reicht - dann traegt der
    Schiedsrichter den Preis von Hand ein.
    """
    for stufe in tarif:
        if stufe.zonen >= zonen and stufe.minuten >= minuten:
            gruende = []
            if zonen > tarif[0].zonen:
                gruende.append(f"über {zonen} Tarifzonen")
            if minuten > tarif[0].minuten:
                gruende.append(f"{minuten} Minuten Fahrt, länger als {tarif[0].minuten} Minuten")
            return OepnvVorschlag(stufe, zonen, minuten, ", ".join(gruende))
    return None


# ── Spielklasse ───────────────────────────────────────────────────────────


@dataclass(frozen=True, slots=True)
class Spesensatz:
    klasse: str
    sr: Decimal
    sra: Decimal

    def fuer(self, rolle: str) -> Decimal:
        return self.sr if rolle == "SR" else self.sra


def _satz(klasse: str, sr: int, sra: int) -> Spesensatz:
    return Spesensatz(klasse, Decimal(sr), Decimal(sra))


#: Entschaedigungssaetze im SVFD (Pflicht-, Aufstiegs- und Freundschaftsspiele),
#: https://www.svf-dresden.de/dokumente/entschaedigungssaetze-im-svfd/ - gelesen
#: am 06.12.2026, die Seite nennt kein Datum. Reihenfolge ist Absicht: Junioren
#: vor Herren, damit "Stadtliga C-Junioren" nicht als "Stadtliga C" gilt.
#: Ohne Angabe fuer SRA steht 0 - dort gibt es keine Assistenten.
SPESEN_SVFD: tuple[tuple[str, Spesensatz], ...] = (
    (r"\b[d-g]-?jun|\b[d-g]-?jgd|\b[d-g]-jugend", _satz("D- bis G-Junioren", 17, 0)),
    (r"\b[bc]-?jun|\b[bc]-?jgd|\b[bc]-jugend", _satz("B-/C-Junioren", 22, 20)),
    (r"\ba-?jun|\ba-?jgd|\ba-jugend", _satz("A-Junioren", 25, 20)),
    (r"senior|ü\s?\d\d|alte herren", _satz("Senioren", 25, 20)),
    (r"frauen", _satz("Stadtliga/Stadtklasse Frauen", 25, 20)),
    (r"freizeit", _satz("Freizeitsport", 25, 20)),
    (r"sparkassenoberliga|stadtoberliga", _satz("Stadtoberliga Herren", 40, 30)),
    (r"stadtliga\s*a\b", _satz("Stadtliga A Herren", 30, 25)),
    (r"stadtliga\s*[bc]\b", _satz("Stadtliga B/C Herren", 25, 20)),
    (r"stadtklasse", _satz("Stadtklasse Herren", 25, 20)),
)


def spesen_fuer(spielklasse: str) -> Spesensatz | None:
    """Der Spesensatz zur Spielklasse, oder `None`, wenn sie nicht in der
    Tabelle des SVFD steht (etwa Spiele auf Landesebene)."""
    text = spielklasse.casefold()
    if not text.strip() or km_abrechnung(spielklasse):
        return None
    for muster, satz in SPESEN_SVFD:
        if re.search(muster, text):
            return satz
    return None


def km_abrechnung(spielklasse: str) -> bool:
    """Ob nach Kilometern abgerechnet wird: Spiele auf Landesebene
    (Landesklasse, Landesliga, Landesfreundschaftsspiele). Sonst OePNV."""
    text = spielklasse.casefold()
    return "landes" in text or "sachsenliga" in text


# ── Verweise zum Nachpruefen ──────────────────────────────────────────────


def adresse(strasse: str, plz: str, ort: str) -> str:
    stadt = " ".join(t for t in (plz.strip(), ort.strip()) if t)
    return ", ".join(t for t in (strasse.strip(), stadt) if t)


def google_maps_url(start: str, ziel: str, *, oepnv: bool = False) -> str:
    return "https://www.google.com/maps/dir/?" + urlencode(
        {
            "api": "1",
            "origin": start,
            "destination": ziel,
            "travelmode": "transit" if oepnv else "driving",
        }
    )


# ── Auftraege ─────────────────────────────────────────────────────────────

AuftragZustand = Literal["angefordert", "laeuft", "fertig", "gescheitert"]
OFFEN: tuple[str, ...] = ("angefordert", "laeuft")


def ist_offen(zustand: str) -> bool:
    return zustand in OFFEN


def darf_abschliessen(zustand: str) -> None:
    if not ist_offen(zustand):
        raise AuftragAbgeschlossen(f"Der Auftrag ist schon {zustand}.")


#: Im Leerlauf haengt der Pruefdienst hier bis zu 25 Sekunden an einer
#: Anfrage. Wer laenger als 90 Sekunden nichts von ihm gehoert hat, darf
#: sagen, dass er nicht laeuft.
PRUEFDIENST_STILL_S = 90


def pruefdienst_zustand(
    jetzt: dt.datetime, zuletzt: dt.datetime | None, wartet: bool, konto_gesetzt: bool
) -> str:
    """bereit | still | fehlt."""
    if not konto_gesetzt:
        return "fehlt"
    if wartet:
        return "bereit"
    if zuletzt is None or (jetzt - zuletzt).total_seconds() > PRUEFDIENST_STILL_S:
        return "still"
    return "bereit"


DIENSTKONTO_VARIABLEN = ("SCHIEDSRICHTER_DIENSTKONTO", "STAFFELPILOT_DIENSTKONTO")


def dienstkonto_aus(umgebung: Mapping[str, str]) -> str:
    """Das Konto des Pruefdienstes. Ohne eigene Angabe dasselbe wie beim
    StaffelPilot - es ist derselbe Dienst."""
    for name in DIENSTKONTO_VARIABLEN:
        wert = umgebung.get(name, "").strip()
        if wert:
            return wert
    return ""


def ist_dienstkonto(name: str, *, verwalter: bool, dienstkonto: str) -> bool:
    """Der Name **und** das Recht - wer dem Konto das Recht nimmt, nimmt ihm
    auch den Blick auf alle Auftraege."""
    gesucht = dienstkonto.strip().casefold()
    return bool(gesucht) and verwalter and name.casefold() == gesucht


# ── Zugangsdaten verschluesseln ───────────────────────────────────────────

SCHLUESSEL_VARIABLEN = ("SCHIEDSRICHTER_SCHLUESSEL", "STAFFELPILOT_SCHLUESSEL")


def schluessel_aus(umgebung: Mapping[str, str]) -> bytes:
    """Der Fernet-Schluessel. Lieber gar nichts speichern als ein Passwort im
    Klartext."""
    for name in SCHLUESSEL_VARIABLEN:
        roh = umgebung.get(name, "").strip()
        if roh:
            return roh.encode()
    raise SchluesselFehlt(
        "SCHIEDSRICHTER_SCHLUESSEL ist nicht gesetzt. Ohne Schlüssel werden hier keine "
        "Zugangsdaten abgelegt."
    )


def verschluesseln(klartext: str, schluessel: bytes) -> str:
    try:
        return Fernet(schluessel).encrypt(klartext.encode()).decode()
    except (ValueError, TypeError) as fehler:
        raise SchluesselFehlt(
            "Der Schlüssel ist kein gültiger Fernet-Schlüssel (32 Byte, urlsicher base64)."
        ) from fehler


def entschluesseln(token: str, schluessel: bytes) -> str:
    try:
        return Fernet(schluessel).decrypt(token.encode()).decode()
    except (InvalidToken, ValueError, TypeError) as fehler:
        raise SchluesselPasstNicht(
            "Die hinterlegten Zugangsdaten passen nicht zum Schlüssel. Zugang neu eintragen."
        ) from fehler


# ── Spiele aus DFBnet ─────────────────────────────────────────────────────


def sortiert(spiele: Sequence[Mapping[str, object]], heute: dt.date) -> list[Mapping[str, object]]:
    def schluessel(spiel: Mapping[str, object]) -> tuple[int, float]:
        datum = dt.date.fromisoformat(str(spiel.get("datum") or "1970-01-01"))
        zeit = str(spiel.get("uhrzeit") or "00:00")
        stunden, _, minuten = zeit.partition(":")
        sekunden = int(stunden or 0) * 3600 + int(minuten or 0) * 60
        zeitpunkt = dt.datetime.combine(datum, dt.time()).timestamp() + sekunden
        if datum >= heute:
            return (0, zeitpunkt)
        return (1, -zeitpunkt)

    return sorted(spiele, key=schluessel)


# ── Antworten der Routendienste ───────────────────────────────────────────


def km_hin_und_zurueck(meter: float) -> Decimal:
    """Hin und zurueck, auf ganze Kilometer aufgerundet."""
    km = Decimal(str(meter)) * 2 / 1000
    return km.to_integral_value(rounding=ROUND_CEILING)


def zonen_aus(text: str) -> int:
    """'1 Tarifzone' -> 1, 'Verbundraum' -> 99. Ohne Angabe: eine Zone."""
    if "verbund" in text.casefold():
        return 99
    treffer = re.search(r"\d+", text)
    return int(treffer.group()) if treffer else 1


def _vvo_zeit_ms(wert: object) -> int | None:
    """'/Date(1797140940000-0000)/' -> 1797140940000."""
    treffer = re.search(r"\((\d+)", str(wert or ""))
    return int(treffer.group(1)) if treffer else None


def _fahrt_von_bis(teile: Sequence[object]) -> tuple[int, int] | None:
    """Abfahrt des ersten und Ankunft des letzten Fahrzeugs, in ms."""
    zeiten: list[tuple[int, int]] = []
    for teil in teile:
        if not isinstance(teil, Mapping):
            continue
        mot = teil.get("Mot")
        if not isinstance(mot, Mapping) or mot.get("Type") == FUSSWEG:
            continue
        halte = teil.get("RegularStops")
        if not isinstance(halte, list) or not halte:
            return None
        erster, letzter = halte[0], halte[-1]
        if not isinstance(erster, Mapping) or not isinstance(letzter, Mapping):
            return None
        ab = _vvo_zeit_ms(erster.get("DepartureTime"))
        an = _vvo_zeit_ms(letzter.get("ArrivalTime"))
        if ab is None or an is None:
            return None
        zeiten.append((ab, an))
    if not zeiten:
        return None
    return zeiten[0][0], zeiten[-1][1]


def oepnv_aus_route(route: Mapping[str, object]) -> OepnvVorschlag | None:
    """Eine Route der VVO-Auskunft als Tarifvorschlag.

    Die Fahrzeit laeuft von der Abfahrt des ersten bis zur Ankunft des
    letzten Fahrzeugs - so zaehlt kein Fussweg am Anfang oder Ende und auch
    kein Warten vor dem letzten Fussweg. Fehlen die Zeiten, bleibt die
    Gesamtdauer ohne die Fusswege an den Enden."""
    abschnitte: list[tuple[str, int]] = []
    teile = route.get("PartialRoutes")
    teile = teile if isinstance(teile, list) else []
    for teil in teile:
        if not isinstance(teil, Mapping):
            continue
        mot = teil.get("Mot")
        art = str(mot.get("Type") or "") if isinstance(mot, Mapping) else ""
        dauer = teil.get("Duration")
        abschnitte.append((art, int(dauer) if isinstance(dauer, int | float) else 0))
    von_bis = _fahrt_von_bis(teile)
    if von_bis is not None:
        minuten = max(0, round((von_bis[1] - von_bis[0]) / 60_000))
    else:
        gesamt = route.get("Duration")
        dauer = int(gesamt) if isinstance(gesamt, int | float) else 0
        minuten = fahrzeit_ohne_fusswege(dauer, abschnitte)
    return oepnv_vorschlag(zonen_aus(str(route.get("NumberOfFareZones") or "")), minuten)


def vvo_kennung(punkte: Sequence[str]) -> str | None:
    """Die Kennung des ersten Treffers aus /tr/pointfinder."""
    for punkt in punkte:
        kennung = punkt.split("|", 1)[0].strip()
        if kennung:
            return kennung
    return None


#: So frueh muss das Gespann am Platz sein: eine Stunde vor Anstoss.
VORLAUF_MIN = 60


def ankunft_spaetestens(datum: str, uhrzeit: str) -> str:
    # DFBnet schreibt "8:45", fromisoformat will "08:45".
    stunde, _, minute = (uhrzeit or "12:00").strip().partition(":")
    anstoss = dt.datetime.combine(
        dt.date.fromisoformat(datum), dt.time(int(stunde), int(minute or 0))
    )
    return (anstoss - dt.timedelta(minutes=VORLAUF_MIN)).isoformat()


# ── Vorgaben und Datei ────────────────────────────────────────────────────


def fahrplan_tag(datum: dt.date, heute: dt.date) -> dt.date:
    """Fuer vergangene Spiele kennt die Auskunft keinen Fahrplan mehr - dann
    der naechste gleiche Wochentag, dort faehrt in aller Regel dasselbe."""
    if datum >= heute:
        return datum
    return heute + dt.timedelta(days=(datum.weekday() - heute.weekday()) % 7)


def wohnort(plz: str, ort: str) -> str:
    return " ".join(t for t in (plz.strip(), ort.strip()) if t)


def ort_und_datum(ort: str, datum: dt.date) -> str:
    tag = datum.strftime("%d.%m.%Y")
    return f"{ort.strip()}, {tag}" if ort.strip() else tag


def dateiname(datum: dt.date, heim: str, gast: str) -> str:
    def sauber(text: str) -> str:
        return " ".join(re.sub(r'[\/:*?"<>|]+', " ", text).split())

    return f"SR-Quittung {datum.isoformat()} {sauber(heim)} - {sauber(gast)}.pdf"
