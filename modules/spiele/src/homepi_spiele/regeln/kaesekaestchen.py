"""Kaesekaestchen.

Ein Gitter aus 6 x 6 Punkten, also 5 x 5 Kaestchen. Abwechselnd einen
Strich zwischen zwei benachbarten Punkten ziehen. Wer mit seinem Strich ein
Kaestchen schliesst, bekommt es und ist gleich noch einmal dran. Sind alle
Striche gezogen, gewinnt, wer mehr Kaestchen hat.

``waagrecht[y][x]`` ist der Strich von Punkt (x, y) nach (x + 1, y),
``senkrecht[y][x]`` der von (x, y) nach (x, y + 1). Darin steht, wer ihn
gezogen hat - 0 heisst frei.
"""

from __future__ import annotations

import random
from collections.abc import Mapping
from typing import Any, ClassVar, Literal

from pydantic import BaseModel, Field, TypeAdapter

from . import Ergebnis, Regelverstoss, Spiel, gegner, lies_zug, pruefe_dran

KAESTCHEN = 5


class KaeseZustand(BaseModel):
    waagrecht: list[list[int]]
    senkrecht: list[list[int]]
    kaestchen: list[list[int]]
    dran: int
    beginner: int
    letzter: list[Any] | None = None


class Strich(BaseModel):
    art: Literal["strich"]
    richtung: Literal["h", "v"]
    x: int = Field(ge=0, le=KAESTCHEN)
    y: int = Field(ge=0, le=KAESTCHEN)


_ZUG: TypeAdapter[Strich] = TypeAdapter(Strich)


class KaeseSicht(BaseModel):
    spiel: Literal["kaese"] = "kaese"
    kaestchen_zahl: int = KAESTCHEN
    waagrecht: list[list[int]]
    senkrecht: list[list[int]]
    kaestchen: list[list[int]]
    dran: int | None
    #: ["h" | "v", x, y] des zuletzt gezogenen Strichs.
    letzter: list[Any] | None
    punkte: list[int]


def _punkte(kaestchen: list[list[int]]) -> list[int]:
    return [sum(row.count(p) for row in kaestchen) for p in (1, 2)]


def _geschlossen(z: KaeseZustand, x: int, y: int) -> bool:
    return bool(
        z.waagrecht[y][x] and z.waagrecht[y + 1][x] and z.senkrecht[y][x] and z.senkrecht[y][x + 1]
    )


class Kaesekaestchen(Spiel[KaeseZustand]):
    kennung: ClassVar[str] = "kaese"
    titel: ClassVar[str] = "Käsekästchen"
    familie = "brett"
    beschreibung: ClassVar[str] = "Striche ziehen. Wer ein Kästchen schließt, bekommt es."
    ziel: ClassVar[str] = "Mehr Kästchen schließen als der andere."
    ablauf: ClassVar[tuple[str, ...]] = (
        "Abwechselnd zieht jeder einen Strich zwischen zwei benachbarten Punkten.",
        "Wer mit seinem Strich ein Kästchen schließt, bekommt es und ist gleich noch einmal dran.",
        "Vorsicht mit dem dritten Strich an einem Kästchen - den vierten zieht dann der andere.",
    )
    zustand_typ: ClassVar[type[BaseModel]] = KaeseZustand

    def neu(self, beginner: int, zufall: random.Random) -> KaeseZustand:
        return KaeseZustand(
            waagrecht=[[0] * KAESTCHEN for _ in range(KAESTCHEN + 1)],
            senkrecht=[[0] * (KAESTCHEN + 1) for _ in range(KAESTCHEN)],
            kaestchen=[[0] * KAESTCHEN for _ in range(KAESTCHEN)],
            dran=beginner,
            beginner=beginner,
        )

    def ergebnis(self, zustand: KaeseZustand) -> Ergebnis | None:
        if any(0 in row for row in zustand.waagrecht) or any(0 in row for row in zustand.senkrecht):
            return None
        a, b = _punkte(zustand.kaestchen)
        grund = f"{max(a, b)} zu {min(a, b)} Kästchen"
        if a == b:
            return Ergebnis(gewinner=None, grund=grund)
        return Ergebnis(gewinner=1 if a > b else 2, grund=grund)

    def am_zug(self, zustand: KaeseZustand) -> frozenset[int]:
        return frozenset() if self.ergebnis(zustand) else frozenset({zustand.dran})

    def ziehen(
        self, zustand: KaeseZustand, sitz: int, zug: Mapping[str, Any], zufall: random.Random
    ) -> KaeseZustand:
        strich = lies_zug(_ZUG, zug)
        pruefe_dran(self, zustand, sitz)
        x, y = strich.x, strich.y
        if strich.richtung == "h":
            if x >= KAESTCHEN:
                raise Regelverstoss("Diesen Strich gibt es nicht.")
            linien = zustand.waagrecht
            nachbarn = [(x, y - 1), (x, y)]
        else:
            if y >= KAESTCHEN:
                raise Regelverstoss("Diesen Strich gibt es nicht.")
            linien = zustand.senkrecht
            nachbarn = [(x - 1, y), (x, y)]
        if linien[y][x]:
            raise Regelverstoss("Dieser Strich ist schon gezogen.")
        z = zustand.model_copy(deep=True)
        (z.waagrecht if strich.richtung == "h" else z.senkrecht)[y][x] = sitz
        z.letzter = [strich.richtung, x, y]
        geschlossen = False
        for kx, ky in nachbarn:
            if 0 <= kx < KAESTCHEN and 0 <= ky < KAESTCHEN and _geschlossen(z, kx, ky):
                z.kaestchen[ky][kx] = sitz
                geschlossen = True
        if not geschlossen:
            z.dran = gegner(sitz)
        return z

    def sicht(self, zustand: KaeseZustand, sitz: int | None) -> KaeseSicht:
        return KaeseSicht(
            waagrecht=zustand.waagrecht,
            senkrecht=zustand.senkrecht,
            kaestchen=zustand.kaestchen,
            dran=None if self.ergebnis(zustand) else zustand.dran,
            letzter=zustand.letzter,
            punkte=_punkte(zustand.kaestchen),
        )


KAESE = Kaesekaestchen()
