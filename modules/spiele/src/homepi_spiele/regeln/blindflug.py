"""Blindflug - gemeinsam, und jeder hält seine Karten verkehrt herum.

50 Karten in fünf Farben, je dreimal die Eins, zweimal Zwei bis Vier und
einmal die Fünf. Jeder hat fünf Karten - und sieht nur die des anderen.
Zusammen legt ihr fünf Reihen, jede von Eins aufwärts bis Fünf.

Wer dran ist, tut genau eins:

- **Hinweis** (kostet eine Marke): dem anderen eine Farbe oder eine Zahl
  nennen - gezeigt werden alle seine Karten, die passen.
- **Ablegen** (bringt eine Marke): eine eigene Karte weg, eine neue ziehen.
- **Ausspielen:** Passt die Karte als nächste in ihre Reihe, liegt sie.
  Sonst gibt es einen Blitz. Drei Blitze, und der Flug ist vorbei.

Ist der Stapel leer, hat jeder noch einen Zug. Punkte: die höchste Karte
jeder Reihe, höchstens 25.

Die Karten heißen ``k1`` bis ``k50`` in der Reihenfolge, in der sie aus dem
gemischten Stapel kommen - eine Id verrät nichts über ihren Wert. Was eine
Id ist, steht in ``karten``; das verlässt den Server nur für die Hand des
anderen.
"""

from __future__ import annotations

import random
from collections.abc import Mapping
from typing import Any, ClassVar, Literal

from pydantic import BaseModel, TypeAdapter

from . import Ergebnis, Regelverstoss, Spiel, gegner, lies_zug, pruefe_dran

FARBEN = ("rot", "gelb", "gruen", "blau", "weiss")
FARBNAME = {"rot": "Rot", "gelb": "Gelb", "gruen": "Grün", "blau": "Blau", "weiss": "Weiß"}
ANZAHL = {1: 3, 2: 2, 3: 2, 4: 2, 5: 1}
HAND = 5
HINWEISE = 8
BLITZE = 3
HOECHSTE = 5 * len(FARBEN)

Farbe = Literal["rot", "gelb", "gruen", "blau", "weiss"]


def _farbe(wert: str) -> str:
    return wert.split("-")[0]


def _zahl(wert: str) -> int:
    return int(wert.split("-")[1])


class Wissen(BaseModel):
    """Was der Halter über eine Karte weiß - aus den Hinweisen."""

    farbe: str | None = None
    zahl: int | None = None
    nicht_farben: list[str] = []
    nicht_zahlen: list[int] = []


class FlugZustand(BaseModel):
    #: Id -> Wert ("rot-3"). Alle 50 Karten.
    karten: dict[str, str]
    stapel: list[str]
    haende: list[list[str]]
    wissen: dict[str, Wissen]
    reihen: dict[str, int]
    ablage: list[str] = []
    hinweise: int = HINWEISE
    blitze: int = 0
    dran: int
    beginner: int
    #: Ab dem leeren Stapel: so viele Züge bleiben noch.
    rest_zuege: int | None = None
    #: Die Karten, die der letzte Hinweis gezeigt hat.
    markiert: list[str] = []
    aufgeloest: bool = False
    letztes: tuple[int, str] | None = None


class HinweisZug(BaseModel):
    art: Literal["hinweis"]
    farbe: Farbe | None = None
    zahl: Literal[1, 2, 3, 4, 5] | None = None


class AblegenZug(BaseModel):
    art: Literal["ablegen"]
    karte: str


class AusspielenZug(BaseModel):
    art: Literal["ausspielen"]
    karte: str


_ZUG: TypeAdapter[HinweisZug | AblegenZug | AusspielenZug] = TypeAdapter(
    HinweisZug | AblegenZug | AusspielenZug
)


class Handkarte(BaseModel):
    id: str
    #: Der Wert - nur für die Hand des anderen und nach dem Ende.
    karte: str | None
    wissen: Wissen
    markiert: bool


class FlugSicht(BaseModel):
    spiel: Literal["blindflug"] = "blindflug"
    #: Die eigene Hand - ohne Werte. Die Tafel bekommt Hand 1.
    eigene: list[Handkarte]
    #: Die Hand des anderen - mit Werten. Die Tafel bekommt Hand 2 ohne Werte.
    partner: list[Handkarte]
    reihen: dict[str, int]
    ablage: list[str]
    hinweise: int
    blitze: int
    stapel: int
    dran: int | None
    rest_zuege: int | None
    punkte: int
    letztes: tuple[int, str] | None


def _punkte(z: FlugZustand) -> int:
    return sum(z.reihen.values())


class Blindflug(Spiel[FlugZustand]):
    kennung: ClassVar[str] = "blindflug"
    titel: ClassVar[str] = "Blindflug"
    familie = "karten"
    modus = "gemeinsam"
    beschreibung: ClassVar[str] = (
        "Du siehst nur die Karten des anderen. Zusammen fünf Reihen legen."
    )
    ziel: ClassVar[str] = "Zusammen fünf Farbreihen von Eins bis Fünf legen - bis zu 25 Punkte."
    ablauf: ClassVar[tuple[str, ...]] = (
        "Deine eigenen Karten siehst du nicht - nur die des anderen.",
        "Hinweis (kostet eine Marke): Nenn ihm eine Farbe oder eine Zahl. Er sieht, welche passen.",
        "Ablegen (bringt eine Marke): Eine eigene Karte weg, eine neue ziehen.",
        "Ausspielen: Passt die Karte als nächste in ihre Reihe, liegt sie. Sonst blitzt es.",
        "Drei Blitze beenden den Flug. Ist der Stapel leer, hat jeder noch einen Zug.",
    )
    zustand_typ: ClassVar[type[BaseModel]] = FlugZustand

    def neu(self, beginner: int, zufall: random.Random) -> FlugZustand:
        werte = [f"{f}-{z}" for f in FARBEN for z, n in ANZAHL.items() for _ in range(n)]
        zufall.shuffle(werte)
        karten = {f"k{i}": w for i, w in enumerate(werte, start=1)}
        ids = list(karten)
        haende = [ids[:HAND], ids[HAND : 2 * HAND]]
        stapel = list(reversed(ids[2 * HAND :]))
        return FlugZustand(
            karten=karten,
            stapel=stapel,
            haende=haende,
            wissen={i: Wissen() for i in ids},
            reihen={f: 0 for f in FARBEN},
            dran=beginner,
            beginner=beginner,
        )

    def ergebnis(self, zustand: FlugZustand) -> Ergebnis | None:
        punkte = _punkte(zustand)
        if zustand.aufgeloest:
            return Ergebnis(
                gewinner=None,
                grund=f"Aufgegeben bei {punkte} Punkten",
                gemeinsam=True,
                geschafft=False,
            )
        if zustand.blitze >= BLITZE:
            return Ergebnis(
                gewinner=None, grund="Drei Blitze - abgestürzt", gemeinsam=True, geschafft=False
            )
        if punkte == HOECHSTE:
            return Ergebnis(
                gewinner=None,
                grund="25 von 25 Punkten - Volltreffer",
                gemeinsam=True,
                geschafft=True,
            )
        if zustand.rest_zuege == 0:
            return Ergebnis(
                gewinner=None,
                grund=f"Gelandet mit {punkte} von {HOECHSTE} Punkten",
                gemeinsam=True,
                geschafft=True,
            )
        return None

    def am_zug(self, zustand: FlugZustand) -> frozenset[int]:
        return frozenset() if self.ergebnis(zustand) else frozenset({zustand.dran})

    def aufloesen(self, zustand: FlugZustand) -> FlugZustand:
        return zustand.model_copy(update={"aufgeloest": True})

    def ziehen(
        self, zustand: FlugZustand, sitz: int, zug: Mapping[str, Any], zufall: random.Random
    ) -> FlugZustand:
        gelesen = lies_zug(_ZUG, zug)
        pruefe_dran(self, zustand, sitz)
        z = zustand.model_copy(deep=True)
        if isinstance(gelesen, HinweisZug):
            self._hinweis(z, sitz, gelesen)
        else:
            hand = z.haende[sitz - 1]
            if gelesen.karte not in hand:
                raise Regelverstoss("Diese Karte ist nicht in deiner Hand.")
            if isinstance(gelesen, AblegenZug):
                if z.hinweise >= HINWEISE:
                    raise Regelverstoss("Alle Hinweise sind noch da - Ablegen bringt jetzt nichts.")
                hand.remove(gelesen.karte)
                z.ablage.append(gelesen.karte)
                z.hinweise += 1
                z.letztes = (sitz, f"legt {self._name(z, gelesen.karte)} ab")
            else:
                self._ausspielen(z, sitz, gelesen.karte)
            if z.rest_zuege is None and z.stapel:
                hand.append(z.stapel.pop())
                if not z.stapel:
                    # Der letzte Zug vor dem Ende zählt: Jeder hat noch einen.
                    z.rest_zuege = 3
        z.markiert = z.markiert if isinstance(gelesen, HinweisZug) else []
        if z.rest_zuege is not None:
            z.rest_zuege -= 1
        z.dran = gegner(sitz)
        return z

    @staticmethod
    def _name(z: FlugZustand, karte: str) -> str:
        wert = z.karten[karte]
        return f"{FARBNAME[_farbe(wert)]} {_zahl(wert)}"

    def _hinweis(self, z: FlugZustand, sitz: int, zug: HinweisZug) -> None:
        if (zug.farbe is None) == (zug.zahl is None):
            raise Regelverstoss("Ein Hinweis nennt eine Farbe oder eine Zahl - genau eins davon.")
        if z.hinweise <= 0:
            raise Regelverstoss("Keine Hinweise mehr übrig - erst ablegen oder ausspielen.")
        partner = z.haende[gegner(sitz) - 1]
        treffer = [
            i
            for i in partner
            if (zug.farbe is not None and _farbe(z.karten[i]) == zug.farbe)
            or (zug.zahl is not None and _zahl(z.karten[i]) == zug.zahl)
        ]
        if not treffer:
            raise Regelverstoss("Der andere hat keine solche Karte - das wäre kein Hinweis.")
        for i in partner:
            w = z.wissen[i]
            if zug.farbe is not None:
                if i in treffer:
                    w.farbe = zug.farbe
                elif zug.farbe not in w.nicht_farben:
                    w.nicht_farben.append(zug.farbe)
            elif zug.zahl is not None:
                if i in treffer:
                    w.zahl = zug.zahl
                elif zug.zahl not in w.nicht_zahlen:
                    w.nicht_zahlen.append(zug.zahl)
        z.hinweise -= 1
        z.markiert = treffer
        genannt = FARBNAME[zug.farbe] if zug.farbe else f"die {zug.zahl}"
        anzahl = "eine Karte" if len(treffer) == 1 else f"{len(treffer)} Karten"
        z.letztes = (sitz, f"zeigt {anzahl}: {genannt}")

    def _ausspielen(self, z: FlugZustand, sitz: int, karte: str) -> None:
        hand = z.haende[sitz - 1]
        hand.remove(karte)
        wert = z.karten[karte]
        farbe, zahl = _farbe(wert), _zahl(wert)
        if z.reihen[farbe] == zahl - 1:
            z.reihen[farbe] = zahl
            if zahl == 5 and z.hinweise < HINWEISE:
                z.hinweise += 1
            z.letztes = (sitz, f"spielt {self._name(z, karte)} aus - passt")
        else:
            z.blitze += 1
            z.ablage.append(karte)
            z.letztes = (sitz, f"spielt {self._name(z, karte)} aus - Blitz!")

    def sicht(self, zustand: FlugZustand, sitz: int | None) -> FlugSicht:
        vorbei = self.ergebnis(zustand) is not None
        markiert = set(zustand.markiert)

        def hand(ids: list[str], offen: bool) -> list[Handkarte]:
            return [
                Handkarte(
                    id=i,
                    karte=zustand.karten[i] if offen or vorbei else None,
                    wissen=zustand.wissen[i],
                    markiert=i in markiert,
                )
                for i in ids
            ]

        ich = sitz or 1
        return FlugSicht(
            eigene=hand(zustand.haende[ich - 1], offen=False),
            partner=hand(zustand.haende[gegner(ich) - 1], offen=sitz is not None),
            reihen=dict(zustand.reihen),
            ablage=[zustand.karten[i] for i in zustand.ablage],
            hinweise=zustand.hinweise,
            blitze=zustand.blitze,
            stapel=len(zustand.stapel),
            dran=None if vorbei else zustand.dran,
            rest_zuege=zustand.rest_zuege,
            punkte=_punkte(zustand),
            letztes=zustand.letztes,
        )


BLINDFLUG = Blindflug()
