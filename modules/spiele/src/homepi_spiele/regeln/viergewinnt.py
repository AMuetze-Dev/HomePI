"""Vier gewinnt.

7 Spalten, 6 Zeilen. Abwechselnd einen Stein in eine Spalte werfen; er
faellt bis nach unten. Wer zuerst vier in einer Reihe hat - waagrecht,
senkrecht oder schraeg -, gewinnt. Ist das Brett voll, ist es unentschieden.

Nichts ist verdeckt: Handys und Tafel sehen dasselbe.
"""

from __future__ import annotations

import random
from collections.abc import Mapping
from typing import Any, ClassVar, Literal

from pydantic import BaseModel, Field, TypeAdapter

from . import Ergebnis, Regelverstoss, Spiel, gegner, lies_zug

BREITE = 7
HOEHE = 6
RICHTUNGEN = ((1, 0), (0, 1), (1, 1), (1, -1))


class VierZustand(BaseModel):
    #: Zeile 0 ist oben. 0 = leer, sonst der Platz.
    brett: list[list[int]]
    dran: int
    beginner: int
    letzter: list[int] | None = None


class Einwurf(BaseModel):
    art: Literal["einwurf"]
    spalte: int = Field(ge=0, lt=BREITE)


_ZUG: TypeAdapter[Einwurf] = TypeAdapter(Einwurf)


class VierSicht(BaseModel):
    spiel: Literal["vier"] = "vier"
    breite: int = BREITE
    hoehe: int = HOEHE
    brett: list[list[int]]
    dran: int | None
    letzter: list[int] | None
    #: Die Felder der Siegerreihe als [x, y] - fuer die Hervorhebung.
    gewinnreihe: list[list[int]]


def _reihe(brett: list[list[int]]) -> tuple[int, list[list[int]]] | None:
    for y in range(HOEHE):
        for x in range(BREITE):
            stein = brett[y][x]
            if stein == 0:
                continue
            for dx, dy in RICHTUNGEN:
                felder = [(x + i * dx, y + i * dy) for i in range(4)]
                if all(
                    0 <= fx < BREITE and 0 <= fy < HOEHE and brett[fy][fx] == stein
                    for fx, fy in felder
                ):
                    return stein, [[fx, fy] for fx, fy in felder]
    return None


def _voll(brett: list[list[int]]) -> bool:
    return all(feld != 0 for feld in brett[0])


class VierGewinnt(Spiel[VierZustand]):
    kennung: ClassVar[str] = "vier"
    titel: ClassVar[str] = "Vier gewinnt"
    familie = "brett"
    beschreibung: ClassVar[str] = "Steine einwerfen, vier in einer Reihe gewinnen."
    ziel: ClassVar[str] = "Als Erster vier eigene Steine in eine Reihe bringen."
    ablauf: ClassVar[tuple[str, ...]] = (
        (
            "Abwechselnd wirft jeder einen Stein in eine der sieben Spalten. Er fällt bis"
            " ganz nach unten."
        ),
        "Die Reihe zählt waagrecht, senkrecht und schräg.",
        "Ist das Brett voll und keiner hat vier, ist es unentschieden.",
    )
    zustand_typ: ClassVar[type[BaseModel]] = VierZustand

    def neu(self, beginner: int, zufall: random.Random) -> VierZustand:
        return VierZustand(
            brett=[[0] * BREITE for _ in range(HOEHE)], dran=beginner, beginner=beginner
        )

    def ergebnis(self, zustand: VierZustand) -> Ergebnis | None:
        reihe = _reihe(zustand.brett)
        if reihe is not None:
            return Ergebnis(gewinner=reihe[0], grund="Vier in einer Reihe")
        if _voll(zustand.brett):
            return Ergebnis(gewinner=None, grund="Das Brett ist voll")
        return None

    def am_zug(self, zustand: VierZustand) -> frozenset[int]:
        return frozenset() if self.ergebnis(zustand) else frozenset({zustand.dran})

    def ziehen(
        self, zustand: VierZustand, sitz: int, zug: Mapping[str, Any], zufall: random.Random
    ) -> VierZustand:
        einwurf = lies_zug(_ZUG, zug)
        if self.ergebnis(zustand) is not None:
            raise Regelverstoss("Die Partie ist vorbei.")
        if zustand.dran != sitz:
            raise Regelverstoss("Du bist nicht dran.")
        z = zustand.model_copy(deep=True)
        frei = [y for y in range(HOEHE) if z.brett[y][einwurf.spalte] == 0]
        if not frei:
            raise Regelverstoss("Diese Spalte ist voll.")
        y = frei[-1]
        z.brett[y][einwurf.spalte] = sitz
        z.letzter = [einwurf.spalte, y]
        z.dran = gegner(sitz)
        return z

    def sicht(self, zustand: VierZustand, sitz: int | None) -> VierSicht:
        reihe = _reihe(zustand.brett)
        return VierSicht(
            brett=zustand.brett,
            dran=None if self.ergebnis(zustand) else zustand.dran,
            letzter=zustand.letzter,
            gewinnreihe=reihe[1] if reihe else [],
        )


VIER = VierGewinnt()
