"""Themenbloecke und Statistik eines Abends.

Rein wie ``dienst.py``: Der Router liest Fragen und Antworten, hier wird
nur gezaehlt. Ein **Block** ist eine Folge von Fragen derselben Kategorie in
der Reihenfolge des Katalogs - Kategorien sind die Themen, die es schon gibt;
eine eigene Blockverwaltung braeuchte niemand zu pflegen.
"""

from __future__ import annotations

from collections.abc import Hashable, Iterable, Mapping, Sequence, Set
from dataclasses import dataclass, field

from . import dienst

OHNE_KATEGORIE = "Ohne Kategorie"


@dataclass(frozen=True, slots=True)
class Fragebild:
    id: str
    nummer: int
    text: str
    kategorie: str


@dataclass(frozen=True, slots=True)
class Ergebnis:
    """Was ein Teilnehmer bei einer Frage bekam. ``wer`` ist Spieler oder Team."""

    frage_id: str
    wer: Hashable
    punkte: int
    #: None: nicht bewertet - zaehlt in keine Quote.
    richtig: bool | None


@dataclass(frozen=True, slots=True)
class Block:
    titel: str
    fragen: list[str]


@dataclass(frozen=True, slots=True)
class Blockstand:
    titel: str
    anzahl: int
    gespielt: int
    fertig: bool
    rangliste: list[dienst.Rang]


@dataclass(frozen=True, slots=True)
class FrageQuote:
    nummer: int
    text: str
    kategorie: str
    richtig: int
    antworten: int
    quote: float | None


@dataclass(frozen=True, slots=True)
class Statistik:
    je_frage: list[FrageQuote]
    quote: float | None
    schwerste: FrageQuote | None
    leichteste: FrageQuote | None
    #: Name -> Punkte nach jeder gespielten Frage, in Spielreihenfolge.
    verlauf: dict[str, list[int]] = field(default_factory=dict)


def _titel(kategorie: str) -> str:
    return kategorie.strip() or OHNE_KATEGORIE


def bloecke(fragen: Sequence[Fragebild]) -> list[Block]:
    """Aufeinanderfolgende Fragen gleicher Kategorie bilden einen Block -
    gross/klein und Leerzeichen egal, benannt nach der ersten Schreibweise."""
    teile: list[Block] = []
    for frage in fragen:
        titel = _titel(frage.kategorie)
        if teile and teile[-1].titel.casefold() == titel.casefold():
            teile[-1].fragen.append(frage.id)
        else:
            teile.append(Block(titel=titel, fragen=[frage.id]))
    return teile


def _summen(
    ergebnisse: Iterable[Ergebnis], fragen: Set[str], teilnehmer: Mapping[Hashable, str]
) -> dict[Hashable, int]:
    summe = dict.fromkeys(teilnehmer, 0)
    for e in ergebnisse:
        if e.frage_id in fragen and e.wer in summe:
            summe[e.wer] += e.punkte
    return summe


def blockstand(
    block: Block,
    *,
    erledigt: Set[str],
    ergebnisse: Iterable[Ergebnis],
    teilnehmer: Mapping[Hashable, str],
) -> Blockstand:
    summe = _summen(ergebnisse, set(block.fragen), teilnehmer)
    gespielt = sum(1 for f in block.fragen if f in erledigt)
    return Blockstand(
        titel=block.titel,
        anzahl=len(block.fragen),
        gespielt=gespielt,
        fertig=gespielt == len(block.fragen),
        rangliste=dienst.rangliste((k, teilnehmer[k], p) for k, p in summe.items()),
    )


def block_ende(teile: Sequence[Block], frage_id: str | None, *, erledigt: Set[str]) -> Block | None:
    """Der Block, den diese Frage abschliesst - sonst None."""
    if frage_id is None:
        return None
    block = next((b for b in teile if frage_id in b.fragen), None)
    if block is None or not all(f in erledigt for f in block.fragen):
        return None
    return block


def statistik(
    reihe: Sequence[Fragebild],
    *,
    ergebnisse: Sequence[Ergebnis],
    teilnehmer: Mapping[Hashable, str],
) -> Statistik:
    """``reihe``: die gespielten Fragen in der Reihenfolge, in der sie dran waren."""
    je_frage: list[FrageQuote] = []
    for frage in reihe:
        bewertet = [e for e in ergebnisse if e.frage_id == frage.id and e.richtig is not None]
        richtig = sum(1 for e in bewertet if e.richtig)
        je_frage.append(
            FrageQuote(
                nummer=frage.nummer,
                text=frage.text,
                kategorie=frage.kategorie,
                richtig=richtig,
                antworten=len(bewertet),
                quote=richtig / len(bewertet) if bewertet else None,
            )
        )
    gewertet = [q for q in je_frage if q.quote is not None]
    alle = sum(q.antworten for q in gewertet)
    schwerste = min(gewertet, key=lambda q: q.quote or 0.0, default=None)
    leichteste = max(reversed(gewertet), key=lambda q: q.quote or 0.0, default=None)
    if len(gewertet) < 2:
        leichteste = None

    verlauf: dict[str, list[int]] = {name: [] for name in teilnehmer.values()}
    stand = dict.fromkeys(teilnehmer, 0)
    for frage in reihe:
        for e in ergebnisse:
            if e.frage_id == frage.id and e.wer in stand:
                stand[e.wer] += e.punkte
        for wer, name in teilnehmer.items():
            verlauf[name].append(stand[wer])

    return Statistik(
        je_frage=je_frage,
        quote=sum(q.richtig for q in gewertet) / alle if alle else None,
        schwerste=schwerste,
        leichteste=leichteste,
        verlauf=verlauf,
    )
