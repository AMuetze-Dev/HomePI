"""Würfelpoker.

Fünf Würfel, ein Block mit dreizehn Feldern je Platz. Wer dran ist, würfelt
bis zu dreimal; vor dem zweiten und dritten Wurf darf er Würfel liegen
lassen. Danach trägt er in ein freies Feld seines Blocks ein - passt der
Wurf nicht, eben eine Null.

Oben zählen die Augen einer Zahl; wer dort 63 oder mehr hat, bekommt 35
Bonus. Unten: Dreier- und Viererpasch (alle Augen), Full House 25, kleine
Straße 30, große 40, Poker (fünf gleiche) 50 und die Chance (alle Augen).

Sind beide Blöcke voll, gewinnt die höhere Summe. Gewürfelt wird vom
Server; was gerade liegt, sehen alle.
"""

from __future__ import annotations

import random
from collections import Counter
from collections.abc import Mapping
from typing import Any, ClassVar, Literal

from pydantic import BaseModel, Field, TypeAdapter

from . import Ergebnis, Regelverstoss, Spiel, gegner, lies_zug, pruefe_dran

WUERFEL = 5
WUERFE = 3
OBEN = ("einer", "zweier", "dreier", "vierer", "fuenfer", "sechser")
UNTEN = ("dreierpasch", "viererpasch", "fullhouse", "kleine", "grosse", "poker", "chance")
FELDER = OBEN + UNTEN
BONUS_AB = 63
BONUS = 35

Block = dict[str, int | None]


def punkte(wuerfel: list[int], feld: str) -> int:
    """Was dieser Wurf in diesem Feld bringt."""
    zahl = Counter(wuerfel)
    summe = sum(wuerfel)
    if feld in OBEN:
        augen = OBEN.index(feld) + 1
        return augen * zahl[augen]
    meiste = max(zahl.values())
    verschieden = set(wuerfel)
    match feld:
        case "dreierpasch":
            return summe if meiste >= 3 else 0
        case "viererpasch":
            return summe if meiste >= 4 else 0
        case "fullhouse":
            return 25 if sorted(zahl.values()) == [2, 3] else 0
        case "kleine":
            reihen = ({1, 2, 3, 4}, {2, 3, 4, 5}, {3, 4, 5, 6})
            return 30 if any(r <= verschieden for r in reihen) else 0
        case "grosse":
            return 40 if verschieden in ({1, 2, 3, 4, 5}, {2, 3, 4, 5, 6}) else 0
        case "poker":
            return 50 if meiste == WUERFEL else 0
        case _:
            return summe


class PokerZustand(BaseModel):
    wuerfel: list[int]
    gehalten: list[bool]
    #: Wie oft der, der dran ist, schon gewürfelt hat - 0 bis 3.
    wurf: int = 0
    dran: int
    beginner: int
    bloecke: list[Block]
    #: [Platz, Feld, Punkte] des letzten Eintrags - für die Tafel.
    letzter: tuple[int, str, int] | None = None


class WuerfelnZug(BaseModel):
    art: Literal["wuerfeln"]
    halten: list[bool] = Field(min_length=WUERFEL, max_length=WUERFEL)


class EintragenZug(BaseModel):
    art: Literal["eintragen"]
    feld: Literal[FELDER]  # type: ignore[valid-type]


_ZUG: TypeAdapter[WuerfelnZug | EintragenZug] = TypeAdapter(WuerfelnZug | EintragenZug)


class PokerSicht(BaseModel):
    spiel: Literal["wuerfelpoker"] = "wuerfelpoker"
    wuerfel: list[int]
    gehalten: list[bool]
    wurf: int
    wuerfe: int = WUERFE
    dran: int | None
    bloecke: list[Block]
    #: Was der aktuelle Wurf in jedem noch freien Feld brächte.
    moeglich: dict[str, int]
    oben: list[int]
    bonus: list[int]
    summen: list[int]
    letzter: tuple[int, str, int] | None


def _oben(block: Block) -> int:
    return sum(block[f] or 0 for f in OBEN)


def _bonus(block: Block) -> int:
    return BONUS if _oben(block) >= BONUS_AB else 0


def _summe(block: Block) -> int:
    return sum(v or 0 for v in block.values()) + _bonus(block)


def _voll(z: PokerZustand) -> bool:
    return all(v is not None for block in z.bloecke for v in block.values())


class Wuerfelpoker(Spiel[PokerZustand]):
    kennung: ClassVar[str] = "wuerfelpoker"
    titel: ClassVar[str] = "Würfelpoker"
    familie = "karten"
    beschreibung: ClassVar[str] = "Dreimal würfeln, klug halten, den Block füllen."
    ziel: ClassVar[str] = "Am Ende die höhere Summe im eigenen Block haben."
    ablauf: ClassVar[tuple[str, ...]] = (
        "Wer dran ist, würfelt bis zu dreimal. Tipp Würfel an, um sie liegen zu lassen.",
        (
            "Danach trägst du in ein freies Feld ein. Passt nichts, gibt es dort eine Null"
            " - jedes Feld wird genau einmal gefüllt."
        ),
        "Oben zählen die Augen einer Zahl. Ab 63 Punkten oben gibt es 35 Bonus.",
        (
            "Unten: Dreier- und Viererpasch zählen alle Augen, Full House 25, kleine"
            " Straße (vier in Folge) 30, große Straße 40, Poker (fünf gleiche) 50,"
            " Chance alle Augen."
        ),
    )
    zustand_typ: ClassVar[type[BaseModel]] = PokerZustand

    def neu(self, beginner: int, zufall: random.Random) -> PokerZustand:
        leer: Block = dict.fromkeys(FELDER)
        return PokerZustand(
            wuerfel=[1] * WUERFEL,
            gehalten=[False] * WUERFEL,
            dran=beginner,
            beginner=beginner,
            bloecke=[dict(leer), dict(leer)],
        )

    def ergebnis(self, zustand: PokerZustand) -> Ergebnis | None:
        if not _voll(zustand):
            return None
        a, b = (_summe(block) for block in zustand.bloecke)
        grund = f"{max(a, b)} zu {min(a, b)}"
        if a == b:
            return Ergebnis(gewinner=None, grund=grund)
        return Ergebnis(gewinner=1 if a > b else 2, grund=grund)

    def am_zug(self, zustand: PokerZustand) -> frozenset[int]:
        return frozenset() if _voll(zustand) else frozenset({zustand.dran})

    def ziehen(
        self, zustand: PokerZustand, sitz: int, zug: Mapping[str, Any], zufall: random.Random
    ) -> PokerZustand:
        gelesen = lies_zug(_ZUG, zug)
        pruefe_dran(self, zustand, sitz)
        z = zustand.model_copy(deep=True)
        if isinstance(gelesen, WuerfelnZug):
            if z.wurf >= WUERFE:
                raise Regelverstoss("Du hast schon drei Mal gewürfelt - trag jetzt ein.")
            # Beim ersten Wurf rollen alle; liegen lassen geht erst danach.
            halten = gelesen.halten if z.wurf else [False] * WUERFEL
            if all(halten):
                raise Regelverstoss("Du hältst alle Würfel - trag lieber ein.")
            z.wuerfel = [
                w if h else zufall.randint(1, 6) for w, h in zip(z.wuerfel, halten, strict=True)
            ]
            z.gehalten = list(halten)
            z.wurf += 1
            return z
        if z.wurf == 0:
            raise Regelverstoss("Erst würfeln, dann eintragen.")
        block = z.bloecke[sitz - 1]
        if block[gelesen.feld] is not None:
            raise Regelverstoss("Dieses Feld ist schon gefüllt.")
        wert = punkte(z.wuerfel, gelesen.feld)
        block[gelesen.feld] = wert
        z.letzter = (sitz, gelesen.feld, wert)
        z.wurf = 0
        z.gehalten = [False] * WUERFEL
        z.dran = gegner(sitz)
        return z

    def sicht(self, zustand: PokerZustand, sitz: int | None) -> PokerSicht:
        dran = None if _voll(zustand) else zustand.dran
        frei = zustand.bloecke[zustand.dran - 1]
        moeglich = (
            {f: punkte(zustand.wuerfel, f) for f, v in frei.items() if v is None}
            if zustand.wurf and dran is not None
            else {}
        )
        return PokerSicht(
            wuerfel=zustand.wuerfel,
            gehalten=zustand.gehalten,
            wurf=zustand.wurf,
            dran=dran,
            bloecke=zustand.bloecke,
            moeglich=moeglich,
            oben=[_oben(b) for b in zustand.bloecke],
            bonus=[_bonus(b) for b in zustand.bloecke],
            summen=[_summe(b) for b in zustand.bloecke],
            letzter=zustand.letzter,
        )


WUERFELPOKER = Wuerfelpoker()
