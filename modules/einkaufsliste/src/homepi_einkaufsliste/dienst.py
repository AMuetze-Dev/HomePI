"""Die Entscheidungen dieses Artefakts.

REIN: keine Datenbank, kein await. Drei Fragen werden hier beantwortet:

- **Zuordnung** - gehoert ein Angebot zu einem Eintrag der Liste? Ein Eintrag
  ist ein Begriff ("Milch") mit Unterbegriffen ("H-Milch", "Vollmilch") und
  Ausschluessen ("Buttermilch"). Es zaehlt das Grundwort: "Vollmilch" ist
  Milch, "Milchschokolade" ist Schokolade.
- **Empfehlung** - in welcher Kette spart die Liste am meisten? Gerechnet
  wird in Euro, (Streichpreis - Angebotspreis) x Anzahl. Ein Kasten Bier mit
  10 EUR Ersparnis schlaegt fuenf Artikel mit je 1 EUR.
- **Alexa** - was folgt aus dem Unterschied zwischen der Alexa-Liste und
  dieser? Verglichen wird beides mit dem zuletzt abgeglichenen Zustand.

Ketten ohne Streichpreis (Penny) stehen ausserhalb der Rangliste: ohne
Vergleichspreis waeren sie immer Erster oder immer Letzter.
"""

from __future__ import annotations

import re
import unicodedata
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, field, replace
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from enum import StrEnum

from homepi_core import ServiceError

# --- Fehler ------------------------------------------------------------------


class EintragUnbekannt(ServiceError):
    status = 404
    title = "Eintrag unbekannt"


class BegriffUnbekannt(ServiceError):
    status = 404
    title = "Begriff unbekannt"


class BegriffVergeben(ServiceError):
    status = 409
    title = "Begriff gibt es schon"


class MeldungUnbekannt(ServiceError):
    status = 404
    title = "Meldung unbekannt"


class MeldungErledigt(ServiceError):
    status = 409
    title = "Meldung ist schon entschieden"


class AbrufLaeuft(ServiceError):
    status = 409
    title = "Abruf läuft schon"


class AlexaUnvollstaendig(ServiceError):
    status = 503
    title = "Alexa-Anbindung unvollständig eingerichtet"


class AlexaNichtEingerichtet(ServiceError):
    status = 409
    title = "Alexa ist nicht angebunden"


# --- Ketten und Angebote -----------------------------------------------------


class Kette(StrEnum):
    PENNY = "penny"
    ALDI_NORD = "aldi_nord"
    KAUFLAND = "kaufland"
    NETTO = "netto"

    @property
    def anzeige(self) -> str:
        return _ANZEIGE[self]

    @property
    def hat_streichpreise(self) -> bool:
        """Penny nennt keinen Preis, an dem sich eine Ersparnis messen liesse."""
        return self is not Kette.PENNY


_ANZEIGE = {
    Kette.PENNY: "Penny",
    Kette.ALDI_NORD: "Aldi Nord",
    Kette.KAUFLAND: "Kaufland",
    Kette.NETTO: "Netto",
}


@dataclass(frozen=True, slots=True)
class Angebot:
    kette: Kette
    #: Eindeutig innerhalb der Kette und ihres Gueltigkeitszeitraums.
    kennung: str
    titel: str
    menge: str
    preis: Decimal
    streichpreis: Decimal | None
    #: "statt" oder "UVP" - wogegen die Kette ihre Ersparnis rechnet.
    streichpreis_art: str | None
    grundpreis: Decimal | None
    #: "kg", "l" oder was die Kette sonst nennt.
    grundeinheit: str | None
    #: "Kaufland Card", "Penny App", "Netto-App" - None heisst: fuer jeden.
    bedingung: str | None
    gueltig_von: date
    gueltig_bis: date
    bild: str | None
    link: str | None
    #: Die Marke, wenn die Kette sie getrennt nennt. Sie steht vorn im Titel,
    #: zaehlt aber nicht fuer die Zuordnung: SALZBURGMILCH Bergkaese ist Kaese.
    marke: str | None = None

    @property
    def produkt(self) -> str:
        """Der Titel ohne Marke - daran entscheidet sich die Zuordnung."""
        if self.marke and self.titel.startswith(self.marke):
            return self.titel[len(self.marke) :].strip() or self.titel
        return self.titel

    def gilt_am(self, tag: date) -> bool:
        return self.gueltig_von <= tag <= self.gueltig_bis

    @property
    def ersparnis_je_stueck(self) -> Decimal | None:
        if self.streichpreis is None or self.streichpreis <= self.preis:
            return None
        return self.streichpreis - self.preis


# --- Text --------------------------------------------------------------------

_LEER = re.compile(r"\s+")
_WORT = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*")
_FALTEN = str.maketrans({"ä": "a", "ö": "o", "ü": "u", "ß": "ss"})

#: Endungen der Mehrzahl: "Banane" findet "Bananen", "Ei" findet "Eier".
_MEHRZAHL = ("", "n", "en", "e", "s", "er", "nen")

#: Kuerzer als das, und ein Wort passt nur als ganzes Wort - sonst wird aus
#: "Brei" ein "Ei".
_MINDESTLAENGE_GRUNDWORT = 3


def normalisiere(text: str) -> str:
    """Einfache Leerzeichen, kein weiches Trennzeichen ("Butter\xadcroissants")."""
    return _LEER.sub(" ", text.replace("\xad", "")).strip()


def _falte(text: str) -> str:
    text = unicodedata.normalize("NFC", text.replace("\xad", "").lower()).translate(_FALTEN)
    return "".join(z for z in unicodedata.normalize("NFKD", text) if not unicodedata.combining(z))


def schluessel(text: str) -> str:
    """Vergleichsform: klein, ohne Umlaute, einfache Leerzeichen."""
    return normalisiere(_falte(text))


def _woerter(text: str) -> set[str]:
    """Woerter eines Produktnamens.

    Bei Bindestrichen zaehlt wie bei jedem Kompositum der letzte Teil:
    "H-Milch" ergibt "hmilch" und "milch", "Milch-Schnitte" aber "milchschnitte"
    und "schnitte" - eine Milchschnitte ist keine Milch.
    """
    ergebnis: set[str] = set()
    for wort in _WORT.findall(_falte(text)):
        ergebnis.add(wort.replace("-", ""))
        ergebnis.add(wort.rsplit("-", 1)[-1])
    return ergebnis


def _suchwoerter(text: str) -> list[str]:
    """Woerter eines Begriffs - Bindestriche zaehlen nicht als Grenze."""
    return [w.replace("-", "") for w in _WORT.findall(_falte(text))]


def _wort_passt(such: str, wort: str) -> bool:
    if len(such) < _MINDESTLAENGE_GRUNDWORT:
        return any(wort == such + endung for endung in _MEHRZAHL)
    return any(wort.endswith(such + endung) for endung in _MEHRZAHL)


def _ausdruck_passt(ausdruck: str, woerter: set[str]) -> bool:
    such = _suchwoerter(ausdruck)
    return bool(such) and all(any(_wort_passt(s, w) for w in woerter) for s in such)


#: "K lachs" und "Flammkuchen (k)": wo es gekauft werden soll - K Kaufland,
#: L Lidl. Auf der Liste bleibt es stehen, ein Angebot heisst nie so.
_LADEN_VORN = re.compile(r"^([kl])\s+(.+)$", re.IGNORECASE)
_LADEN_HINTEN = re.compile(r"^(.+?)\s*\(\s*[kl]\s*\)$", re.IGNORECASE)


def ohne_ladenkuerzel(text: str) -> str:
    """Der Text, nach dem Angebote gesucht werden."""
    text = normalisiere(text)
    if vorn := _LADEN_VORN.match(text):
        text = vorn[2]
    if hinten := _LADEN_HINTEN.match(text):
        text = hinten[1]
    return text


# --- Zuordnung ---------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class Begriff:
    name: str
    unterbegriffe: tuple[str, ...] = ()
    ausschluesse: tuple[str, ...] = ()
    #: Kein Begriff der Liste, sondern was jemand eingetippt hat - oft eine
    #: Marke ("Nutella", "Radeberger"). Dann zaehlt der ganze Titel.
    freitext: bool = False


def passt(begriff: Begriff, produkt: str) -> bool:
    """Gehoert dieses Produkt zum Begriff?"""
    woerter = _woerter(produkt)
    if any(_ausdruck_passt(a, woerter) for a in begriff.ausschluesse):
        return False
    return any(_ausdruck_passt(a, woerter) for a in (begriff.name, *begriff.unterbegriffe))


def suchbegriff(text: str, begriffe: Iterable[Begriff]) -> Begriff:
    """Welcher Begriff steht hinter dem Text eines Eintrags?

    Der Name eines Begriffs bringt ihn ganz mit. Ein Unterbegriff wird enger:
    wer "H-Milch" schreibt, will H-Milch und nicht jede Milch - die
    Ausschluesse gelten trotzdem. Alles andere ist Freitext.
    """
    text = ohne_ladenkuerzel(text)
    gesucht = schluessel(text)
    for begriff in begriffe:
        if schluessel(begriff.name) == gesucht:
            return begriff
        if any(schluessel(u) == gesucht for u in begriff.unterbegriffe):
            return Begriff(normalisiere(text), (), begriff.ausschluesse)
    return Begriff(normalisiere(text), freitext=True)


# --- Empfehlung --------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class Posten:
    """Ein offener Eintrag der Liste, wie die Empfehlung ihn braucht."""

    id: str
    text: str
    anzahl: int


@dataclass(frozen=True, slots=True)
class Treffer:
    posten_id: str
    posten_text: str
    #: Name des Begriffs - damit meldet man eine falsche Zuordnung.
    begriff: str
    anzahl: int
    angebot: Angebot
    #: Fuer die ganze Anzahl. None, wenn die Kette keinen Vergleichspreis nennt.
    ersparnis: Decimal | None


@dataclass(frozen=True, slots=True)
class Kettenwertung:
    kette: Kette
    ersparnis: Decimal
    treffer: tuple[Treffer, ...]
    #: Treffer ohne Streichpreis - sie zaehlen, aber ohne Betrag.
    ohne_ersparnis: int


@dataclass(frozen=True, slots=True)
class Empfehlung:
    tag: date
    rangliste: tuple[Kettenwertung, ...]
    #: Ketten ohne Streichpreise, etwa Penny: Treffer und Preise, kein Rang.
    ohne_rangliste: tuple[Kettenwertung, ...]
    #: Eintraege, fuer die keine Kette ein Angebot hat.
    ohne_treffer: tuple[str, ...]
    empfohlen: Kette | None = field(default=None)


def _rangfolge(angebot: Angebot) -> tuple[bool, str, Decimal, Decimal]:
    """Bei mehreren passenden Angeboten einer Kette zaehlt der niedrigste
    Grundpreis; wer keinen nennt, kommt danach und wird am Preis gemessen."""
    return (
        angebot.grundpreis is None,
        angebot.grundeinheit or "",
        angebot.grundpreis or Decimal(0),
        angebot.preis,
    )


def empfehle(
    posten: Sequence[Posten],
    angebote: Sequence[Angebot],
    begriffe: Sequence[Begriff],
    ausgeschlossen: set[tuple[str, str]],
    tag: date,
) -> Empfehlung:
    """Wo lohnt sich der Einkauf am ``tag``?

    ``ausgeschlossen`` sind bestaetigte Falschmeldungen als Paare aus
    ``schluessel(begriff)`` und ``schluessel(produkt)``.
    """
    gueltig = [a for a in angebote if a.gilt_am(tag)]
    treffer_je_kette: dict[Kette, list[Treffer]] = {}
    ohne_treffer: list[str] = []

    for eintrag in posten:
        begriff = suchbegriff(eintrag.text, begriffe)
        name = schluessel(begriff.name)
        passende: dict[Kette, list[Angebot]] = {}
        for angebot in gueltig:
            if (name, schluessel(angebot.titel)) in ausgeschlossen:
                continue
            # Ein Begriff wie "Milch" sieht nur das Produkt - sonst waere
            # "SALZBURGMILCH Bergkaese" Milch. Freitext sieht auch die Marke.
            text = angebot.titel if begriff.freitext else angebot.produkt
            if passt(begriff, text):
                passende.setdefault(angebot.kette, []).append(angebot)
        if not passende:
            ohne_treffer.append(eintrag.text)
            continue
        for kette, kandidaten in passende.items():
            bestes = min(kandidaten, key=_rangfolge)
            je_stueck = bestes.ersparnis_je_stueck if kette.hat_streichpreise else None
            treffer_je_kette.setdefault(kette, []).append(
                Treffer(
                    posten_id=eintrag.id,
                    posten_text=eintrag.text,
                    begriff=begriff.name,
                    anzahl=eintrag.anzahl,
                    angebot=bestes,
                    ersparnis=None if je_stueck is None else je_stueck * eintrag.anzahl,
                )
            )

    wertungen = [
        Kettenwertung(
            kette=kette,
            ersparnis=sum((t.ersparnis for t in treffer if t.ersparnis is not None), Decimal(0)),
            treffer=tuple(treffer),
            ohne_ersparnis=sum(t.ersparnis is None for t in treffer),
        )
        for kette, treffer in treffer_je_kette.items()
    ]
    rangliste = sorted(
        (w for w in wertungen if w.kette.hat_streichpreise),
        key=lambda w: (-w.ersparnis, -len(w.treffer), w.kette.anzeige),
    )
    ohne_rangliste = sorted(
        (w for w in wertungen if not w.kette.hat_streichpreise), key=lambda w: w.kette.anzeige
    )
    empfohlen = rangliste[0].kette if rangliste and rangliste[0].ersparnis > 0 else None
    return Empfehlung(
        tag=tag,
        rangliste=tuple(rangliste),
        ohne_rangliste=tuple(ohne_rangliste),
        ohne_treffer=tuple(ohne_treffer),
        empfohlen=empfohlen,
    )


# --- Offline: wer gewinnt? ---------------------------------------------------


def zeitpunkt(geraet: datetime, jetzt: datetime) -> datetime:
    """Die Uhrzeit einer Aenderung, wie sie zaehlt.

    Sie kommt vom Geraet - eine Aenderung aus dem Funkloch wird erst spaeter
    gesendet, gilt aber, wann sie gemacht wurde. Eine Uhr aus der Zukunft wird
    auf jetzt gekappt: sonst schluege dieses Geraet jede spaetere Aenderung.
    """
    if geraet.tzinfo is None:
        geraet = geraet.replace(tzinfo=UTC)
    return min(geraet, jetzt)


def uebernimm(bestand: datetime | None, neu: datetime) -> bool:
    """Je Feld gewinnt die juengere Aenderung; bei Gleichstand der Bestand."""
    return bestand is None or neu > bestand


def zusammenfuehren(
    bestand: Mapping[str, datetime | None], neu: Mapping[str, object], zeit: datetime
) -> dict[str, object]:
    """Welche Felder einer Aenderung gelten, samt ihrem neuen ``*_stand``.

    ``bestand`` nennt je Feld, wann es zuletzt geaendert wurde.
    """
    felder: dict[str, object] = {}
    for feld, wert in neu.items():
        if uebernimm(bestand.get(feld), zeit):
            felder[feld] = wert
            felder[f"{feld}_stand"] = zeit
    return felder


def pruefe_entscheidbar(status: str) -> None:
    """Eine Meldung wird einmal entschieden - danach gilt die Entscheidung."""
    if status != "offen":
        raise MeldungErledigt(f"Diese Meldung ist schon {status}.")


# --- Alexa: Zugang und Stoerung ----------------------------------------------

#: Das Token schaltet die Anbindung ein. Ohne Token zeigt die Seite nichts
#: davon, und der Zeitplaner tut nichts.
HA_TOKEN = "EINKAUFSLISTE_HA_TOKEN"
HA_URL = "EINKAUFSLISTE_HA_URL"
HA_LISTE = "EINKAUFSLISTE_HA_LISTE"
#: Wie sie in der Verwaltung heissen.
HA_WORT = {HA_URL: "Adresse", HA_TOKEN: "Token", HA_LISTE: "Liste"}

#: So lange darf der Abgleich ausfallen, bevor die Seite es sagt - ein Neustart
#: von Home Assistant ist keine Meldung wert.
STOERUNG_NACH = timedelta(minutes=30)


@dataclass(frozen=True, slots=True)
class AlexaZugang:
    url: str
    token: str = field(repr=False)
    #: Die To-do-Liste in Home Assistant. Ihr Name enthaelt die Mailadresse des
    #: Amazon-Kontos - er gehoert nicht in Adressen, Fehler oder Protokolle.
    liste: str = field(repr=False)


def alexa_zugang_aus(umgebung: Mapping[str, str]) -> AlexaZugang | None:
    token, url, liste = (umgebung.get(n, "").strip() for n in (HA_TOKEN, HA_URL, HA_LISTE))
    if not token:
        return None
    fehlt = [name for name, wert in ((HA_URL, url), (HA_LISTE, liste)) if not wert]
    if fehlt:
        raise AlexaUnvollstaendig(
            f"Für Home Assistant fehlt noch: {' und '.join(HA_WORT[n] for n in fehlt)}. "
            "Eintragen lässt es sich in der Verwaltung unter „Schlüssel & Dienste“."
        )
    return AlexaZugang(url.rstrip("/"), token, liste)


def alexa_eingeschaltet(umgebung: Mapping[str, str]) -> bool:
    return bool(umgebung.get(HA_TOKEN, "").strip())


def alexa_gestoert(letzter_erfolg: datetime | None, fehler: str | None, jetzt: datetime) -> bool:
    if letzter_erfolg is None:
        return fehler is not None
    return jetzt - letzter_erfolg > STOERUNG_NACH


# --- Alexa: Menge ------------------------------------------------------------

_ZAHLWOERTER = {
    "ein": 1,
    "eine": 1,
    "einen": 1,
    "zwei": 2,
    "drei": 3,
    "vier": 4,
    "fünf": 5,
    "sechs": 6,
    "sieben": 7,
    "acht": 8,
    "neun": 9,
    "zehn": 10,
    "elf": 11,
    "zwölf": 12,
}
_MENGE = re.compile(
    rf"^(\d{{1,2}}|{'|'.join(_ZAHLWOERTER)})(?:\s*[x\u00d7])?\s+(\S+)(?:\s+(.+))?$", re.IGNORECASE
)
#: "500 g Hackfleisch" sind nicht 500 Stueck.
_MASSE = frozenset(
    {"g", "gr", "gramm", "kg", "kilo", "kilogramm", "mg"}
    | {"ml", "cl", "dl", "l", "liter", "milliliter", "pfund"}
)
#: Sagt nur "Stueck" und faellt weg. "Dosen" und "Flaschen" bleiben stehen:
#: zwei Dosen Mais sind etwas anderes als zwei Mais.
_STUECKE = frozenset(
    {"packung", "packungen", "pack", "packs", "päckchen", "pck"}
    | {"stück", "stücke", "stck", "stk"}
)
_TEXT_MAX = 100


def zerlege_menge(gesagt: str) -> tuple[str, int]:
    """ "zwei Milch" ist Milch, zweimal. Was keine Stueckzahl ist, bleibt Text."""
    text = normalisiere(gesagt)
    if laden := _LADEN_VORN.match(text):
        rest, anzahl = zerlege_menge(laden[2])
        return f"{laden[1]} {rest}", anzahl
    treffer = _MENGE.match(text)
    if treffer is None:
        return text, 1
    zahl, erstes, rest = treffer[1].lower(), treffer[2], treffer[3]
    anzahl = _ZAHLWOERTER.get(zahl) or int(zahl)
    wort = erstes.lower().rstrip(".")
    if anzahl == 0 or wort in _MASSE:
        return text, 1
    if wort in _STUECKE:
        return (rest, anzahl) if rest else (text, 1)
    return f"{erstes} {rest}" if rest else erstes, anzahl


# --- Alexa: Abgleich ---------------------------------------------------------

#: Verschwinden so viele Artikel auf einmal, kann auch Amazon eine leere Liste
#: geschickt haben. Dann gilt es erst, wenn sie beim naechsten Mal noch fehlen.
VERDAECHTIG_VIELE = 3
#: Etwas unter dem Takt von fuenf Minuten - und lang genug, dass zweimal auf
#: den Knopf druecken den Schutz nicht aushebelt.
VERMISST_MINDESTENS = timedelta(minutes=4)


@dataclass(frozen=True, slots=True)
class AlexaArtikel:
    uid: str
    text: str
    offen: bool


@dataclass(frozen=True, slots=True)
class Zeile:
    """Ein Eintrag dieser Liste, wie der Abgleich ihn braucht."""

    id: str
    text: str
    erledigt: bool


@dataclass(frozen=True, slots=True)
class Verknuepfung:
    """Welcher Alexa-Artikel zu welchem Eintrag gehoert."""

    uid: str
    #: None: der Eintrag wurde hier geloescht.
    eintrag_id: str | None
    #: War er beim letzten Abgleich offen? Daran zeigt sich, welche Seite sich
    #: seitdem geaendert hat.
    offen: bool
    #: Was wir an Alexa gesendet haben und Alexa noch nicht bestaetigt hat.
    gesendet: bool | None = None
    vermisst_seit: datetime | None = None


@dataclass(slots=True)
class NeuerEintrag:
    text: str
    anzahl: int
    uids: list[str]


@dataclass(slots=True)
class Abgleich:
    """Was zu tun ist. Ausgefuehrt wird es in ``alexa.py``."""

    neu: list[NeuerEintrag] = field(default_factory=list)
    #: Eintraege dieser Liste.
    abhaken: list[str] = field(default_factory=list)
    oeffnen: list[str] = field(default_factory=list)
    #: Alexa-Kennung -> soll offen sein.
    senden: dict[str, bool] = field(default_factory=dict)
    #: Neue und geaenderte Verknuepfungen; unveraenderte fehlen.
    verknuepfungen: list[Verknuepfung] = field(default_factory=list)
    vergessen: list[str] = field(default_factory=list)


def gleiche_ab(
    artikel: Sequence[AlexaArtikel],
    zeilen: Sequence[Zeile],
    verknuepft: Sequence[Verknuepfung],
    jetzt: datetime,
) -> Abgleich:
    """Vergleicht beide Listen mit dem Stand des letzten Abgleichs.

    Je Artikel gibt es nur offen oder nicht. Hat sich seit dem letzten Abgleich
    eine Seite geaendert, folgt die andere; haben sich beide geaendert, stehen
    sie schon gleich. Einen Widerspruch gibt es deshalb nicht.
    """
    ergebnis = Abgleich()
    in_alexa = {a.uid: a for a in artikel}
    je_zeile = {z.id: z for z in zeilen}
    unbekannt = [a for a in artikel if a.offen and a.uid not in {v.uid for v in verknuepft}]
    #: Eintraege, die in Alexa noch als offener Artikel stehen.
    noch_offen = {
        v.eintrag_id for v in verknuepft if (a := in_alexa.get(v.uid)) is not None and a.offen
    }
    frisch_vermisst = [v for v in verknuepft if v.uid not in in_alexa and v.vermisst_seit is None]
    abwarten = len(frisch_vermisst) >= VERDAECHTIG_VIELE

    def merke(alt: Verknuepfung, offen: bool, gesendet: bool | None = None) -> None:
        neu = Verknuepfung(alt.uid, alt.eintrag_id, offen, gesendet)
        if neu != alt:
            ergebnis.verknuepfungen.append(neu)

    def hake_ab(eintrag_id: str) -> None:
        if eintrag_id not in ergebnis.abhaken:
            ergebnis.abhaken.append(eintrag_id)

    for v in verknuepft:
        zeile = je_zeile.get(v.eintrag_id) if v.eintrag_id is not None else None
        hier = zeile is not None and not zeile.erledigt
        a = in_alexa.get(v.uid)

        if a is None:
            if v.vermisst_seit is None and abwarten:
                ergebnis.verknuepfungen.append(replace(v, vermisst_seit=jetzt))
                continue
            if v.vermisst_seit is not None and jetzt - v.vermisst_seit < VERMISST_MINDESTENS:
                continue
            ergebnis.vergessen.append(v.uid)
            zuletzt = v.offen if v.gesendet is None else v.gesendet
            if zeile is not None and hier and zuletzt and zeile.id not in noch_offen:
                hake_ab(zeile.id)
            continue

        zuletzt = v.offen
        if v.gesendet is not None:
            if a.offen != v.gesendet:
                # Noch nicht bestaetigt: vielleicht antwortet Amazon mit einem
                # alten Stand. Bis dahin gilt, was hier steht.
                ergebnis.senden[v.uid] = hier
                merke(v, v.offen, v.gesendet)
                continue
            zuletzt = v.gesendet

        if a.offen == hier:
            if not hier and zeile is None:
                ergebnis.vergessen.append(v.uid)
            else:
                merke(v, hier)
        elif hier != zuletzt:
            # Hier geaendert - Alexa folgt.
            if hier and v.eintrag_id in noch_offen:
                ergebnis.vergessen.append(v.uid)
                continue
            if hier:
                noch_offen.add(v.eintrag_id)
            ergebnis.senden[v.uid] = hier
            merke(v, zuletzt)
        elif a.offen:
            # In Alexa wieder geoeffnet.
            if zeile is None:
                ergebnis.vergessen.append(v.uid)
                unbekannt.append(a)
            else:
                if zeile.id not in ergebnis.oeffnen:
                    ergebnis.oeffnen.append(zeile.id)
                merke(v, True)
        elif zeile is not None and zeile.id in noch_offen:
            # Der Artikel stand doppelt in Alexa und steht dort noch einmal.
            ergebnis.vergessen.append(v.uid)
        elif zeile is not None:
            hake_ab(zeile.id)
            merke(v, False)

    offene = {
        schluessel(z.text): z.id for z in zeilen if not z.erledigt and z.id not in ergebnis.abhaken
    }
    neue: dict[str, NeuerEintrag] = {}
    for a in unbekannt:
        text, anzahl = zerlege_menge(a.text)
        text = text[:_TEXT_MAX].strip()
        if not text:
            continue
        name = schluessel(text)
        if name in offene:
            ergebnis.verknuepfungen.append(Verknuepfung(a.uid, offene[name], True))
        elif name in neue:
            neue[name].uids.append(a.uid)
        else:
            neue[name] = NeuerEintrag(text, anzahl, [a.uid])
    ergebnis.neu = list(neue.values())
    return ergebnis
