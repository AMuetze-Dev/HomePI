"""Die Entscheidungen dieses Artefakts.

REIN: keine Datenbank, kein await. Zwei Fragen werden hier beantwortet:

- **Zuordnung** - gehoert ein Angebot zu einem Eintrag der Liste? Ein Eintrag
  ist ein Begriff ("Milch") mit Unterbegriffen ("H-Milch", "Vollmilch") und
  Ausschluessen ("Buttermilch"). Es zaehlt das Grundwort: "Vollmilch" ist
  Milch, "Milchschokolade" ist Schokolade.
- **Empfehlung** - in welcher Kette spart die Liste am meisten? Gerechnet
  wird in Euro, (Streichpreis - Angebotspreis) x Anzahl. Ein Kasten Bier mit
  10 EUR Ersparnis schlaegt fuenf Artikel mit je 1 EUR.

Ketten ohne Streichpreis (Penny) stehen ausserhalb der Rangliste: ohne
Vergleichspreis waeren sie immer Erster oder immer Letzter.
"""

from __future__ import annotations

import re
import unicodedata
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from datetime import UTC, date, datetime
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
