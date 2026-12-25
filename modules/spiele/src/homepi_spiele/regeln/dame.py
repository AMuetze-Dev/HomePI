"""Dame, nach deutschen Regeln.

8 x 8 Felder, gespielt auf den dunklen. Jeder beginnt mit zwoelf Steinen auf
den drei Reihen vor sich. Ein Stein zieht schraeg ein Feld nach vorn und
schlaegt, indem er ueber einen gegnerischen Stein springt - nach vorn und
nach hinten. Es herrscht **Schlagzwang**: Wer schlagen kann, muss, und eine
Sprungkette wird zu Ende gesprungen. Welche Kette, darf man waehlen.

Wer die letzte Reihe erreicht, wird **Dame**. Sie zieht beliebig weit
schraeg und schlaegt auch auf Abstand: ueber genau einen Stein hinweg, mit
freier Landung irgendwo dahinter. Geschlagene Steine verschwinden erst nach
dem Zug, man springt also nicht zweimal ueber denselben.

Verloren hat, wer keinen Stein mehr hat oder nicht mehr ziehen kann. Nach
fuenfzig Zuegen ohne Schlagen ist es unentschieden.

Feld ``y * 8 + x``; Zeile 0 ist oben, Platz 1 spielt von unten nach oben.
"""

from __future__ import annotations

import random
from collections.abc import Mapping
from typing import Any, ClassVar, Literal

from pydantic import BaseModel, Field, TypeAdapter

from . import Ergebnis, Regelverstoss, Spiel, gegner, lies_zug, pruefe_dran

GROESSE = 8
REMIS_NACH = 50
SCHRAEG = ((1, 1), (1, -1), (-1, 1), (-1, -1))


def feld(x: int, y: int) -> int:
    return y * GROESSE + x


def _xy(f: int) -> tuple[int, int]:
    return f % GROESSE, f // GROESSE


def _auf_dem_brett(x: int, y: int) -> bool:
    return 0 <= x < GROESSE and 0 <= y < GROESSE


def _besitzer(stein: int) -> int:
    """1 und 3 gehoeren Platz 1, 2 und 4 Platz 2."""
    return 0 if stein == 0 else (1 if stein in (1, 3) else 2)


def _ist_dame(stein: int) -> bool:
    return stein >= 3


def _vorn(sitz: int) -> int:
    return -1 if sitz == 1 else 1


def _letzte_reihe(sitz: int) -> int:
    return 0 if sitz == 1 else GROESSE - 1


class DameZustand(BaseModel):
    #: 0 leer, 1/2 Stein, 3/4 Dame des Platzes 1/2.
    brett: list[int]
    dran: int
    beginner: int
    letzter: list[int] | None = None
    geschlagen: list[int] = Field(default_factory=list)
    ohne_schlagen: int = 0


class DameZug(BaseModel):
    art: Literal["zug"]
    weg: list[int] = Field(min_length=2, max_length=20)


_ZUG: TypeAdapter[DameZug] = TypeAdapter(DameZug)


class DameStein(BaseModel):
    feld: int
    sitz: int
    dame: bool


class DameSicht(BaseModel):
    spiel: Literal["dame"] = "dame"
    steine: list[DameStein]
    dran: int | None
    #: Nur fuer den, der dran ist: jeder erlaubte Weg, Feld fuer Feld.
    zuege: list[list[int]]
    schlagzwang: bool
    letzter: list[int] | None
    geschlagen: list[int]
    anzahl: list[int]


def _spruenge(
    brett: list[int], start: int, f: int, stein: int, geschlagen: tuple[int, ...]
) -> list[tuple[list[int], tuple[int, ...]]]:
    """Alle vollstaendigen Sprungketten ab ``f`` - nur solche, nach denen kein
    weiterer Sprung mehr geht."""
    sitz = _besitzer(stein)
    x, y = _xy(f)
    ketten: list[tuple[list[int], tuple[int, ...]]] = []
    for dx, dy in SCHRAEG:
        if _ist_dame(stein):
            # Bis zum ersten Stein gleiten.
            i = 1
            while _auf_dem_brett(x + i * dx, y + i * dy):
                g = feld(x + i * dx, y + i * dy)
                if brett[g] != 0 and g != start:
                    break
                i += 1
            if not _auf_dem_brett(x + i * dx, y + i * dy):
                continue
            opfer = feld(x + i * dx, y + i * dy)
            landungen = []
            j = i + 1
            while _auf_dem_brett(x + j * dx, y + j * dy):
                g = feld(x + j * dx, y + j * dy)
                if brett[g] != 0 and g != start:
                    break
                landungen.append(g)
                j += 1
        else:
            if not _auf_dem_brett(x + 2 * dx, y + 2 * dy):
                continue
            opfer = feld(x + dx, y + dy)
            ziel = feld(x + 2 * dx, y + 2 * dy)
            landungen = [ziel] if brett[ziel] == 0 or ziel == start else []
        if _besitzer(brett[opfer]) != gegner(sitz) or opfer in geschlagen:
            continue
        for landung in landungen:
            weiter = _spruenge(brett, start, landung, stein, (*geschlagen, opfer))
            if weiter:
                ketten.extend(([f, *w], g) for w, g in weiter)
            else:
                ketten.append(([f, landung], (*geschlagen, opfer)))
    return ketten


def _alle(brett: list[int], sitz: int) -> list[tuple[list[int], tuple[int, ...]]]:
    eigene = [f for f, s in enumerate(brett) if _besitzer(s) == sitz]
    schlaege = [k for f in eigene for k in _spruenge(brett, f, f, brett[f], ())]
    if schlaege:
        return schlaege
    zuege: list[tuple[list[int], tuple[int, ...]]] = []
    for f in eigene:
        x, y = _xy(f)
        stein = brett[f]
        for dx, dy in SCHRAEG:
            if not _ist_dame(stein) and dy != _vorn(sitz):
                continue
            i = 1
            while _auf_dem_brett(x + i * dx, y + i * dy):
                g = feld(x + i * dx, y + i * dy)
                if brett[g] != 0:
                    break
                zuege.append(([f, g], ()))
                if not _ist_dame(stein):
                    break
                i += 1
    return zuege


def zuege(brett: list[int], sitz: int) -> list[list[int]]:
    return [weg for weg, _ in _alle(brett, sitz)]


class Dame(Spiel[DameZustand]):
    kennung: ClassVar[str] = "dame"
    titel: ClassVar[str] = "Dame"
    familie = "brett"
    beschreibung: ClassVar[str] = "Schräg ziehen, überspringen, Schlagzwang. Hinten wird man Dame."
    ziel: ClassVar[str] = (
        "Alle Steine des anderen schlagen oder ihn so einsperren, dass er nicht mehr ziehen kann."
    )
    ablauf: ClassVar[tuple[str, ...]] = (
        "Gezogen wird schräg ein Feld nach vorn, nur auf den dunklen Feldern.",
        (
            "Geschlagen wird, indem man über einen gegnerischen Stein springt - auch nach"
            " hinten. Wer schlagen kann, muss."
        ),
        "Eine Sprungkette wird zu Ende gesprungen.",
        (
            "Wer die letzte Reihe erreicht, wird Dame: Sie zieht beliebig weit schräg und"
            " schlägt auch auf Abstand."
        ),
    )
    zustand_typ: ClassVar[type[BaseModel]] = DameZustand

    def neu(self, beginner: int, zufall: random.Random) -> DameZustand:
        brett = [0] * (GROESSE * GROESSE)
        for y in range(GROESSE):
            for x in range(GROESSE):
                if (x + y) % 2 == 1 and y < 3:
                    brett[feld(x, y)] = 2
                elif (x + y) % 2 == 1 and y >= GROESSE - 3:
                    brett[feld(x, y)] = 1
        return DameZustand(brett=brett, dran=beginner, beginner=beginner)

    def ergebnis(self, zustand: DameZustand) -> Ergebnis | None:
        if not any(_besitzer(s) == zustand.dran for s in zustand.brett):
            return Ergebnis(gewinner=gegner(zustand.dran), grund="Keine Steine mehr")
        if not _alle(zustand.brett, zustand.dran):
            return Ergebnis(gewinner=gegner(zustand.dran), grund="Kein Zug mehr möglich")
        if zustand.ohne_schlagen >= REMIS_NACH:
            return Ergebnis(gewinner=None, grund=f"{REMIS_NACH} Züge ohne Schlagen")
        return None

    def am_zug(self, zustand: DameZustand) -> frozenset[int]:
        return frozenset() if self.ergebnis(zustand) else frozenset({zustand.dran})

    def ziehen(
        self, zustand: DameZustand, sitz: int, zug: Mapping[str, Any], zufall: random.Random
    ) -> DameZustand:
        weg = lies_zug(_ZUG, zug).weg
        pruefe_dran(self, zustand, sitz)
        moeglich = _alle(zustand.brett, sitz)
        treffer = [g for w, g in moeglich if w == weg]
        if not treffer:
            if any(w[: len(weg)] == weg for w, g in moeglich if g):
                raise Regelverstoss("Du musst weiter springen.")
            if moeglich and moeglich[0][1] and len(weg) >= 2:
                raise Regelverstoss("Du musst schlagen.")
            raise Regelverstoss("Dieser Zug ist nicht erlaubt.")
        geschlagen = treffer[0]
        z = zustand.model_copy(deep=True)
        stein = z.brett[weg[0]]
        z.brett[weg[0]] = 0
        for g in geschlagen:
            z.brett[g] = 0
        _, y = _xy(weg[-1])
        if not _ist_dame(stein) and y == _letzte_reihe(sitz):
            stein += 2
        z.brett[weg[-1]] = stein
        z.letzter = weg
        z.geschlagen = list(geschlagen)
        z.ohne_schlagen = 0 if geschlagen else z.ohne_schlagen + 1
        z.dran = gegner(sitz)
        return z

    def sicht(self, zustand: DameZustand, sitz: int | None) -> DameSicht:
        vorbei = self.ergebnis(zustand) is not None
        dran = None if vorbei else zustand.dran
        moeglich = _alle(zustand.brett, zustand.dran) if dran is not None else []
        return DameSicht(
            steine=[
                DameStein(feld=f, sitz=_besitzer(s), dame=_ist_dame(s))
                for f, s in enumerate(zustand.brett)
                if s
            ],
            dran=dran,
            zuege=[w for w, _ in moeglich] if sitz == dran else [],
            schlagzwang=bool(moeglich and moeglich[0][1]),
            letzter=zustand.letzter,
            geschlagen=zustand.geschlagen,
            anzahl=[sum(1 for s in zustand.brett if _besitzer(s) == p) for p in (1, 2)],
        )


DAME = Dame()
