"""Go auf 9 x 9.

Wer anfängt, spielt Schwarz. Abwechselnd setzt jeder einen Stein auf einen
freien Schnittpunkt. Zusammenhängende Steine einer Farbe sind eine Kette;
ihre freien Nachbarpunkte sind ihre Freiheiten. Hat eine Kette keine mehr,
wird sie geschlagen und verschwindet.

- Ein Zug, nach dem die eigene Kette keine Freiheit hat, ist verboten -
  außer er schlägt dabei etwas.
- **Ko:** Die Stellung von vor dem letzten Zug des anderen darf nicht sofort
  wiederkehren.
- Wer nichts Sinnvolles mehr setzen kann, passt. Zweimal hintereinander
  gepasst, ist die Partie vorbei.

Gezählt wird Fläche: eigene Steine plus leere Gebiete, die nur an eigene
Steine grenzen. Weiß bekommt 7,5 Punkte Ausgleich (Komi), so gibt es kein
Unentschieden. Tote Steine werden nicht markiert - wer sie nicht schlägt,
lässt sie leben. Bei Flächenwertung kostet das Ausspielen nichts.

Feld ``y * 9 + x``; Zeile 0 ist oben.
"""

from __future__ import annotations

import random
from collections.abc import Mapping
from typing import Any, ClassVar, Literal

from pydantic import BaseModel, Field, TypeAdapter

from . import Ergebnis, Regelverstoss, Spiel, gegner, lies_zug, pruefe_dran

GROESSE = 9
KOMI = 7.5


def _nachbarn(feld: int) -> list[int]:
    x, y = feld % GROESSE, feld // GROESSE
    rund = ((x - 1, y), (x + 1, y), (x, y - 1), (x, y + 1))
    return [b * GROESSE + a for a, b in rund if 0 <= a < GROESSE and 0 <= b < GROESSE]


def _kette(brett: list[int], feld: int) -> tuple[set[int], set[int]]:
    """Die Kette um ``feld`` und ihre Freiheiten."""
    farbe = brett[feld]
    kette, freiheiten, offen = {feld}, set(), [feld]
    while offen:
        for n in _nachbarn(offen.pop()):
            if brett[n] == 0:
                freiheiten.add(n)
            elif brett[n] == farbe and n not in kette:
                kette.add(n)
                offen.append(n)
    return kette, freiheiten


def wertung(brett: list[int]) -> tuple[list[int], list[int]]:
    """Wem jeder leere Punkt gehört (0 heißt niemandem) und die Fläche je Platz -
    ohne Komi."""
    gebiet = list(brett)
    gesehen: set[int] = set()
    for feld in range(GROESSE * GROESSE):
        if brett[feld] or feld in gesehen:
            continue
        region, raender, offen = {feld}, set(), [feld]
        while offen:
            for n in _nachbarn(offen.pop()):
                if brett[n]:
                    raender.add(brett[n])
                elif n not in region:
                    region.add(n)
                    offen.append(n)
        gesehen |= region
        besitzer = raender.pop() if len(raender) == 1 else 0
        for r in region:
            gebiet[r] = besitzer
    return gebiet, [gebiet.count(1), gebiet.count(2)]


def _zahl(wert: float) -> str:
    return f"{wert:g}".replace(".", ",")


class GoZustand(BaseModel):
    brett: list[int]
    dran: int
    #: Wer Schwarz spielt.
    beginner: int
    #: Die Stellung vor dem letzten Zug - für die Ko-Regel.
    vorher: list[int] | None = None
    letzter: int | None = None
    #: Wie oft zuletzt hintereinander gepasst wurde.
    gepasst: int = 0
    gefangen: list[int] = Field(default_factory=lambda: [0, 0])


class SetzenZug(BaseModel):
    art: Literal["setzen"]
    feld: int = Field(ge=0, lt=GROESSE * GROESSE)


class PassenZug(BaseModel):
    art: Literal["passen"]


_ZUG: TypeAdapter[SetzenZug | PassenZug] = TypeAdapter(SetzenZug | PassenZug)


class GoSicht(BaseModel):
    spiel: Literal["go"] = "go"
    groesse: int = GROESSE
    komi: float = KOMI
    brett: list[int]
    #: Welcher Platz Schwarz spielt.
    schwarz: int
    dran: int | None
    letzter: int | None
    gepasst: int
    gefangen: list[int]
    #: Erst am Ende: wem jeder Punkt gehört, und die Fläche mit Komi.
    gebiet: list[int] | None
    punkte: list[float] | None


def _punkte(z: GoZustand) -> list[float]:
    _, flaeche = wertung(z.brett)
    weiss = gegner(z.beginner)
    return [flaeche[i] + (KOMI if i + 1 == weiss else 0) for i in (0, 1)]


class Go(Spiel[GoZustand]):
    kennung: ClassVar[str] = "go"
    titel: ClassVar[str] = "Go"
    familie = "brett"
    beschreibung: ClassVar[str] = "Steine setzen, Gebiet umschließen, Ketten fangen."
    ziel: ClassVar[str] = "Am Ende mehr Fläche haben: eigene Steine und umschlossenes Gebiet."
    ablauf: ClassVar[tuple[str, ...]] = (
        "Schwarz beginnt. Abwechselnd setzt jeder einen Stein auf einen freien Schnittpunkt.",
        (
            "Hat eine Kette keinen freien Nachbarpunkt mehr, wird sie geschlagen. Sich selbst"
            " ohne Freiheit hinzustellen ist verboten - außer man schlägt dabei."
        ),
        "Ko: Ein einzelner Stein darf nicht sofort zurückgeschlagen werden - erst woanders setzen.",
        (
            "Zweimal hintereinander gepasst, ist Schluss. Vorher alle toten Steine schlagen:"
            " Was auf dem Brett steht, zählt als lebendig."
        ),
        "Weiß bekommt 7,5 Punkte Ausgleich, weil Schwarz anfängt.",
    )
    zustand_typ: ClassVar[type[BaseModel]] = GoZustand

    def neu(self, beginner: int, zufall: random.Random) -> GoZustand:
        return GoZustand(brett=[0] * (GROESSE * GROESSE), dran=beginner, beginner=beginner)

    def ergebnis(self, zustand: GoZustand) -> Ergebnis | None:
        if zustand.gepasst < 2:
            return None
        a, b = _punkte(zustand)
        grund = f"{_zahl(max(a, b))} zu {_zahl(min(a, b))}"
        return Ergebnis(gewinner=1 if a > b else 2, grund=grund)

    def am_zug(self, zustand: GoZustand) -> frozenset[int]:
        return frozenset() if zustand.gepasst >= 2 else frozenset({zustand.dran})

    def ziehen(
        self, zustand: GoZustand, sitz: int, zug: Mapping[str, Any], zufall: random.Random
    ) -> GoZustand:
        gelesen = lies_zug(_ZUG, zug)
        pruefe_dran(self, zustand, sitz)
        z = zustand.model_copy(deep=True)
        if isinstance(gelesen, PassenZug):
            z.gepasst += 1
            z.letzter = None
            z.vorher = None
            z.dran = gegner(sitz)
            return z
        feld = gelesen.feld
        if z.brett[feld]:
            raise Regelverstoss("Dort liegt schon ein Stein.")
        neu = list(z.brett)
        neu[feld] = sitz
        geschlagen = 0
        for n in _nachbarn(feld):
            if neu[n] == gegner(sitz):
                kette, freiheiten = _kette(neu, n)
                if not freiheiten:
                    for k in kette:
                        neu[k] = 0
                    geschlagen += len(kette)
        if not _kette(neu, feld)[1]:
            raise Regelverstoss("Dort hätte dein Stein keine Freiheit.")
        if neu == z.vorher:
            raise Regelverstoss("Ko - erst woanders setzen, dann darfst du zurückschlagen.")
        z.vorher = z.brett
        z.brett = neu
        z.gefangen[sitz - 1] += geschlagen
        z.letzter = feld
        z.gepasst = 0
        z.dran = gegner(sitz)
        return z

    def sicht(self, zustand: GoZustand, sitz: int | None) -> GoSicht:
        vorbei = zustand.gepasst >= 2
        return GoSicht(
            brett=zustand.brett,
            schwarz=zustand.beginner,
            dran=None if vorbei else zustand.dran,
            letzter=zustand.letzter,
            gepasst=zustand.gepasst,
            gefangen=zustand.gefangen,
            gebiet=wertung(zustand.brett)[0] if vorbei else None,
            punkte=_punkte(zustand) if vorbei else None,
        )


GO = Go()
