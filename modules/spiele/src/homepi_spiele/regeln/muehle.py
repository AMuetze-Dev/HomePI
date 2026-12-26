"""Mühle.

24 Punkte auf drei ineinanderliegenden Quadraten, die Seitenmitten
verbunden. Jeder hat neun Steine.

1. **Setzen:** Abwechselnd je einen Stein auf einen freien Punkt, bis alle
   neun gesetzt sind.
2. **Ziehen:** Danach zieht man einen eigenen Stein auf einen freien
   Nachbarpunkt. Wer nur noch drei Steine hat, darf **springen** - auf
   jeden freien Punkt.

Drei eigene Steine auf einer Linie sind eine **Mühle**. Wer eine schließt,
nimmt dem anderen einen Stein - aber keinen, der in einer Mühle steht,
solange es andere gibt. Wer nur noch zwei Steine hat oder nicht mehr ziehen
kann, verliert. Nach 50 Zügen ohne Mühle ist es unentschieden.

Die Punkte heißen wie üblich a1 bis g7: Spalten a-g von links, Zeilen 1-7
von unten. Nichts ist verdeckt.
"""

from __future__ import annotations

import random
from collections.abc import Mapping, Sequence
from typing import Annotated, Any, ClassVar, Literal

from pydantic import BaseModel, Field, TypeAdapter

from . import Ergebnis, Regelverstoss, Spiel, gegner, lies_zug, pruefe_dran

STEINE = 9
REMIS_NACH = 50


def _quadrat(ring: int) -> list[tuple[int, int]]:
    """Die acht Punkte eines Rings im Uhrzeigersinn, oben links zuerst, als
    (Spalte, Zeile) in einem Raster von 7 x 7, Zeile 0 oben."""
    d = 3 - ring
    lo, mi, hi = 3 - d, 3, 3 + d
    return [(lo, lo), (mi, lo), (hi, lo), (hi, mi), (hi, hi), (mi, hi), (lo, hi), (lo, mi)]


#: Alle Punkte: aussen 0-7, Mitte 8-15, innen 16-23.
PUNKTE: tuple[tuple[int, int], ...] = tuple(p for ring in range(3) for p in _quadrat(ring))
NAMEN: tuple[str, ...] = tuple(f"{'abcdefg'[x]}{7 - y}" for x, y in PUNKTE)
_NUMMER = {name: i for i, name in enumerate(NAMEN)}


def _nachbarn() -> tuple[tuple[int, ...], ...]:
    nachbarn: list[set[int]] = [set() for _ in PUNKTE]
    for ring in range(3):
        for stelle in range(8):
            a, b = 8 * ring + stelle, 8 * ring + (stelle + 1) % 8
            nachbarn[a].add(b)
            nachbarn[b].add(a)
    for stelle in range(1, 8, 2):
        for ring in range(2):
            a, b = 8 * ring + stelle, 8 * (ring + 1) + stelle
            nachbarn[a].add(b)
            nachbarn[b].add(a)
    return tuple(tuple(sorted(n)) for n in nachbarn)


NACHBARN = _nachbarn()

MUEHLEN: tuple[tuple[int, int, int], ...] = tuple(
    [
        (8 * ring + s, 8 * ring + (s + 1) % 8, 8 * ring + (s + 2) % 8)
        for ring in range(3)
        for s in range(0, 8, 2)
    ]
    + [(s, s + 8, s + 16) for s in range(1, 8, 2)]
)


def punkt(name: str) -> int:
    """Die Nummer des Punkts "d7"."""
    return _NUMMER[name]


class MuehleZustand(BaseModel):
    #: Je Punkt: 0 frei, sonst der Platz.
    steine: list[int]
    dran: int
    beginner: int
    zu_setzen: list[int]
    #: Wer dran ist, hat eine Mühle geschlossen und nimmt jetzt einen Stein.
    muss_schlagen: bool = False
    letzter: list[int] | None = None
    #: Der Punkt, von dem zuletzt ein Stein genommen wurde.
    geschlagen: int | None = None
    #: Die Mühle, die der letzte Zug geschlossen hat - sortiert.
    muehle: list[int] = Field(default_factory=list)
    #: Züge seit der letzten Mühle, sobald alle Steine gesetzt sind.
    ohne_muehle: int = 0


class Setzen(BaseModel):
    art: Literal["setzen"]
    nach: int = Field(ge=0, lt=len(PUNKTE))


class Ziehen(BaseModel):
    art: Literal["ziehen"]
    von: int = Field(ge=0, lt=len(PUNKTE))
    nach: int = Field(ge=0, lt=len(PUNKTE))


class Schlagen(BaseModel):
    art: Literal["schlagen"]
    feld: int = Field(ge=0, lt=len(PUNKTE))


_ZUG: TypeAdapter[Setzen | Ziehen | Schlagen] = TypeAdapter(
    Annotated[Setzen | Ziehen | Schlagen, Field(discriminator="art")]
)


class MuehleZiele(BaseModel):
    von: int
    nach: list[int]


class MuehleSicht(BaseModel):
    spiel: Literal["muehle"] = "muehle"
    #: [Spalte, Zeile] je Punkt im Raster 7 x 7, Zeile 0 oben.
    orte: list[tuple[int, int]]
    namen: list[str]
    steine: list[int]
    dran: int | None
    #: Nur für den, der dran ist: was er jetzt tun kann.
    aktion: Literal["setzen", "ziehen", "schlagen"] | None
    #: Beim Setzen die freien Punkte, beim Schlagen die nehmbaren Steine.
    ziele: list[int]
    #: Beim Ziehen jeder bewegliche Stein mit seinen Zielen.
    zuege: list[MuehleZiele]
    zu_setzen: list[int]
    auf_dem_brett: list[int]
    springen: list[bool]
    muss_schlagen: bool
    letzter: list[int] | None
    geschlagen: int | None
    muehle: list[int]


def _anzahl(steine: Sequence[int], sitz: int) -> int:
    return sum(1 for s in steine if s == sitz)


def _in_muehle(steine: Sequence[int], feld: int) -> list[int] | None:
    sitz = steine[feld]
    for muehle in MUEHLEN:
        if feld in muehle and all(steine[i] == sitz for i in muehle):
            return sorted(muehle)
    return None


def _nehmbar(steine: Sequence[int], sitz: int) -> list[int]:
    """Welche Steine ``sitz`` dem anderen nehmen darf."""
    fremde = [i for i, s in enumerate(steine) if s == gegner(sitz)]
    frei = [i for i in fremde if _in_muehle(steine, i) is None]
    return frei or fremde


def _springt(z: MuehleZustand, sitz: int) -> bool:
    return z.zu_setzen[sitz - 1] == 0 and _anzahl(z.steine, sitz) == 3


def _zuege(z: MuehleZustand, sitz: int) -> list[MuehleZiele]:
    leer = [i for i, s in enumerate(z.steine) if s == 0]
    zuege = []
    for i, s in enumerate(z.steine):
        if s != sitz:
            continue
        nach = leer if _springt(z, sitz) else [n for n in NACHBARN[i] if z.steine[n] == 0]
        if nach:
            zuege.append(MuehleZiele(von=i, nach=list(nach)))
    return zuege


class Muehle(Spiel[MuehleZustand]):
    kennung: ClassVar[str] = "muehle"
    titel: ClassVar[str] = "Mühle"
    familie = "brett"
    beschreibung: ClassVar[str] = "Neun Steine setzen, ziehen, Mühlen schließen."
    ziel: ClassVar[str] = (
        "Dem anderen so viele Steine nehmen, dass er nur noch zwei hat oder nicht mehr ziehen kann."
    )
    ablauf: ClassVar[tuple[str, ...]] = (
        "Erst setzt jeder abwechselnd seine neun Steine auf freie Punkte.",
        (
            "Danach zieht man einen Stein auf einen freien Nachbarpunkt. Wer nur noch "
            "drei hat, darf springen - auf jeden freien Punkt."
        ),
        (
            "Drei eigene Steine auf einer Linie sind eine Mühle. Wer eine schließt, nimmt"
            " dem anderen einen Stein weg - möglichst keinen aus einer Mühle."
        ),
    )
    zustand_typ: ClassVar[type[BaseModel]] = MuehleZustand

    def neu(self, beginner: int, zufall: random.Random) -> MuehleZustand:
        return MuehleZustand(
            steine=[0] * len(PUNKTE), dran=beginner, beginner=beginner, zu_setzen=[STEINE] * 2
        )

    def ergebnis(self, zustand: MuehleZustand) -> Ergebnis | None:
        for sitz in (1, 2):
            if _anzahl(zustand.steine, sitz) + zustand.zu_setzen[sitz - 1] < 3:
                return Ergebnis(gewinner=gegner(sitz), grund="Nur noch zwei Steine")
        dran = zustand.dran
        if (
            not zustand.muss_schlagen
            and zustand.zu_setzen[dran - 1] == 0
            and not _zuege(zustand, dran)
        ):
            return Ergebnis(gewinner=gegner(dran), grund="Kein Zug mehr möglich")
        if zustand.ohne_muehle >= REMIS_NACH:
            return Ergebnis(gewinner=None, grund=f"{REMIS_NACH} Züge ohne Mühle")
        return None

    def am_zug(self, zustand: MuehleZustand) -> frozenset[int]:
        return frozenset() if self.ergebnis(zustand) else frozenset({zustand.dran})

    def ziehen(
        self, zustand: MuehleZustand, sitz: int, zug: Mapping[str, Any], zufall: random.Random
    ) -> MuehleZustand:
        z = lies_zug(_ZUG, zug)
        pruefe_dran(self, zustand, sitz)
        neu = zustand.model_copy(deep=True)
        if isinstance(z, Schlagen):
            return self._schlage(neu, sitz, z.feld)
        if neu.muss_schlagen:
            raise Regelverstoss("Du hast eine Mühle. Erst einen Stein nehmen.")
        if isinstance(z, Setzen):
            if neu.zu_setzen[sitz - 1] == 0:
                raise Regelverstoss("Alle Steine sind gesetzt, jetzt wird gezogen.")
            if neu.steine[z.nach] != 0:
                raise Regelverstoss("Dieser Punkt ist besetzt.")
            neu.zu_setzen[sitz - 1] -= 1
            neu.steine[z.nach] = sitz
            neu.letzter = [z.nach]
        else:
            if neu.zu_setzen[sitz - 1] > 0:
                raise Regelverstoss("Erst alle Steine setzen, dann ziehen.")
            if neu.steine[z.von] != sitz:
                raise Regelverstoss("Das ist nicht dein Stein.")
            erlaubt = {n for zz in _zuege(neu, sitz) if zz.von == z.von for n in zz.nach}
            if z.nach not in erlaubt:
                raise Regelverstoss("Dieser Zug ist nicht erlaubt.")
            neu.steine[z.von] = 0
            neu.steine[z.nach] = sitz
            neu.letzter = [z.von, z.nach]
        neu.geschlagen = None
        muehle = _in_muehle(neu.steine, z.nach)
        if muehle is not None and _anzahl(neu.steine, gegner(sitz)) > 0:
            neu.muehle = muehle
            neu.muss_schlagen = True
            neu.ohne_muehle = 0
            return neu
        neu.muehle = []
        if neu.zu_setzen == [0, 0]:
            neu.ohne_muehle += 1
        neu.dran = gegner(sitz)
        return neu

    def _schlage(self, neu: MuehleZustand, sitz: int, feld: int) -> MuehleZustand:
        if not neu.muss_schlagen:
            raise Regelverstoss("Es gibt gerade nichts zu nehmen.")
        if neu.steine[feld] != gegner(sitz):
            raise Regelverstoss("Dort steht kein Stein des anderen.")
        if feld not in _nehmbar(neu.steine, sitz):
            raise Regelverstoss("Steine in einer Mühle sind geschützt.")
        neu.steine[feld] = 0
        neu.geschlagen = feld
        neu.muss_schlagen = False
        neu.dran = gegner(sitz)
        return neu

    def sicht(self, zustand: MuehleZustand, sitz: int | None) -> MuehleSicht:
        vorbei = self.ergebnis(zustand) is not None
        dran = None if vorbei else zustand.dran
        aktion: Literal["setzen", "ziehen", "schlagen"] | None = None
        ziele: list[int] = []
        zuege: list[MuehleZiele] = []
        if sitz is not None and sitz == dran:
            if zustand.muss_schlagen:
                aktion, ziele = "schlagen", _nehmbar(zustand.steine, sitz)
            elif zustand.zu_setzen[sitz - 1] > 0:
                aktion = "setzen"
                ziele = [i for i, s in enumerate(zustand.steine) if s == 0]
            else:
                aktion, zuege = "ziehen", _zuege(zustand, sitz)
        return MuehleSicht(
            orte=list(PUNKTE),
            namen=list(NAMEN),
            steine=zustand.steine,
            dran=dran,
            aktion=aktion,
            ziele=ziele,
            zuege=zuege,
            zu_setzen=zustand.zu_setzen,
            auf_dem_brett=[_anzahl(zustand.steine, 1), _anzahl(zustand.steine, 2)],
            springen=[_springt(zustand, 1), _springt(zustand, 2)],
            muss_schlagen=zustand.muss_schlagen,
            letzter=zustand.letzter,
            geschlagen=zustand.geschlagen,
            muehle=zustand.muehle,
        )


MUEHLE = Muehle()
