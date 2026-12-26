"""Fuenf in einer Reihe.

15 x 15 Punkte. Abwechselnd einen Stein setzen; wer zuerst fuenf (oder
mehr) in einer Reihe hat - waagrecht, senkrecht oder schraeg -, gewinnt.
Ist das Brett voll, ist es unentschieden.
"""

from __future__ import annotations

import random
from collections.abc import Mapping
from typing import Any, ClassVar, Literal

from pydantic import BaseModel, Field, TypeAdapter

from . import Ergebnis, Regelverstoss, Spiel, gegner, lies_zug, pruefe_dran

GROESSE = 15
RICHTUNGEN = ((1, 0), (0, 1), (1, 1), (1, -1))


class FuenfZustand(BaseModel):
    brett: list[int]
    dran: int
    beginner: int
    letzter: int | None = None


class Setzen(BaseModel):
    art: Literal["setzen"]
    feld: int = Field(ge=0, lt=GROESSE * GROESSE)


_ZUG: TypeAdapter[Setzen] = TypeAdapter(Setzen)


class FuenfSicht(BaseModel):
    spiel: Literal["fuenf"] = "fuenf"
    groesse: int = GROESSE
    brett: list[int]
    dran: int | None
    letzter: int | None
    #: Die Siegerreihe, fuer die Hervorhebung.
    reihe: list[int]


def _reihe(brett: list[int]) -> tuple[int, list[int]] | None:
    for f, stein in enumerate(brett):
        if stein == 0:
            continue
        x, y = f % GROESSE, f // GROESSE
        for dx, dy in RICHTUNGEN:
            # Nur vom Anfang einer Reihe aus zaehlen.
            px, py = x - dx, y - dy
            if 0 <= px < GROESSE and 0 <= py < GROESSE and brett[py * GROESSE + px] == stein:
                continue
            felder = []
            cx, cy = x, y
            while 0 <= cx < GROESSE and 0 <= cy < GROESSE and brett[cy * GROESSE + cx] == stein:
                felder.append(cy * GROESSE + cx)
                cx, cy = cx + dx, cy + dy
            if len(felder) >= 5:
                return stein, felder
    return None


class Fuenf(Spiel[FuenfZustand]):
    kennung: ClassVar[str] = "fuenf"
    titel: ClassVar[str] = "Fünf in einer Reihe"
    familie = "brett"
    beschreibung: ClassVar[str] = "Großes Brett, abwechselnd setzen. Fünf am Stück gewinnen."
    ziel: ClassVar[str] = "Als Erster fünf eigene Steine ohne Lücke in eine Reihe bringen."
    ablauf: ClassVar[tuple[str, ...]] = (
        "Abwechselnd setzt jeder einen Stein auf einen freien Punkt des großen Bretts.",
        "Die Reihe zählt waagrecht, senkrecht und schräg.",
        "Tipp: Drei offene in einer Reihe sind gefährlich - der andere sollte sie früh zumachen.",
    )
    zustand_typ: ClassVar[type[BaseModel]] = FuenfZustand

    def neu(self, beginner: int, zufall: random.Random) -> FuenfZustand:
        return FuenfZustand(brett=[0] * (GROESSE * GROESSE), dran=beginner, beginner=beginner)

    def ergebnis(self, zustand: FuenfZustand) -> Ergebnis | None:
        reihe = _reihe(zustand.brett)
        if reihe is not None:
            return Ergebnis(gewinner=reihe[0], grund="Fünf in einer Reihe")
        if all(zustand.brett):
            return Ergebnis(gewinner=None, grund="Das Brett ist voll")
        return None

    def am_zug(self, zustand: FuenfZustand) -> frozenset[int]:
        return frozenset() if self.ergebnis(zustand) else frozenset({zustand.dran})

    def ziehen(
        self, zustand: FuenfZustand, sitz: int, zug: Mapping[str, Any], zufall: random.Random
    ) -> FuenfZustand:
        f = lies_zug(_ZUG, zug).feld
        pruefe_dran(self, zustand, sitz)
        if zustand.brett[f] != 0:
            raise Regelverstoss("Dieser Punkt ist besetzt.")
        z = zustand.model_copy(deep=True)
        z.brett[f] = sitz
        z.letzter = f
        z.dran = gegner(sitz)
        return z

    def sicht(self, zustand: FuenfZustand, sitz: int | None) -> FuenfSicht:
        reihe = _reihe(zustand.brett)
        return FuenfSicht(
            brett=zustand.brett,
            dran=None if self.ergebnis(zustand) else zustand.dran,
            letzter=zustand.letzter,
            reihe=reihe[1] if reihe else [],
        )


FUENF = Fuenf()
