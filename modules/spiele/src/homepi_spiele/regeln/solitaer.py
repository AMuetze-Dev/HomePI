"""Zwei Patiencen für einen: Pyramide und Freie Zellen.

- **Pyramide:** 28 Karten liegen als Pyramide. Weg gehen Paare, die
  zusammen 13 ergeben (Bube 11, Dame 12), ein König allein. Frei ist eine
  Karte, wenn keine mehr auf ihr liegt. Der Stapel läuft zweimal durch.
  Ausgeteilt wird nur, was aufgeht (``machbar.py``).
- **Freie Zellen:** alle Karten offen in acht Spalten, dazu vier Zellen
  für je eine Karte. Angelegt wird absteigend und rot-schwarz im Wechsel.
  Eine Folge wandert nur so weit, wie freie Zellen und leere Spalten
  Platz zum Umschichten lassen.
"""

from __future__ import annotations

import random
from collections.abc import Mapping
from itertools import pairwise
from typing import Any, ClassVar, Literal

from pydantic import BaseModel, Field, TypeAdapter

from . import Ergebnis, Regelverstoss, lies_zug
from . import Spiel as _Spiel
from .karten import FARBEN, farbe, rang
from .machbar import pyramiden_weg

_RANG = ("A", "2", "3", "4", "5", "6", "7", "8", "9", "10", "B", "D", "K")
ZIELFARBEN = ("herz", "karo", "pik", "kreuz")


def _wert(karte: str) -> int:
    return _RANG.index(rang(karte)) + 1


def _rot(karte: str) -> bool:
    return farbe(karte) in ("herz", "karo")


def _blatt(zufall: random.Random) -> list[str]:
    karten = [f"{f}-{r}" for f in FARBEN for r in _RANG]
    zufall.shuffle(karten)
    return karten


def _pruefe_spieler(spieler: int, sitz: int) -> None:
    if sitz != spieler:
        raise Regelverstoss("Das ist nicht dein Spiel - du schaust zu.")


def _karten(n: int) -> str:
    return "eine Karte" if n == 1 else f"{n} Karten"


# ---------------------------------------------------------------- Pyramide

REIHEN = 7
DURCHGAENGE = 2


def _lage(i: int) -> tuple[int, int]:
    reihe = 0
    while (reihe + 1) * (reihe + 2) // 2 <= i:
        reihe += 1
    return reihe, i - reihe * (reihe + 1) // 2


def frei(pyramide: list[str | None], i: int) -> bool:
    """Liegt die Karte da und keine mehr auf ihr?"""
    if pyramide[i] is None:
        return False
    reihe, spalte = _lage(i)
    if reihe == REIHEN - 1:
        return True
    unten = (reihe + 1) * (reihe + 2) // 2 + spalte
    return pyramide[unten] is None and pyramide[unten + 1] is None


class PyramidenZustand(BaseModel):
    spieler: int
    #: 28 Plätze, Spitze zuerst, Reihe für Reihe. ``None``: schon weg.
    pyramide: list[str | None]
    stapel: list[str]
    abfall: list[str] = []
    durchgang: int = 1
    zuege: int = 0
    aufgegeben: bool = False


class PaarZug(BaseModel):
    art: Literal["paar"]
    karten: list[str] = Field(min_length=1, max_length=2)


class ZiehenZug(BaseModel):
    art: Literal["ziehen"]


_PYRAMIDEN_ZUG: TypeAdapter[PaarZug | ZiehenZug] = TypeAdapter(PaarZug | ZiehenZug)


class PyramidenSicht(BaseModel):
    spiel: Literal["pyramide"] = "pyramide"
    spieler: int
    pyramide: list[str | None]
    #: Welche Plätze frei liegen.
    frei: list[int]
    stapel: int
    abfall: str | None
    durchgang: int
    durchgaenge: int = DURCHGAENGE
    zuege: int
    uebrig: int


def _verfuegbar(z: PyramidenZustand) -> list[str]:
    karten = [k for i, k in enumerate(z.pyramide) if k and frei(z.pyramide, i)]
    if z.abfall:
        karten.append(z.abfall[-1])
    return karten


def _paar_moeglich(z: PyramidenZustand) -> bool:
    karten = _verfuegbar(z)
    werte = [_wert(k) for k in karten]
    if 13 in werte:
        return True
    return any(werte[i] + werte[j] == 13 for i in range(len(werte)) for j in range(i))


class Pyramide(_Spiel[PyramidenZustand]):
    kennung: ClassVar[str] = "pyramide"
    titel: ClassVar[str] = "Pyramide"
    familie = "karten"
    modus = "einzel"
    beschreibung: ClassVar[str] = "Paare zu 13 abräumen, bis die Pyramide weg ist."
    ziel: ClassVar[str] = "Alle 28 Karten der Pyramide abräumen."
    ablauf: ClassVar[tuple[str, ...]] = (
        "Tipp zwei freie Karten an, die zusammen 13 ergeben - sie gehen weg.",
        "Bube zählt 11, Dame 12. Ein König geht allein.",
        "Frei ist eine Karte, auf der keine mehr liegt.",
        "Die oberste Karte neben dem Stapel spielt mit. Der Stapel läuft zweimal durch.",
    )
    zustand_typ: ClassVar[type[BaseModel]] = PyramidenZustand

    def neu(self, beginner: int, zufall: random.Random) -> PyramidenZustand:
        # Die meisten Blätter gehen nicht auf - gemischt wird, bis eines geht.
        while True:
            karten = _blatt(zufall)
            pyramide: list[str | None] = list(karten[:28])
            if pyramiden_weg(pyramide, karten[28:], durchgaenge=DURCHGAENGE) is not None:
                return PyramidenZustand(spieler=beginner, pyramide=pyramide, stapel=karten[28:])

    def ergebnis(self, zustand: PyramidenZustand) -> Ergebnis | None:
        uebrig = sum(k is not None for k in zustand.pyramide)
        if uebrig == 0:
            return Ergebnis(
                gewinner=None,
                grund=f"Abgeräumt in {zustand.zuege} Zügen",
                gemeinsam=True,
                geschafft=True,
            )
        if zustand.aufgegeben:
            return Ergebnis(
                gewinner=None, grund=f"Aufgegeben - {_karten(uebrig)} übrig", gemeinsam=True
            )
        stapel_leer = not zustand.stapel and zustand.durchgang >= DURCHGAENGE
        if stapel_leer and not _paar_moeglich(zustand):
            return Ergebnis(
                gewinner=None,
                grund=f"Kein Paar mehr - {_karten(uebrig)} in der Pyramide",
                gemeinsam=True,
            )
        return None

    def am_zug(self, zustand: PyramidenZustand) -> frozenset[int]:
        return frozenset() if self.ergebnis(zustand) else frozenset({zustand.spieler})

    def aufloesen(self, zustand: PyramidenZustand) -> PyramidenZustand:
        return zustand.model_copy(update={"aufgegeben": True})

    def ziehen(
        self, zustand: PyramidenZustand, sitz: int, zug: Mapping[str, Any], zufall: random.Random
    ) -> PyramidenZustand:
        gelesen = lies_zug(_PYRAMIDEN_ZUG, zug)
        if self.ergebnis(zustand) is not None:
            raise Regelverstoss("Die Partie ist vorbei.")
        _pruefe_spieler(zustand.spieler, sitz)
        z = zustand.model_copy(deep=True)
        if isinstance(gelesen, ZiehenZug):
            if z.stapel:
                z.abfall.append(z.stapel.pop())
            elif z.durchgang < DURCHGAENGE and z.abfall:
                z.stapel = list(reversed(z.abfall))
                z.abfall = []
                z.durchgang += 1
            else:
                raise Regelverstoss("Der Stapel ist durch.")
            z.zuege += 1
            return z
        karten = gelesen.karten
        if len(set(karten)) != len(karten):
            raise Regelverstoss("Zweimal dieselbe Karte geht nicht.")
        for karte in karten:
            if karte in z.pyramide and not frei(z.pyramide, z.pyramide.index(karte)):
                raise Regelverstoss("Diese Karte ist noch verdeckt.")
            if karte not in _verfuegbar(z):
                raise Regelverstoss("Diese Karte liegt nicht frei.")
        if sum(_wert(k) for k in karten) != 13:
            raise Regelverstoss("Nur Paare, die zusammen 13 ergeben - oder ein König allein.")
        for karte in karten:
            if karte in z.pyramide:
                z.pyramide[z.pyramide.index(karte)] = None
            else:
                z.abfall.pop()
        z.zuege += 1
        return z

    def sicht(self, zustand: PyramidenZustand, sitz: int | None) -> PyramidenSicht:
        return PyramidenSicht(
            spieler=zustand.spieler,
            pyramide=zustand.pyramide,
            frei=[i for i in range(len(zustand.pyramide)) if frei(zustand.pyramide, i)],
            stapel=len(zustand.stapel),
            abfall=zustand.abfall[-1] if zustand.abfall else None,
            durchgang=zustand.durchgang,
            zuege=zustand.zuege,
            uebrig=sum(k is not None for k in zustand.pyramide),
        )


# ------------------------------------------------------------ Freie Zellen

SPALTEN = 8
ZELLEN = 4


class ZellenZustand(BaseModel):
    spieler: int
    spalten: list[list[str]]
    zellen: list[str | None] = [None] * ZELLEN
    ziele: dict[str, list[str]] = {f: [] for f in ZIELFARBEN}
    zuege: int = 0
    aufgegeben: bool = False


class ZellenZug(BaseModel):
    art: Literal["bewegen"]
    von: str = Field(pattern=r"^(spalte-[0-7]|zelle-[0-3]|ziel-(herz|karo|pik|kreuz))$")
    karte: str
    nach: str = Field(pattern=r"^(zelle|ziel|spalte-[0-7])$")


_ZELLEN_ZUG: TypeAdapter[ZellenZug] = TypeAdapter(ZellenZug)


class ZellenSicht(BaseModel):
    spiel: Literal["freiezellen"] = "freiezellen"
    spieler: int
    spalten: list[list[str]]
    zellen: list[str | None]
    ziele: dict[str, list[str]]
    zuege: int
    abgelegt: int


def _folge(karten: list[str]) -> bool:
    return all(_rot(a) != _rot(b) and _wert(a) == _wert(b) + 1 for a, b in pairwise(karten))


def _hoechstens(z: ZellenZustand, ziel_leer: bool) -> int:
    """So viele Karten lassen sich am Stück umschichten."""
    zellen = sum(k is None for k in z.zellen)
    leere = sum(not s for s in z.spalten) - (1 if ziel_leer else 0)
    return int((zellen + 1) * 2**leere)


class FreieZellen(_Spiel[ZellenZustand]):
    kennung: ClassVar[str] = "freiezellen"
    titel: ClassVar[str] = "Freie Zellen"
    familie = "karten"
    modus = "einzel"
    beschreibung: ClassVar[str] = "Alle Karten offen, vier Zellen zum Parken."
    ziel: ClassVar[str] = "Alle Karten nach Farbe von Ass bis König auf die Ziele legen."
    ablauf: ClassVar[tuple[str, ...]] = (
        "Alle Karten liegen offen. Angelegt wird absteigend, rot und schwarz im Wechsel.",
        "In jede der vier Zellen passt eine Karte zum Parken.",
        "In eine leere Spalte darf jede Karte.",
        "Eine Folge wandert nur so weit, wie freie Zellen und leere Spalten Platz lassen.",
        "Asse gehen auf die Ziele, darauf dieselbe Farbe aufsteigend bis zum König.",
    )
    zustand_typ: ClassVar[type[BaseModel]] = ZellenZustand

    def neu(self, beginner: int, zufall: random.Random) -> ZellenZustand:
        karten = _blatt(zufall)
        spalten: list[list[str]] = [[] for _ in range(SPALTEN)]
        for i, karte in enumerate(karten):
            spalten[i % SPALTEN].append(karte)
        return ZellenZustand(spieler=beginner, spalten=spalten)

    def ergebnis(self, zustand: ZellenZustand) -> Ergebnis | None:
        abgelegt = sum(len(v) for v in zustand.ziele.values())
        if abgelegt == 52:
            return Ergebnis(
                gewinner=None,
                grund=f"Aufgegangen in {zustand.zuege} Zügen",
                gemeinsam=True,
                geschafft=True,
            )
        if zustand.aufgegeben:
            return Ergebnis(
                gewinner=None, grund=f"Aufgegeben bei {abgelegt} von 52", gemeinsam=True
            )
        return None

    def am_zug(self, zustand: ZellenZustand) -> frozenset[int]:
        return frozenset() if self.ergebnis(zustand) else frozenset({zustand.spieler})

    def aufloesen(self, zustand: ZellenZustand) -> ZellenZustand:
        return zustand.model_copy(update={"aufgegeben": True})

    def ziehen(
        self, zustand: ZellenZustand, sitz: int, zug: Mapping[str, Any], zufall: random.Random
    ) -> ZellenZustand:
        gelesen = lies_zug(_ZELLEN_ZUG, zug)
        if self.ergebnis(zustand) is not None:
            raise Regelverstoss("Die Partie ist vorbei.")
        _pruefe_spieler(zustand.spieler, sitz)
        z = zustand.model_copy(deep=True)
        bewegt = self._nimm(z, gelesen.von, gelesen.karte)
        if len(bewegt) > 1 and not _folge(bewegt):
            raise Regelverstoss("Wandern darf nur eine Folge - absteigend, Farbe im Wechsel.")
        if gelesen.nach == "zelle":
            if len(bewegt) != 1:
                raise Regelverstoss("In eine Zelle passt nur eine Karte.")
            if None not in z.zellen:
                raise Regelverstoss("Alle Zellen sind belegt.")
            z.zellen[z.zellen.index(None)] = bewegt[0]
        elif gelesen.nach == "ziel":
            if len(bewegt) != 1:
                raise Regelverstoss("Aufs Ziel geht nur eine Karte auf einmal.")
            karte = bewegt[0]
            ziel = z.ziele[farbe(karte)]
            if _wert(karte) != len(ziel) + 1:
                raise Regelverstoss("Die Karte passt dort nicht - erst die kleinere.")
            ziel.append(karte)
        else:
            if gelesen.von == gelesen.nach:
                raise Regelverstoss("Die Karte liegt schon in dieser Spalte.")
            spalte = z.spalten[int(gelesen.nach.split("-")[1])]
            # Gezählt wird vor dem Wegnehmen: Die Quelle zählt nicht als leer.
            grenze = _hoechstens(zustand, ziel_leer=not spalte)
            if len(bewegt) > grenze:
                raise Regelverstoss(
                    f"Gerade wandern höchstens {grenze} Karten am Stück - "
                    "mach Zellen oder Spalten frei."
                )
            if spalte:
                oben, unten = spalte[-1], bewegt[0]
                if _rot(oben) == _rot(unten) or _wert(oben) != _wert(unten) + 1:
                    raise Regelverstoss(
                        "Die Karte passt dort nicht - eins kleiner und in der anderen Farbe."
                    )
            spalte.extend(bewegt)
        z.zuege += 1
        return z

    @staticmethod
    def _nimm(z: ZellenZustand, von: str, karte: str) -> list[str]:
        art, stelle = von.split("-")
        if art == "zelle":
            i = int(stelle)
            if z.zellen[i] != karte:
                raise Regelverstoss("Diese Karte liegt dort nicht.")
            z.zellen[i] = None
            return [karte]
        if art == "ziel":
            ziel = z.ziele[stelle]
            if not ziel or ziel[-1] != karte:
                raise Regelverstoss("Diese Karte liegt dort nicht oben.")
            return [ziel.pop()]
        spalte = z.spalten[int(stelle)]
        if karte not in spalte:
            raise Regelverstoss("Diese Karte liegt dort nicht.")
        i = spalte.index(karte)
        bewegt = spalte[i:]
        del spalte[i:]
        return bewegt

    def sicht(self, zustand: ZellenZustand, sitz: int | None) -> ZellenSicht:
        return ZellenSicht(
            spieler=zustand.spieler,
            spalten=zustand.spalten,
            zellen=zustand.zellen,
            ziele=zustand.ziele,
            zuege=zustand.zuege,
            abgelegt=sum(len(v) for v in zustand.ziele.values()),
        )


PYRAMIDE = Pyramide()
FREIE_ZELLEN = FreieZellen()
