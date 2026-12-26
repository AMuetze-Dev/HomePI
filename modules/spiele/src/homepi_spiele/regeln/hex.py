"""Hex.

Ein Rautenbrett aus 9 x 9 Sechsecken. Platz 1 will Oben und Unten
verbinden, Platz 2 Links und Rechts. Abwechselnd setzt jeder einen Stein auf
ein freies Feld; geschlagen oder gezogen wird nie. Weil sich die Ketten
nicht kreuzen können, gewinnt immer genau einer.

Wer anfängt, hat einen Vorteil. Deshalb darf der Zweite in seinem ersten Zug
**tauschen**: Er übernimmt den ersten Stein, an der Diagonale gespiegelt,
damit er für seine Richtung dasselbe taugt - und der andere ist wieder dran.

Feld ``y * 9 + x``. Nachbarn von (x, y): links, rechts, oben, oben-rechts,
unten, unten-links - die Zeilen sind je ein halbes Feld nach rechts
verschoben.
"""

from __future__ import annotations

import random
from collections import deque
from collections.abc import Mapping
from typing import Any, ClassVar, Literal

from pydantic import BaseModel, Field, TypeAdapter

from . import Ergebnis, Regelverstoss, Spiel, gegner, lies_zug, pruefe_dran

GROESSE = 9
NACHBARN = ((1, 0), (-1, 0), (0, -1), (1, -1), (0, 1), (-1, 1))


class HexZustand(BaseModel):
    brett: list[int]
    dran: int
    beginner: int
    letzter: int | None = None
    zuege: int = 0
    getauscht: bool = False


class SetzenZug(BaseModel):
    art: Literal["setzen"]
    feld: int = Field(ge=0, lt=GROESSE * GROESSE)


class TauschenZug(BaseModel):
    art: Literal["tauschen"]


_ZUG: TypeAdapter[SetzenZug | TauschenZug] = TypeAdapter(SetzenZug | TauschenZug)


class HexSicht(BaseModel):
    spiel: Literal["hex"] = "hex"
    groesse: int = GROESSE
    brett: list[int]
    dran: int | None
    letzter: int | None
    darf_tauschen: bool
    getauscht: bool
    #: Die siegreiche Kette, sobald es eine gibt.
    weg: list[int]


def _weg(brett: list[int], sitz: int) -> list[int]:
    """Eine durchgehende Kette des Platzes von Rand zu Rand - oder leer."""

    def start(x: int, y: int) -> bool:
        return y == 0 if sitz == 1 else x == 0

    def ziel(x: int, y: int) -> bool:
        return y == GROESSE - 1 if sitz == 1 else x == GROESSE - 1

    herkunft: dict[int, int | None] = {}
    schlange: deque[int] = deque()
    for feld in range(GROESSE * GROESSE):
        if brett[feld] == sitz and start(feld % GROESSE, feld // GROESSE):
            herkunft[feld] = None
            schlange.append(feld)
    while schlange:
        feld = schlange.popleft()
        x, y = feld % GROESSE, feld // GROESSE
        if ziel(x, y):
            kette = []
            schritt: int | None = feld
            while schritt is not None:
                kette.append(schritt)
                schritt = herkunft[schritt]
            return kette[::-1]
        for dx, dy in NACHBARN:
            nx, ny = x + dx, y + dy
            if 0 <= nx < GROESSE and 0 <= ny < GROESSE:
                nachbar = ny * GROESSE + nx
                if brett[nachbar] == sitz and nachbar not in herkunft:
                    herkunft[nachbar] = feld
                    schlange.append(nachbar)
    return []


def _darf_tauschen(z: HexZustand) -> bool:
    return z.zuege == 1 and not z.getauscht and z.dran != z.beginner


class Hex(Spiel[HexZustand]):
    kennung: ClassVar[str] = "hex"
    titel: ClassVar[str] = "Hex"
    familie = "brett"
    beschreibung: ClassVar[str] = "Sechsecke setzen, die eigenen Ränder verbinden."
    ziel: ClassVar[str] = "Als Erster eine Kette eigener Steine zwischen deinen beiden Rändern."
    ablauf: ClassVar[tuple[str, ...]] = (
        (
            "Die Ränder sind eingefärbt: Wer die erste Farbe hat, verbindet oben und unten,"
            " die zweite links und rechts."
        ),
        "Abwechselnd setzt jeder einen Stein auf ein freies Feld. Gezogen und geschlagen wird nie.",
        "Steine verbinden sich über ihre sechs Seiten. Ein Unentschieden gibt es nicht.",
        (
            "Wer anfängt, hat einen Vorteil. Deshalb darf der Zweite in seinem ersten Zug"
            " tauschen und den ersten Stein für sich übernehmen."
        ),
    )
    zustand_typ: ClassVar[type[BaseModel]] = HexZustand

    def neu(self, beginner: int, zufall: random.Random) -> HexZustand:
        return HexZustand(brett=[0] * (GROESSE * GROESSE), dran=beginner, beginner=beginner)

    def ergebnis(self, zustand: HexZustand) -> Ergebnis | None:
        for sitz in (1, 2):
            if _weg(zustand.brett, sitz):
                return Ergebnis(gewinner=sitz, grund="Die Ränder sind verbunden")
        return None

    def am_zug(self, zustand: HexZustand) -> frozenset[int]:
        return frozenset() if self.ergebnis(zustand) else frozenset({zustand.dran})

    def ziehen(
        self, zustand: HexZustand, sitz: int, zug: Mapping[str, Any], zufall: random.Random
    ) -> HexZustand:
        gelesen = lies_zug(_ZUG, zug)
        pruefe_dran(self, zustand, sitz)
        z = zustand.model_copy(deep=True)
        if isinstance(gelesen, TauschenZug):
            if not _darf_tauschen(z):
                raise Regelverstoss("Tauschen geht nur im ersten Zug des Zweiten.")
            erster = z.brett.index(gegner(sitz))
            x, y = erster % GROESSE, erster // GROESSE
            z.brett[erster] = 0
            z.brett[x * GROESSE + y] = sitz
            z.letzter = x * GROESSE + y
            z.getauscht = True
        else:
            if z.brett[gelesen.feld]:
                raise Regelverstoss("Das Feld ist schon besetzt.")
            z.brett[gelesen.feld] = sitz
            z.letzter = gelesen.feld
        z.zuege += 1
        z.dran = gegner(sitz)
        return z

    def sicht(self, zustand: HexZustand, sitz: int | None) -> HexSicht:
        ergebnis = self.ergebnis(zustand)
        weg = _weg(zustand.brett, ergebnis.gewinner) if ergebnis and ergebnis.gewinner else []
        return HexSicht(
            brett=zustand.brett,
            dran=None if ergebnis else zustand.dran,
            letzter=zustand.letzter,
            darf_tauschen=_darf_tauschen(zustand) and not ergebnis,
            getauscht=zustand.getauscht,
            weg=weg,
        )


HEX = Hex()
