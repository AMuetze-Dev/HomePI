"""Reversi.

8 x 8 Felder, in der Mitte zwei Steine je Platz ueber Kreuz. Gesetzt wird
nur dort, wo man gegnerische Steine zwischen dem neuen und einem eigenen
einschliesst - waagrecht, senkrecht oder schraeg. Alle eingeschlossenen
Steine wechseln die Farbe.

Wer nicht setzen kann, setzt aus; das passiert von selbst. Kann keiner mehr
setzen, zaehlen die Steine.
"""

from __future__ import annotations

import random
from collections.abc import Mapping
from typing import Any, ClassVar, Literal

from pydantic import BaseModel, Field, TypeAdapter

from . import Ergebnis, Regelverstoss, Spiel, gegner, lies_zug, pruefe_dran

GROESSE = 8
RICHTUNGEN = tuple((dx, dy) for dx in (-1, 0, 1) for dy in (-1, 0, 1) if dx or dy)


class ReversiZustand(BaseModel):
    brett: list[int]
    dran: int
    beginner: int
    letzter: int | None = None
    gedreht: list[int] = Field(default_factory=list)
    #: Wer zuletzt aussetzen musste - fuer den Hinweis auf der Tafel.
    ausgesetzt: int | None = None


class Setzen(BaseModel):
    art: Literal["setzen"]
    feld: int = Field(ge=0, lt=GROESSE * GROESSE)


_ZUG: TypeAdapter[Setzen] = TypeAdapter(Setzen)


class ReversiSicht(BaseModel):
    spiel: Literal["reversi"] = "reversi"
    brett: list[int]
    dran: int | None
    ziele: list[int]
    letzter: int | None
    gedreht: list[int]
    ausgesetzt: int | None
    zaehler: list[int]


def _drehbar(brett: list[int], f: int, sitz: int) -> list[int]:
    if brett[f] != 0:
        return []
    x0, y0 = f % GROESSE, f // GROESSE
    alle: list[int] = []
    for dx, dy in RICHTUNGEN:
        linie: list[int] = []
        x, y = x0 + dx, y0 + dy
        while 0 <= x < GROESSE and 0 <= y < GROESSE and brett[y * GROESSE + x] == gegner(sitz):
            linie.append(y * GROESSE + x)
            x, y = x + dx, y + dy
        if linie and 0 <= x < GROESSE and 0 <= y < GROESSE and brett[y * GROESSE + x] == sitz:
            alle.extend(linie)
    return alle


def ziele(brett: list[int], sitz: int) -> list[int]:
    return [f for f in range(GROESSE * GROESSE) if _drehbar(brett, f, sitz)]


def _zaehler(brett: list[int]) -> list[int]:
    return [brett.count(1), brett.count(2)]


class Reversi(Spiel[ReversiZustand]):
    kennung: ClassVar[str] = "reversi"
    titel: ClassVar[str] = "Reversi"
    familie = "brett"
    beschreibung: ClassVar[str] = "Einschließen und umdrehen. Am Ende zählt die Farbe."
    ziel: ClassVar[str] = "Am Ende mehr Steine in der eigenen Farbe auf dem Brett haben."
    ablauf: ClassVar[tuple[str, ...]] = (
        (
            "Gesetzt wird nur dort, wo man gegnerische Steine zwischen dem neuen und "
            "einem eigenen einschließt - in jeder Richtung, auch schräg."
        ),
        "Alle eingeschlossenen Steine wechseln die Farbe.",
        "Wer nicht setzen kann, setzt aus. Kann keiner mehr, wird gezählt.",
    )
    zustand_typ: ClassVar[type[BaseModel]] = ReversiZustand

    def neu(self, beginner: int, zufall: random.Random) -> ReversiZustand:
        brett = [0] * (GROESSE * GROESSE)
        andere = gegner(beginner)
        brett[3 * GROESSE + 3] = brett[4 * GROESSE + 4] = andere
        brett[3 * GROESSE + 4] = brett[4 * GROESSE + 3] = beginner
        return ReversiZustand(brett=brett, dran=beginner, beginner=beginner)

    def ergebnis(self, zustand: ReversiZustand) -> Ergebnis | None:
        if ziele(zustand.brett, zustand.dran) or ziele(zustand.brett, gegner(zustand.dran)):
            return None
        a, b = _zaehler(zustand.brett)
        if a == b:
            return Ergebnis(gewinner=None, grund=f"{a} zu {b}")
        return Ergebnis(gewinner=1 if a > b else 2, grund=f"{max(a, b)} zu {min(a, b)}")

    def am_zug(self, zustand: ReversiZustand) -> frozenset[int]:
        return frozenset() if self.ergebnis(zustand) else frozenset({zustand.dran})

    def ziehen(
        self, zustand: ReversiZustand, sitz: int, zug: Mapping[str, Any], zufall: random.Random
    ) -> ReversiZustand:
        f = lies_zug(_ZUG, zug).feld
        pruefe_dran(self, zustand, sitz)
        if zustand.brett[f] != 0:
            raise Regelverstoss("Dieses Feld ist besetzt.")
        drehen = _drehbar(zustand.brett, f, sitz)
        if not drehen:
            raise Regelverstoss("Hier wird nichts umgedreht.")
        z = zustand.model_copy(deep=True)
        z.brett[f] = sitz
        for g in drehen:
            z.brett[g] = sitz
        z.letzter = f
        z.gedreht = drehen
        z.ausgesetzt = None
        if ziele(z.brett, gegner(sitz)):
            z.dran = gegner(sitz)
        elif ziele(z.brett, sitz):
            z.ausgesetzt = gegner(sitz)
        else:
            z.dran = gegner(sitz)
        return z

    def sicht(self, zustand: ReversiZustand, sitz: int | None) -> ReversiSicht:
        dran = None if self.ergebnis(zustand) else zustand.dran
        return ReversiSicht(
            brett=zustand.brett,
            dran=dran,
            ziele=ziele(zustand.brett, zustand.dran) if dran is not None and sitz == dran else [],
            letzter=zustand.letzter,
            gedreht=zustand.gedreht,
            ausgesetzt=zustand.ausgesetzt,
            zaehler=_zaehler(zustand.brett),
        )


REVERSI = Reversi()
