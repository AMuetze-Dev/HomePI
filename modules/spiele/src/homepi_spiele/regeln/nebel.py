"""Nebelschlacht.

Ein Feld von 6 x 6. Jeder hat acht verdeckte Figuren: eine **Krone** und
sieben Kaempfer der Staerken 1, 1, 2, 2, 3, 4 und 5. Am Anfang stehen sie
zufaellig auf den beiden eigenen Reihen; vor dem Start darf jeder sie
umstellen, so oft er will, und meldet sich dann bereit.

Abwechselnd zieht man eine Figur ein Feld waagrecht oder senkrecht. Wer auf
eine gegnerische Figur zieht, greift an: Die staerkere bleibt, die
schwaechere faellt, bei gleicher Staerke fallen beide. Wer gekaempft hat, ist
enttarnt und bleibt es. Die Krone kaempft nicht - sie zieht nur.

Wer die Krone des anderen erbeutet, gewinnt. Wer nicht mehr ziehen kann,
verliert. Nach sechzig Zuegen ohne Kampf ist es unentschieden.

Feld ``y * 6 + x``; Zeile 0 ist oben, Platz 1 steht unten.
"""

from __future__ import annotations

import random
from collections.abc import Mapping
from typing import Any, ClassVar, Literal

from pydantic import BaseModel, TypeAdapter

from . import Ergebnis, Regelverstoss, Spiel, gegner, lies_zug, pruefe_dran

BREITE = 6
HOEHE = 6
KRONE = 0
AUFSTELLUNG = (KRONE, 1, 1, 2, 2, 3, 4, 5)
REMIS_NACH = 60


def _reihen(sitz: int) -> range:
    """Die Felder, auf denen ein Platz aufstellt."""
    return range(BREITE * (HOEHE - 2), BREITE * HOEHE) if sitz == 1 else range(0, BREITE * 2)


class Figur(BaseModel):
    feld: int
    sitz: int
    staerke: int
    enttarnt: bool = False


class Kampf(BaseModel):
    angreifer: int
    verteidiger: int
    #: Wer angegriffen hat (der Platz).
    sitz: int
    ausgang: Literal["angreifer", "verteidiger", "beide", "krone"]


class NebelZustand(BaseModel):
    figuren: list[Figur]
    bereit: list[bool]
    dran: int
    beginner: int
    letzter: list[int] | None = None
    kampf: Kampf | None = None
    ohne_kampf: int = 0


class Tauschen(BaseModel):
    art: Literal["tauschen"]
    a: int
    b: int


class Bereit(BaseModel):
    art: Literal["bereit"]


class Ziehen(BaseModel):
    art: Literal["zug"]
    von: int
    nach: int


_ZUG: TypeAdapter[Tauschen | Bereit | Ziehen] = TypeAdapter(Tauschen | Bereit | Ziehen)


class FigurSicht(BaseModel):
    feld: int
    sitz: int
    #: ``None``: verdeckt. 0 ist die Krone.
    staerke: int | None
    enttarnt: bool


class NebelZiele(BaseModel):
    von: int
    nach: list[int]


class NebelSicht(BaseModel):
    spiel: Literal["nebel"] = "nebel"
    breite: int = BREITE
    hoehe: int = HOEHE
    phase: Literal["aufstellen", "gefecht", "ende"]
    figuren: list[FigurSicht]
    bereit: list[bool]
    dran: int | None
    zuege: list[NebelZiele]
    #: Die Felder, auf denen dieser Platz aufstellen darf.
    reihen: list[int]
    letzter: list[int] | None
    kampf: Kampf | None
    #: Je Platz die gefallenen Figuren, als Staerken.
    gefallen: list[list[int]]


def _auf(figuren: list[Figur], feld: int) -> Figur | None:
    return next((fi for fi in figuren if fi.feld == feld), None)


def _nachbarn(feld: int) -> list[int]:
    x, y = feld % BREITE, feld // BREITE
    return [
        ny * BREITE + nx
        for nx, ny in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1))
        if 0 <= nx < BREITE and 0 <= ny < HOEHE
    ]


def _zuege(z: NebelZustand, sitz: int) -> dict[int, list[int]]:
    zuege: dict[int, list[int]] = {}
    for fi in z.figuren:
        if fi.sitz != sitz:
            continue
        ziele = []
        for n in _nachbarn(fi.feld):
            dort = _auf(z.figuren, n)
            if dort is None or (dort.sitz != sitz and fi.staerke != KRONE):
                ziele.append(n)
        if ziele:
            zuege[fi.feld] = ziele
    return zuege


def _phase(z: NebelZustand) -> Literal["aufstellen", "gefecht", "ende"]:
    if not all(z.bereit):
        return "aufstellen"
    return "gefecht"


class Nebelschlacht(Spiel[NebelZustand]):
    kennung: ClassVar[str] = "nebel"
    titel: ClassVar[str] = "Nebelschlacht"
    familie = "brett"
    beschreibung: ClassVar[str] = (
        "Verdeckte Figuren, nur die Stärke entscheidet. Erbeute die Krone."
    )
    ziel: ClassVar[str] = "Die Krone des anderen erobern."
    ablauf: ClassVar[tuple[str, ...]] = (
        (
            "Jeder hat acht verdeckte Figuren: eine Krone und Kämpfer der Stärken 1 bis "
            "5. Vor dem Start darfst du sie umstellen."
        ),
        "Abwechselnd zieht man eine Figur ein Feld waagrecht oder senkrecht.",
        (
            "Wer auf eine gegnerische Figur zieht, greift an: Die stärkere bleibt, bei "
            "Gleichstand fallen beide. Wer gekämpft hat, ist enttarnt."
        ),
        "Die Krone kämpft nicht. Wer nicht mehr ziehen kann, verliert.",
    )
    zustand_typ: ClassVar[type[BaseModel]] = NebelZustand

    def neu(self, beginner: int, zufall: random.Random) -> NebelZustand:
        figuren: list[Figur] = []
        for sitz in (1, 2):
            felder = zufall.sample(list(_reihen(sitz)), len(AUFSTELLUNG))
            figuren.extend(
                Figur(feld=fe, sitz=sitz, staerke=st)
                for fe, st in zip(felder, AUFSTELLUNG, strict=True)
            )
        return NebelZustand(
            figuren=figuren, bereit=[False, False], dran=beginner, beginner=beginner
        )

    def ergebnis(self, zustand: NebelZustand) -> Ergebnis | None:
        if _phase(zustand) == "aufstellen":
            return None
        for sitz in (1, 2):
            if not any(fi.sitz == sitz and fi.staerke == KRONE for fi in zustand.figuren):
                return Ergebnis(gewinner=gegner(sitz), grund="Die Krone ist erbeutet")
        if not _zuege(zustand, zustand.dran):
            return Ergebnis(gewinner=gegner(zustand.dran), grund="Kein Zug mehr möglich")
        if zustand.ohne_kampf >= REMIS_NACH:
            return Ergebnis(gewinner=None, grund=f"{REMIS_NACH} Züge ohne Kampf")
        return None

    def am_zug(self, zustand: NebelZustand) -> frozenset[int]:
        if _phase(zustand) == "aufstellen":
            return frozenset(p for p in (1, 2) if not zustand.bereit[p - 1])
        return frozenset() if self.ergebnis(zustand) else frozenset({zustand.dran})

    def ziehen(
        self, zustand: NebelZustand, sitz: int, zug: Mapping[str, Any], zufall: random.Random
    ) -> NebelZustand:
        z_ = lies_zug(_ZUG, zug)
        z = zustand.model_copy(deep=True)
        if isinstance(z_, Tauschen | Bereit):
            if _phase(z) != "aufstellen":
                raise Regelverstoss("Das Gefecht läuft schon.")
            if z.bereit[sitz - 1]:
                raise Regelverstoss("Du hast dich schon bereit gemeldet.")
            if isinstance(z_, Bereit):
                z.bereit[sitz - 1] = True
                return z
            if z_.a not in _reihen(sitz) or z_.b not in _reihen(sitz):
                raise Regelverstoss("Aufgestellt wird nur auf deinen eigenen Reihen.")
            a, b = _auf(z.figuren, z_.a), _auf(z.figuren, z_.b)
            if a is not None:
                a.feld = z_.b
            if b is not None:
                b.feld = z_.a
            return z
        pruefe_dran(self, zustand, sitz)
        if z_.nach not in _zuege(z, sitz).get(z_.von, []):
            figur = _auf(z.figuren, z_.von)
            ziel = _auf(z.figuren, z_.nach)
            if (
                figur is not None
                and figur.sitz == sitz
                and figur.staerke == KRONE
                and ziel is not None
                and ziel.sitz != sitz
                and z_.nach in _nachbarn(z_.von)
            ):
                raise Regelverstoss("Die Krone kämpft nicht.")
            raise Regelverstoss("Dieser Zug ist nicht erlaubt.")
        angreifer = _auf(z.figuren, z_.von)
        verteidiger = _auf(z.figuren, z_.nach)
        assert angreifer is not None
        z.letzter = [z_.von, z_.nach]
        z.kampf = None
        if verteidiger is None:
            angreifer.feld = z_.nach
            z.ohne_kampf += 1
        else:
            z.ohne_kampf = 0
            angreifer.enttarnt = verteidiger.enttarnt = True
            ausgang: Literal["angreifer", "verteidiger", "beide", "krone"]
            if verteidiger.staerke == KRONE:
                ausgang = "krone"
            elif angreifer.staerke > verteidiger.staerke:
                ausgang = "angreifer"
            elif angreifer.staerke < verteidiger.staerke:
                ausgang = "verteidiger"
            else:
                ausgang = "beide"
            z.kampf = Kampf(
                angreifer=angreifer.staerke,
                verteidiger=verteidiger.staerke,
                sitz=sitz,
                ausgang=ausgang,
            )
            if ausgang in ("angreifer", "krone", "beide"):
                z.figuren.remove(verteidiger)
            if ausgang in ("verteidiger", "beide"):
                z.figuren.remove(angreifer)
            else:
                angreifer.feld = z_.nach
        z.dran = gegner(sitz)
        return z

    def sicht(self, zustand: NebelZustand, sitz: int | None) -> NebelSicht:
        phase = _phase(zustand)
        vorbei = phase == "gefecht" and self.ergebnis(zustand) is not None
        if vorbei:
            phase = "ende"
        dran = zustand.dran if phase == "gefecht" else None
        aufstellung = list(AUFSTELLUNG)
        gefallen: list[list[int]] = []
        for p in (1, 2):
            rest = aufstellung.copy()
            for fi in zustand.figuren:
                if fi.sitz == p:
                    rest.remove(fi.staerke)
            gefallen.append(sorted(rest))
        return NebelSicht(
            phase=phase,
            figuren=[
                FigurSicht(
                    feld=fi.feld,
                    sitz=fi.sitz,
                    staerke=fi.staerke if fi.sitz == sitz or fi.enttarnt or vorbei else None,
                    enttarnt=fi.enttarnt,
                )
                for fi in sorted(zustand.figuren, key=lambda fi: fi.feld)
            ],
            bereit=zustand.bereit,
            dran=dran,
            zuege=[
                NebelZiele(von=von, nach=nach)
                for von, nach in _zuege(zustand, zustand.dran).items()
            ]
            if dran is not None and sitz == dran
            else [],
            reihen=list(_reihen(sitz)) if sitz is not None and phase == "aufstellen" else [],
            letzter=zustand.letzter,
            kampf=zustand.kampf,
            gefallen=gefallen,
        )


NEBEL = Nebelschlacht()
