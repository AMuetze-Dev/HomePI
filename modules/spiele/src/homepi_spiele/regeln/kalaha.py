"""Kalaha.

Jeder hat sechs Mulden mit je vier Steinen und rechts davon einen Speicher.
Wer dran ist, nimmt alle Steine einer eigenen Mulde und legt sie einzeln
gegen den Uhrzeigersinn in die folgenden Mulden - in den eigenen Speicher
auch, in den des anderen nicht.

- Landet der letzte Stein im eigenen Speicher, ist man noch einmal dran.
- Landet er in einer leeren eigenen Mulde und gegenueber liegen Steine,
  kommen beide in den eigenen Speicher.

Ist eine Seite leer, nimmt jeder, was auf seiner Seite liegt, in seinen
Speicher. Wer mehr hat, gewinnt.

``mulden[p][i]``: Mulde i des Platzes p+1, von links nach rechts aus seiner
Sicht. Gegenueber von Mulde i liegt die Mulde 5 - i des anderen.
"""

from __future__ import annotations

import random
from collections.abc import Mapping
from typing import Any, ClassVar, Literal

from pydantic import BaseModel, Field, TypeAdapter

from . import Ergebnis, Regelverstoss, Spiel, gegner, lies_zug, pruefe_dran

MULDEN = 6
STEINE = 4


class KalahaZustand(BaseModel):
    mulden: list[list[int]]
    speicher: list[int]
    dran: int
    beginner: int
    #: [Platz, Mulde] des letzten Zugs.
    letzter: list[int] | None = None
    nochmal: bool = False
    gefangen: int = 0


class MuldeZug(BaseModel):
    art: Literal["mulde"]
    mulde: int = Field(ge=0, lt=MULDEN)


_ZUG: TypeAdapter[MuldeZug] = TypeAdapter(MuldeZug)


class KalahaSicht(BaseModel):
    spiel: Literal["kalaha"] = "kalaha"
    mulden: list[list[int]]
    speicher: list[int]
    dran: int | None
    letzter: list[int] | None
    nochmal: bool
    gefangen: int


def _leer(z: KalahaZustand) -> bool:
    return not any(z.mulden[0]) or not any(z.mulden[1])


class Kalaha(Spiel[KalahaZustand]):
    kennung: ClassVar[str] = "kalaha"
    titel: ClassVar[str] = "Kalaha"
    familie = "brett"
    beschreibung: ClassVar[str] = "Steine reihum in Mulden säen. Wer mehr im Speicher hat, gewinnt."
    ziel: ClassVar[str] = "Am Ende mehr Steine im eigenen Speicher haben."
    ablauf: ClassVar[tuple[str, ...]] = (
        (
            "Tipp eine eigene Mulde an: Ihre Steine werden einzeln gegen den "
            "Uhrzeigersinn in die folgenden Mulden gelegt - in den eigenen Speicher auch,"
            " in den des anderen nicht."
        ),
        "Landet der letzte Stein im eigenen Speicher, bist du noch einmal dran.",
        "Landet er in einer leeren eigenen Mulde, gehören dir dieser Stein und alle gegenüber.",
        "Ist eine Seite leer, nimmt jeder, was noch auf seiner Seite liegt.",
    )
    zustand_typ: ClassVar[type[BaseModel]] = KalahaZustand

    def neu(self, beginner: int, zufall: random.Random) -> KalahaZustand:
        return KalahaZustand(
            mulden=[[STEINE] * MULDEN, [STEINE] * MULDEN],
            speicher=[0, 0],
            dran=beginner,
            beginner=beginner,
        )

    def ergebnis(self, zustand: KalahaZustand) -> Ergebnis | None:
        if not _leer(zustand):
            return None
        a = zustand.speicher[0] + sum(zustand.mulden[0])
        b = zustand.speicher[1] + sum(zustand.mulden[1])
        grund = f"{max(a, b)} zu {min(a, b)}"
        if a == b:
            return Ergebnis(gewinner=None, grund=grund)
        return Ergebnis(gewinner=1 if a > b else 2, grund=grund)

    def am_zug(self, zustand: KalahaZustand) -> frozenset[int]:
        return frozenset() if self.ergebnis(zustand) else frozenset({zustand.dran})

    def ziehen(
        self, zustand: KalahaZustand, sitz: int, zug: Mapping[str, Any], zufall: random.Random
    ) -> KalahaZustand:
        mulde = lies_zug(_ZUG, zug).mulde
        pruefe_dran(self, zustand, sitz)
        eigen = sitz - 1
        if zustand.mulden[eigen][mulde] == 0:
            raise Regelverstoss("Diese Mulde ist leer.")
        z = zustand.model_copy(deep=True)
        steine = z.mulden[eigen][mulde]
        z.mulden[eigen][mulde] = 0
        # Ort: (Seite, Mulde); Mulde 6 ist der Speicher.
        seite, i = eigen, mulde
        while steine:
            i += 1
            if i > MULDEN or (i == MULDEN and seite != eigen):
                seite, i = 1 - seite, 0
            if i == MULDEN:
                z.speicher[eigen] += 1
            else:
                z.mulden[seite][i] += 1
            steine -= 1
        z.letzter = [sitz, mulde]
        z.gefangen = 0
        z.nochmal = i == MULDEN
        if not z.nochmal and seite == eigen and z.mulden[eigen][i] == 1:
            gegenueber = z.mulden[1 - eigen][MULDEN - 1 - i]
            if gegenueber:
                z.speicher[eigen] += gegenueber + 1
                z.mulden[eigen][i] = 0
                z.mulden[1 - eigen][MULDEN - 1 - i] = 0
                z.gefangen = gegenueber
        if not z.nochmal:
            z.dran = gegner(sitz)
        if _leer(z):
            for p in (0, 1):
                z.speicher[p] += sum(z.mulden[p])
                z.mulden[p] = [0] * MULDEN
        return z

    def sicht(self, zustand: KalahaZustand, sitz: int | None) -> KalahaSicht:
        return KalahaSicht(
            mulden=zustand.mulden,
            speicher=zustand.speicher,
            dran=None if self.ergebnis(zustand) else zustand.dran,
            letzter=zustand.letzter,
            nochmal=zustand.nochmal,
            gefangen=zustand.gefangen,
        )


KALAHA = Kalaha()
