"""Poker zu zweit - Texas Hold'em ohne Limit, mit Chips statt Geld.

Jeder hat zwei eigene Karten, in die Mitte kommen nach und nach fünf, die
beiden gehören. Die beste Hand aus fünf der sieben Karten gewinnt den
Pott - oder wer allein übrig bleibt, weil der andere ausgestiegen ist.

Zu zweit hat der Knopf den kleinen Blind und spricht vor dem Flop zuerst,
danach zuletzt. Die Blinds steigen alle vier Hände; nach sechzehn Händen
gewinnt, wer mehr Chips hat, vorher schon, wenn einer keine mehr hat.
"""

from __future__ import annotations

import random
from collections import Counter
from collections.abc import Mapping, Sequence
from itertools import combinations
from typing import Any, ClassVar, Literal

from pydantic import BaseModel, TypeAdapter

from . import Ergebnis, Regelverstoss, Spiel, lies_zug
from .karten import ALLE_RAENGE, FARBEN, farbe, rang

START = 200
HAENDE = 16
#: Kleiner Blind je vier Hände; der große ist doppelt so hoch.
BLINDS = (5, 10, 20, 40)
JE_STUFE = 4

Strasse = Literal["preflop", "flop", "turn", "river", "aus"]
_NAECHSTE: dict[str, Strasse] = {"preflop": "flop", "flop": "turn", "turn": "river"}
_KARTEN_AUF: dict[str, int] = {"flop": 3, "turn": 1, "river": 1}

_WERT = {r: i for i, r in enumerate(ALLE_RAENGE, start=2)}
NAMEN = (
    "Höchste Karte",
    "Ein Paar",
    "Zwei Paare",
    "Drilling",
    "Straße",
    "Flush",
    "Full House",
    "Vierling",
    "Straight Flush",
    "Royal Flush",
)


def _fuenf(karten: Sequence[str]) -> tuple[int, ...]:
    werte = sorted((_WERT[rang(k)] for k in karten), reverse=True)
    flush = len({farbe(k) for k in karten}) == 1
    reihe = sorted(set(werte), reverse=True)
    strasse = None
    if len(reihe) == 5 and reihe[0] - reihe[4] == 4:
        strasse = reihe[0]
    elif reihe == [14, 5, 4, 3, 2]:
        strasse = 5
    if strasse and flush:
        return (9 if strasse == 14 else 8, strasse)
    zaehlung = Counter(werte)
    gruppen = sorted(zaehlung.items(), key=lambda p: (p[1], p[0]), reverse=True)
    form = [anzahl for _, anzahl in gruppen]
    nach = [wert for wert, _ in gruppen]
    if form == [4, 1]:
        return (7, *nach)
    if form == [3, 2]:
        return (6, *nach)
    if flush:
        return (5, *werte)
    if strasse:
        return (4, strasse)
    if form == [3, 1, 1]:
        return (3, *nach)
    if form == [2, 2, 1]:
        return (2, *nach)
    if form == [2, 1, 1, 1]:
        return (1, *nach)
    return (0, *werte)


def beste_hand(karten: Sequence[str]) -> tuple[tuple[int, ...], str]:
    """Die stärkste Hand aus fünf der Karten - Wertung und Name."""
    beste = max(_fuenf(f) for f in combinations(karten, 5))
    return beste, NAMEN[beste[0]]


class Ausgang(BaseModel):
    gewinner: int | None
    pott: int
    gezeigt: bool
    #: Name der besten Hand je Platz, nur beim Showdown.
    haende: list[str] = []
    grund: str


class PokerZustand(BaseModel):
    stapel: list[str]
    haende: list[list[str]] = [[], []]
    board: list[str] = []
    stapel_chips: list[int] = [START, START]
    #: Was jeder in dieser Setzrunde gesetzt hat ...
    setzt: list[int] = [0, 0]
    #: ... und in der ganzen Hand.
    beitrag: list[int] = [0, 0]
    gehandelt: list[bool] = [False, False]
    raus: list[bool] = [False, False]
    dran: int = 1
    knopf: int
    letzte_erhoehung: int = 0
    strasse: Strasse = "preflop"
    hand: int = 1
    haende_max: int = HAENDE
    aktion: list[str] = ["", ""]
    ausgang: Ausgang | None = None


class EinfachZug(BaseModel):
    art: Literal["mitgehen", "aussteigen", "weiter"]


class ErhoehZug(BaseModel):
    art: Literal["erhoehen"]
    #: Der neue Gesamteinsatz dieser Setzrunde.
    auf: int


_ZUG: TypeAdapter[EinfachZug | ErhoehZug] = TypeAdapter(EinfachZug | ErhoehZug)


class HoldemSicht(BaseModel):
    spiel: Literal["poker"] = "poker"
    haende: list[list[str | None]]
    board: list[str]
    stapel_chips: list[int]
    setzt: list[int]
    pott: int
    strasse: Strasse
    knopf: int
    blinds: list[int]
    hand: int
    haende_max: int
    aktion: list[str]
    am_zug: list[int]
    #: Name der eigenen besten Hand, sobald Karten in der Mitte liegen.
    meine_hand: str | None
    zu_zahlen: int
    min_auf: int
    max_auf: int
    ausgang: Ausgang | None


def blinds(hand: int) -> tuple[int, int]:
    klein = BLINDS[min((hand - 1) // JE_STUFE, len(BLINDS) - 1)]
    return klein, 2 * klein


def _neuer_stapel(zufall: random.Random) -> list[str]:
    karten = [f"{f}-{r}" for f in FARBEN for r in ALLE_RAENGE]
    zufall.shuffle(karten)
    return karten


class Poker(Spiel[PokerZustand]):
    kennung: ClassVar[str] = "poker"
    titel: ClassVar[str] = "Poker"
    familie = "karten"
    beschreibung: ClassVar[str] = "Texas Hold'em zu zweit - bluffen, mitgehen, alles rein."
    ziel: ClassVar[str] = "Dem anderen alle Chips abnehmen - oder nach 16 Händen mehr haben."
    ablauf: ClassVar[tuple[str, ...]] = (
        "Jeder hat 200 Chips und zwei verdeckte Karten. In die Mitte kommen fünf für beide.",
        "Vor jeder Karte wird gesetzt: Checken (nichts), Mitgehen, Erhöhen oder Aussteigen.",
        "Erst drei Karten (Flop), dann eine (Turn), dann die letzte (River).",
        "Wer aussteigt, verliert, was er gesetzt hat - der andere zeigt seine Karten nicht.",
        "Am Ende gewinnt die beste Hand aus fünf der sieben Karten den Pott.",
        "Die Pflichteinsätze (Blinds) steigen alle vier Hände. Nach 16 Händen zählen die Chips.",
    )
    zustand_typ: ClassVar[type[BaseModel]] = PokerZustand

    def neu(self, beginner: int, zufall: random.Random) -> PokerZustand:
        z = PokerZustand(stapel=[], knopf=beginner)
        self._teile_aus(z, zufall)
        return z

    def _teile_aus(self, z: PokerZustand, zufall: random.Random) -> None:
        z.stapel = _neuer_stapel(zufall)
        z.haende = [[z.stapel.pop(), z.stapel.pop()] for _ in range(2)]
        z.board, z.setzt, z.beitrag = [], [0, 0], [0, 0]
        z.gehandelt, z.raus, z.aktion = [False, False], [False, False], ["", ""]
        z.strasse, z.ausgang = "preflop", None
        klein, gross = blinds(z.hand)
        k, g = z.knopf - 1, 2 - z.knopf
        self._setze(z, k, klein)
        self._setze(z, g, gross)
        z.aktion[k], z.aktion[g] = f"kleiner Blind {klein}", f"großer Blind {gross}"
        z.letzte_erhoehung = gross
        # Vor dem Flop spricht der Knopf zuerst - es sei denn, ein Blind war schon alles.
        if self._muss(z, k):
            z.dran = z.knopf
        elif self._muss(z, g):
            z.dran = g + 1
        else:
            self._weiter_oder_ende(z)

    def _setze(self, z: PokerZustand, i: int, betrag: int) -> None:
        betrag = min(betrag, z.stapel_chips[i])
        z.stapel_chips[i] -= betrag
        z.setzt[i] += betrag
        z.beitrag[i] += betrag

    def _muss(self, z: PokerZustand, i: int) -> bool:
        if z.raus[i] or z.stapel_chips[i] == 0:
            return False
        return not z.gehandelt[i] or z.setzt[i] < max(z.setzt)

    def _weiter_oder_ende(self, z: PokerZustand) -> None:
        """Nach jeder Handlung: wer ist dran, ist die Setzrunde um, die Hand?"""
        if any(z.raus):
            self._abrechnen(z, gewinner=1 if z.raus[1] else 2)
            return
        andere = 2 - (z.dran - 1)
        if self._muss(z, andere - 1):
            z.dran = andere
            return
        if self._muss(z, z.dran - 1):
            return
        # Setzrunde vorbei. Ist einer alles drin, laufen die Karten durch.
        alles_drin = 0 in z.stapel_chips
        while z.strasse != "river":
            z.strasse = _NAECHSTE[z.strasse]
            z.board += [z.stapel.pop() for _ in range(_KARTEN_AUF[z.strasse])]
            z.setzt, z.gehandelt = [0, 0], [False, False]
            z.letzte_erhoehung = blinds(z.hand)[1]
            if not alles_drin:
                z.aktion = ["", ""]
                z.dran = 2 - (z.knopf - 1)
                if not self._muss(z, z.dran - 1):
                    z.dran = 2 - (z.dran - 1)
                return
        self._abrechnen(z, gewinner=None)

    def _abrechnen(self, z: PokerZustand, gewinner: int | None) -> None:
        # Was der andere nicht mitgehen konnte, geht zurück.
        gedeckt = min(z.beitrag)
        for i in (0, 1):
            z.stapel_chips[i] += z.beitrag[i] - gedeckt
        pott = 2 * gedeckt
        if gewinner is not None:
            z.stapel_chips[gewinner - 1] += pott
            z.ausgang = Ausgang(
                gewinner=gewinner, pott=pott, gezeigt=False, grund="Der andere ist ausgestiegen."
            )
        else:
            wertung = [beste_hand(h + z.board) for h in z.haende]
            namen = [w[1] for w in wertung]
            if wertung[0][0] == wertung[1][0]:
                z.stapel_chips[0] += pott // 2
                z.stapel_chips[1] += pott - pott // 2
                z.ausgang = Ausgang(
                    gewinner=None,
                    pott=pott,
                    gezeigt=True,
                    haende=namen,
                    grund=f"Gleich stark: {namen[0]} - der Pott wird geteilt.",
                )
            else:
                sieger = 1 if wertung[0][0] > wertung[1][0] else 2
                z.stapel_chips[sieger - 1] += pott
                z.ausgang = Ausgang(
                    gewinner=sieger,
                    pott=pott,
                    gezeigt=True,
                    haende=namen,
                    grund=f"{namen[sieger - 1]} schlägt {namen[2 - sieger]}.",
                )
        z.setzt = [0, 0]
        z.strasse = "aus"

    def ergebnis(self, zustand: PokerZustand) -> Ergebnis | None:
        if zustand.strasse != "aus":
            return None
        a, b = zustand.stapel_chips
        pleite = 0 in zustand.stapel_chips
        if not pleite and zustand.hand < zustand.haende_max:
            return None
        if a == b:
            return Ergebnis(gewinner=None, grund=f"Beide {a} Chips")
        sieger = 1 if a > b else 2
        if pleite:
            return Ergebnis(gewinner=sieger, grund="Alle Chips gewonnen")
        return Ergebnis(gewinner=sieger, grund=f"{max(a, b)} zu {min(a, b)} Chips")

    def _am_zug(self, z: PokerZustand) -> list[int]:
        if z.strasse == "aus":
            return [1, 2]
        return [z.dran]

    def am_zug(self, zustand: PokerZustand) -> frozenset[int]:
        if self.ergebnis(zustand) is not None:
            return frozenset()
        return frozenset(self._am_zug(zustand))

    def _grenzen(self, z: PokerZustand, i: int) -> tuple[int, int, int]:
        """Zu zahlen, kleinste und größte Erhöhung (als neuer Gesamteinsatz)."""
        hoch = max(z.setzt)
        zu_zahlen = min(hoch - z.setzt[i], z.stapel_chips[i])
        eigen = z.setzt[i] + z.stapel_chips[i]
        gegner = z.setzt[1 - i] + z.stapel_chips[1 - i]
        max_auf = min(eigen, gegner)
        min_auf = min(hoch + z.letzte_erhoehung, max_auf)
        return zu_zahlen, min_auf, max_auf

    def ziehen(
        self, zustand: PokerZustand, sitz: int, zug: Mapping[str, Any], zufall: random.Random
    ) -> PokerZustand:
        gelesen = lies_zug(_ZUG, zug)
        if self.ergebnis(zustand) is not None:
            raise Regelverstoss("Die Partie ist vorbei.")
        if sitz not in (1, 2):
            raise Regelverstoss("Du spielst bei dieser Partie nicht mit.")
        z = zustand.model_copy(deep=True)
        i = sitz - 1
        if gelesen.art == "weiter":
            if z.strasse != "aus":
                raise Regelverstoss("Die Hand läuft noch.")
            z.hand += 1
            z.knopf = 2 - (z.knopf - 1)
            self._teile_aus(z, zufall)
            return z
        if z.strasse == "aus":
            raise Regelverstoss("Die Hand ist vorbei - weiter geht es mit der nächsten.")
        if z.dran != sitz:
            raise Regelverstoss("Du bist nicht dran.")
        zu_zahlen, min_auf, max_auf = self._grenzen(z, i)
        if gelesen.art == "aussteigen":
            z.raus[i] = True
            z.aktion[i] = "steigt aus"
        elif gelesen.art == "mitgehen":
            self._setze(z, i, zu_zahlen)
            z.aktion[i] = f"geht mit ({zu_zahlen})" if zu_zahlen else "checkt"
            if zu_zahlen and z.stapel_chips[i] == 0:
                z.aktion[i] = f"alles drin ({z.setzt[i]})"
        else:
            auf = gelesen.auf
            if max_auf <= max(z.setzt):
                raise Regelverstoss("Erhöhen geht nicht mehr - nur mitgehen oder aussteigen.")
            if auf > max_auf:
                raise Regelverstoss(f"Höchstens {max_auf} - mehr kann keiner von euch setzen.")
            if auf < min_auf:
                raise Regelverstoss(f"Erhöhen auf mindestens {min_auf}.")
            z.letzte_erhoehung = max(z.letzte_erhoehung, auf - max(z.setzt))
            self._setze(z, i, auf - z.setzt[i])
            z.aktion[i] = f"alles drin ({auf})" if z.stapel_chips[i] == 0 else f"erhöht auf {auf}"
            z.gehandelt[1 - i] = False
        z.gehandelt[i] = True
        self._weiter_oder_ende(z)
        return z

    def sicht(self, zustand: PokerZustand, sitz: int | None) -> HoldemSicht:
        z = zustand
        gezeigt = z.ausgang is not None and z.ausgang.gezeigt
        haende: list[list[str | None]] = []
        for platz, hand in enumerate(z.haende, start=1):
            haende.append(list(hand) if gezeigt or platz == sitz else [None] * len(hand))
        mein = sitz in (1, 2)
        i = (sitz or 1) - 1
        zu_zahlen, min_auf, max_auf = self._grenzen(z, i) if mein else (0, 0, 0)
        laeuft = self.ergebnis(z) is None
        return HoldemSicht(
            haende=haende,
            board=z.board,
            stapel_chips=z.stapel_chips,
            setzt=z.setzt,
            pott=sum(z.beitrag) if z.ausgang is None else z.ausgang.pott,
            strasse=z.strasse,
            knopf=z.knopf,
            blinds=list(blinds(z.hand)),
            hand=z.hand,
            haende_max=z.haende_max,
            aktion=z.aktion,
            am_zug=self._am_zug(z) if laeuft else [],
            meine_hand=beste_hand(z.haende[i] + z.board)[1] if mein and z.board else None,
            zu_zahlen=zu_zahlen,
            min_auf=min_auf,
            max_auf=max_auf,
            ausgang=z.ausgang,
        )


POKER = Poker()
