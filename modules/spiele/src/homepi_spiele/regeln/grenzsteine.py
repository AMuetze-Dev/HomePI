"""Grenzsteine - neun Steine, an jedem drei Karten je Seite.

54 Karten: sechs Farben, je 1 bis 9. Jeder hält sechs. Wer dran ist, legt
eine Karte auf seine Seite eines Steins (höchstens drei je Seite) und zieht
nach. Liegen auf beiden Seiten drei, gewinnt die stärkere Reihe den Stein:

    Farbfolge > Drilling > Farbe > Folge > Summe

Bei gleicher Art zählt die höhere Summe, bei Gleichstand gewinnt, wer zuerst
drei Karten liegen hatte. Wer früher **beweisen** kann, dass die andere Seite
mit keiner noch freien Karte mehr gewinnt, beansprucht den Stein gleich.

Gewonnen hat, wer fünf Steine hat - oder drei nebeneinander.
"""

from __future__ import annotations

import itertools
import random
from collections.abc import Mapping
from typing import Any, ClassVar, Literal

from pydantic import BaseModel, Field, TypeAdapter

from . import Ergebnis, Regelverstoss, Spiel, gegner, lies_zug, pruefe_dran

FARBEN = ("rot", "orange", "gelb", "gruen", "blau", "lila")
FARBNAME = {
    "rot": "Rot",
    "orange": "Orange",
    "gelb": "Gelb",
    "gruen": "Grün",
    "blau": "Blau",
    "lila": "Lila",
}
STEINE = 9
HAND = 6
SEITE = 3
SIEG_STEINE = 5
SIEG_REIHE = 3
ARTEN = {5: "Farbfolge", 4: "Drilling", 3: "Farbe", 2: "Folge", 1: "Summe"}


def farbe(karte: str) -> str:
    return karte.split("-")[0]


def zahl(karte: str) -> int:
    return int(karte.split("-")[1])


def name(karte: str) -> str:
    return f"{FARBNAME.get(farbe(karte), farbe(karte))} {zahl(karte)}"


def staerke(karten: list[str]) -> tuple[int, int]:
    """(Art, Summe) - je größer, desto stärker."""
    zahlen = sorted(zahl(k) for k in karten)
    summe = sum(zahlen)
    gleiche_farbe = len({farbe(k) for k in karten}) == 1
    folge = all(b - a == 1 for a, b in itertools.pairwise(zahlen))
    if gleiche_farbe and folge:
        return (5, summe)
    if len(set(zahlen)) == 1:
        return (4, summe)
    if gleiche_farbe:
        return (3, summe)
    if folge:
        return (2, summe)
    return (1, summe)


class Stein(BaseModel):
    seiten: list[list[str]] = [[], []]
    besitzer: int | None = None
    #: Wer zuerst drei Karten liegen hatte - entscheidet den Gleichstand.
    zuerst_voll: int | None = None


class GrenzZustand(BaseModel):
    stapel: list[str]
    haende: list[list[str]]
    steine: list[Stein]
    dran: int
    beginner: int
    letztes: tuple[int, str] | None = None


class LegenZug(BaseModel):
    art: Literal["legen"]
    karte: str
    stein: int = Field(ge=0, lt=STEINE)


class AnspruchZug(BaseModel):
    art: Literal["anspruch"]
    stein: int = Field(ge=0, lt=STEINE)


_ZUG: TypeAdapter[LegenZug | AnspruchZug] = TypeAdapter(LegenZug | AnspruchZug)


class GrenzSicht(BaseModel):
    spiel: Literal["grenzsteine"] = "grenzsteine"
    hand: list[str] | None
    karten: list[int]
    steine: list[Stein]
    #: Je Stein, ob der Platz, dem die Sicht gehört, ihn jetzt beanspruchen kann.
    beweisbar: list[bool]
    stapel: int
    dran: int | None
    letztes: tuple[int, str] | None


def _kann_legen(z: GrenzZustand, sitz: int) -> bool:
    return bool(z.haende[sitz - 1]) and any(
        s.besitzer is None and len(s.seiten[sitz - 1]) < SEITE for s in z.steine
    )


def _entscheide(stein: Stein) -> None:
    a, b = stein.seiten
    if len(a) < SEITE or len(b) < SEITE or stein.besitzer is not None:
        return
    sa, sb = staerke(a), staerke(b)
    if sa != sb:
        stein.besitzer = 1 if sa > sb else 2
    else:
        stein.besitzer = stein.zuerst_voll or 1


def _beweisbar(z: GrenzZustand, nummer: int, sitz: int) -> bool:
    stein = z.steine[nummer]
    meine = stein.seiten[sitz - 1]
    andere = stein.seiten[gegner(sitz) - 1]
    if stein.besitzer is not None or len(meine) < SEITE:
        return False
    if len(andere) == SEITE:
        return True
    auf_dem_brett = {k for s in z.steine for seite in s.seiten for k in seite}
    alle = {f"{f}-{n}" for f in FARBEN for n in range(1, 10)}
    frei = sorted(alle - auf_dem_brett)
    ziel = staerke(meine)
    if ziel >= (5, 24):
        return True  # Farbfolge 7-8-9: stärker geht es nicht
    # Der andere ist später fertig: Gleichstand gewinnt der Beanspruchende.
    for rest in itertools.combinations(frei, SEITE - len(andere)):
        if staerke([*andere, *rest]) > ziel:
            return False
    return True


def _sieger(z: GrenzZustand) -> int | None:
    for sitz in (1, 2):
        eigene = [s.besitzer == sitz for s in z.steine]
        if sum(eigene) >= SIEG_STEINE:
            return sitz
        for i in range(STEINE - SIEG_REIHE + 1):
            if all(eigene[i : i + SIEG_REIHE]):
                return sitz
    return None


class Grenzsteine(Spiel[GrenzZustand]):
    kennung: ClassVar[str] = "grenzsteine"
    titel: ClassVar[str] = "Grenzsteine"
    familie = "karten"
    beschreibung: ClassVar[str] = "An neun Steinen je drei Karten - die bessere Reihe gewinnt."
    ziel: ClassVar[str] = "Fünf Steine gewinnen - oder drei nebeneinander."
    ablauf: ClassVar[tuple[str, ...]] = (
        "Leg eine Karte auf deine Seite eines Steins, höchstens drei je Seite. Dann ziehst du.",
        "Liegen beide Seiten voll, gewinnt die stärkere Reihe den Stein.",
        "Stärke: Farbfolge, Drilling, Farbe, Folge, Summe. Gleichstand: wer zuerst voll war.",
        "Kannst du beweisen, dass der andere nicht mehr gewinnt, beanspruchst du den Stein sofort.",
    )
    zustand_typ: ClassVar[type[BaseModel]] = GrenzZustand

    def neu(self, beginner: int, zufall: random.Random) -> GrenzZustand:
        karten = [f"{f}-{n}" for f in FARBEN for n in range(1, 10)]
        zufall.shuffle(karten)
        return GrenzZustand(
            stapel=karten[2 * HAND :],
            haende=[karten[:HAND], karten[HAND : 2 * HAND]],
            steine=[Stein(seiten=[[], []]) for _ in range(STEINE)],
            dran=beginner,
            beginner=beginner,
        )

    def ergebnis(self, zustand: GrenzZustand) -> Ergebnis | None:
        sieger = _sieger(zustand)
        if sieger is not None:
            n = sum(1 for s in zustand.steine if s.besitzer == sieger)
            return Ergebnis(gewinner=sieger, grund=f"{n} Steine gewonnen")
        if _kann_legen(zustand, 1) or _kann_legen(zustand, 2):
            return None
        a = sum(1 for s in zustand.steine if s.besitzer == 1)
        b = sum(1 for s in zustand.steine if s.besitzer == 2)
        satz = f"Nichts geht mehr - {a} zu {b} Steinen"
        return Ergebnis(gewinner=None if a == b else (1 if a > b else 2), grund=satz)

    def am_zug(self, zustand: GrenzZustand) -> frozenset[int]:
        return frozenset() if self.ergebnis(zustand) else frozenset({zustand.dran})

    def ziehen(
        self, zustand: GrenzZustand, sitz: int, zug: Mapping[str, Any], zufall: random.Random
    ) -> GrenzZustand:
        gelesen = lies_zug(_ZUG, zug)
        pruefe_dran(self, zustand, sitz)
        z = zustand.model_copy(deep=True)
        stein = z.steine[gelesen.stein]
        if stein.besitzer is not None:
            raise Regelverstoss("Dieser Stein ist schon vergeben.")
        if isinstance(gelesen, AnspruchZug):
            if len(stein.seiten[sitz - 1]) < SEITE:
                raise Regelverstoss("Beanspruchen geht erst mit drei Karten auf deiner Seite.")
            if not _beweisbar(z, gelesen.stein, sitz):
                raise Regelverstoss(
                    "Das lässt sich noch nicht beweisen - der andere kann den Stein noch holen."
                )
            stein.besitzer = sitz
            z.letztes = (sitz, f"beansprucht Stein {gelesen.stein + 1}")
            return z
        hand = z.haende[sitz - 1]
        if gelesen.karte not in hand:
            raise Regelverstoss("Diese Karte hast du nicht auf der Hand.")
        seite = stein.seiten[sitz - 1]
        if len(seite) >= SEITE:
            raise Regelverstoss("Auf deiner Seite dieses Steins ist es schon voll.")
        hand.remove(gelesen.karte)
        seite.append(gelesen.karte)
        if len(seite) == SEITE and stein.zuerst_voll is None:
            stein.zuerst_voll = sitz
        _entscheide(stein)
        if z.stapel:
            hand.append(z.stapel.pop())
        z.letztes = (sitz, f"legt {name(gelesen.karte)} an Stein {gelesen.stein + 1}")
        # Wer nicht legen kann, wird übersprungen.
        if _kann_legen(z, gegner(sitz)) or not _kann_legen(z, sitz):
            z.dran = gegner(sitz)
        return z

    def sicht(self, zustand: GrenzZustand, sitz: int | None) -> GrenzSicht:
        vorbei = self.ergebnis(zustand) is not None
        return GrenzSicht(
            hand=sorted(zustand.haende[sitz - 1], key=lambda k: (FARBEN.index(farbe(k)), zahl(k)))
            if sitz
            else None,
            karten=[len(h) for h in zustand.haende],
            steine=zustand.steine,
            beweisbar=[
                bool(sitz) and not vorbei and _beweisbar(zustand, i, sitz or 1)
                for i in range(STEINE)
            ],
            stapel=len(zustand.stapel),
            dran=None if vorbei else zustand.dran,
            letztes=zustand.letztes,
        )


GRENZE = Grenzsteine()
