"""Expedition - fünf Wege, jeder geht sie für sich, aufsteigend.

60 Karten: fünf Farben, je die Zahlen 2 bis 10 und drei **Wetten**. Jeder
hält acht. Ein Zug hat zwei Teile:

1. **Legen:** eine Karte an die eigene Expedition ihrer Farbe - höher als
   die letzte dort. Wetten nur, solange dort noch keine Zahl liegt. Oder
   **ablegen** auf den offenen Stapel ihrer Farbe.
2. **Ziehen:** vom verdeckten Stapel oder die oberste eines offenen - aber
   nicht die eben abgelegte.

Ist der verdeckte Stapel leer, wird gewertet. Jede begonnene Expedition:
(Summe - 20) mal (1 + Wetten), ab acht Karten 20 dazu. Wer nichts beginnt,
verliert nichts.
"""

from __future__ import annotations

import random
from collections.abc import Mapping
from typing import Any, ClassVar, Literal

from pydantic import BaseModel, TypeAdapter

from . import Ergebnis, Regelverstoss, Spiel, gegner, lies_zug, pruefe_dran

FARBEN = ("gelb", "blau", "weiss", "gruen", "rot")
FARBNAME = {"gelb": "Gelb", "blau": "Blau", "weiss": "Weiß", "gruen": "Grün", "rot": "Rot"}
HAND = 8
KOSTEN = 20
BONUS_AB = 8
BONUS = 20

Quelle = Literal["stapel", "gelb", "blau", "weiss", "gruen", "rot"]


def farbe(karte: str) -> str:
    return karte.split("-")[0]


def ist_wette(karte: str) -> bool:
    return karte.split("-")[1].startswith("w")


def zahl(karte: str) -> int:
    return 0 if ist_wette(karte) else int(karte.split("-")[1])


def name(karte: str) -> str:
    f = FARBNAME.get(farbe(karte), farbe(karte))
    return f"{f} Wette" if ist_wette(karte) else f"{f} {zahl(karte)}"


def wertung(reihe: list[str]) -> int:
    if not reihe:
        return 0
    wetten = sum(1 for k in reihe if ist_wette(k))
    punkte = (sum(zahl(k) for k in reihe) - KOSTEN) * (1 + wetten)
    return punkte + (BONUS if len(reihe) >= BONUS_AB else 0)


def sortiert(hand: list[str]) -> list[str]:
    return sorted(hand, key=lambda k: (FARBEN.index(farbe(k)), zahl(k), k))


class ExpZustand(BaseModel):
    stapel: list[str]
    haende: list[list[str]]
    #: Je Platz: Farbe -> ausgelegte Karten, in Reihenfolge.
    expeditionen: list[dict[str, list[str]]]
    ablagen: dict[str, list[str]]
    dran: int
    beginner: int
    phase: Literal["legen", "ziehen"] = "legen"
    #: Diese Farbe wurde eben abgelegt - sie darf nicht gleich zurück.
    abgelegt: str | None = None
    letztes: tuple[int, str] | None = None


class LegenZug(BaseModel):
    art: Literal["legen"]
    karte: str


class AblegenZug(BaseModel):
    art: Literal["ablegen"]
    karte: str


class ZiehenZug(BaseModel):
    art: Literal["ziehen"]
    quelle: Quelle


_ZUG: TypeAdapter[LegenZug | AblegenZug | ZiehenZug] = TypeAdapter(
    LegenZug | AblegenZug | ZiehenZug
)


class ExpSicht(BaseModel):
    spiel: Literal["expedition"] = "expedition"
    hand: list[str] | None
    #: Was davon an die eigene Expedition darf.
    legbar: list[str]
    karten: list[int]
    expeditionen: list[dict[str, list[str]]]
    #: Je Farbe die oberste offene Karte und wie viele dort liegen.
    ablagen: dict[str, list[str]]
    stapel: int
    punkte: list[int]
    dran: int | None
    phase: str
    abgelegt: str | None
    letztes: tuple[int, str] | None


def _warum_nicht(reihe: list[str], karte: str) -> str | None:
    if ist_wette(karte):
        if any(not ist_wette(k) for k in reihe):
            return "Eine Wette geht nur, solange dort noch keine Zahl liegt."
        return None
    hoechste = max((zahl(k) for k in reihe), default=0)
    if zahl(karte) <= hoechste:
        return f"Die Karte muss höher sein als die {hoechste}, die dort liegt."
    return None


def _punkte(z: ExpZustand) -> list[int]:
    return [sum(wertung(r) for r in e.values()) for e in z.expeditionen]


class Expedition(Spiel[ExpZustand]):
    kennung: ClassVar[str] = "expedition"
    titel: ClassVar[str] = "Expedition"
    familie = "karten"
    beschreibung: ClassVar[str] = "Fünf Wege, aufsteigend auslegen. Wetten verdoppeln."
    ziel: ClassVar[str] = "Am Ende mit den eigenen Expeditionen mehr Punkte haben als der andere."
    ablauf: ClassVar[tuple[str, ...]] = (
        "Leg eine Karte an deine Expedition ihrer Farbe - höher als die letzte dort.",
        "Oder leg sie offen auf den Stapel ihrer Farbe ab.",
        "Dann zieh: verdeckt vom Stapel oder die oberste eines offenen.",
        "Wetten kommen vor die erste Zahl und vervielfachen das Ergebnis - auch das Minus.",
        "Jede begonnene Expedition kostet 20. Ab acht Karten gibt es 20 dazu.",
        "Ist der Stapel leer, wird gewertet.",
    )
    zustand_typ: ClassVar[type[BaseModel]] = ExpZustand

    def neu(self, beginner: int, zufall: random.Random) -> ExpZustand:
        karten = [f"{f}-{n}" for f in FARBEN for n in range(2, 11)]
        karten += [f"{f}-w{n}" for f in FARBEN for n in range(1, 4)]
        zufall.shuffle(karten)
        return ExpZustand(
            stapel=karten[2 * HAND :],
            haende=[karten[:HAND], karten[HAND : 2 * HAND]],
            expeditionen=[{f: [] for f in FARBEN}, {f: [] for f in FARBEN}],
            ablagen={f: [] for f in FARBEN},
            dran=beginner,
            beginner=beginner,
        )

    def ergebnis(self, zustand: ExpZustand) -> Ergebnis | None:
        if zustand.stapel:
            return None
        a, b = _punkte(zustand)
        satz = f"{a} zu {b} Punkten"
        if a == b:
            return Ergebnis(gewinner=None, grund=satz)
        return Ergebnis(gewinner=1 if a > b else 2, grund=satz)

    def am_zug(self, zustand: ExpZustand) -> frozenset[int]:
        return frozenset() if self.ergebnis(zustand) else frozenset({zustand.dran})

    def ziehen(
        self, zustand: ExpZustand, sitz: int, zug: Mapping[str, Any], zufall: random.Random
    ) -> ExpZustand:
        gelesen = lies_zug(_ZUG, zug)
        pruefe_dran(self, zustand, sitz)
        z = zustand.model_copy(deep=True)
        hand = z.haende[sitz - 1]
        if isinstance(gelesen, ZiehenZug):
            if z.phase != "ziehen":
                raise Regelverstoss("Erst eine Karte legen oder ablegen, dann ziehen.")
            if gelesen.quelle == "stapel":
                hand.append(z.stapel.pop())
                z.letztes = (sitz, "zieht verdeckt")
            else:
                offen = z.ablagen[gelesen.quelle]
                if not offen:
                    raise Regelverstoss("Dieser Ablagestapel ist leer.")
                if gelesen.quelle == z.abgelegt:
                    raise Regelverstoss("Die gerade abgelegte Karte darf nicht gleich zurück.")
                karte = offen.pop()
                hand.append(karte)
                z.letztes = (sitz, f"nimmt {name(karte)}")
            z.phase, z.abgelegt = "legen", None
            z.dran = gegner(sitz)
            return z
        if z.phase != "legen":
            raise Regelverstoss("Du hast schon gelegt - jetzt ziehen.")
        if gelesen.karte not in hand:
            raise Regelverstoss("Diese Karte hast du nicht auf der Hand.")
        karte = gelesen.karte
        if isinstance(gelesen, LegenZug):
            reihe = z.expeditionen[sitz - 1][farbe(karte)]
            grund = _warum_nicht(reihe, karte)
            if grund:
                raise Regelverstoss(grund)
            reihe.append(karte)
            z.letztes = (sitz, f"legt {name(karte)} an")
        else:
            z.ablagen[farbe(karte)].append(karte)
            z.abgelegt = farbe(karte)
            z.letztes = (sitz, f"legt {name(karte)} ab")
        hand.remove(karte)
        z.phase = "ziehen"
        return z

    def sicht(self, zustand: ExpZustand, sitz: int | None) -> ExpSicht:
        vorbei = self.ergebnis(zustand) is not None
        hand = sortiert(zustand.haende[sitz - 1]) if sitz else None
        legbar = (
            [k for k in hand if _warum_nicht(zustand.expeditionen[sitz - 1][farbe(k)], k) is None]
            if hand and sitz and zustand.dran == sitz and zustand.phase == "legen" and not vorbei
            else []
        )
        return ExpSicht(
            hand=hand,
            legbar=legbar,
            karten=[len(h) for h in zustand.haende],
            expeditionen=zustand.expeditionen,
            ablagen={f: v[-1:] for f, v in zustand.ablagen.items()},
            stapel=len(zustand.stapel),
            punkte=_punkte(zustand),
            dran=None if vorbei else zustand.dran,
            phase=zustand.phase,
            abgelegt=zustand.abgelegt,
            letztes=zustand.letztes,
        )


EXPEDITION = Expedition()
