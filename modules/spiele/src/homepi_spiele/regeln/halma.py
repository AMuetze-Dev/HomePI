"""Halma - Sternhalma zu zweit.

Das Brett ist ein sechszackiger Stern aus 121 Loechern. Jeder beginnt mit
zehn Steinen in seiner Zacke; die beiden Zacken liegen sich gegenueber. Wer
zuerst alle Steine in die gegenueberliegende Zacke gebracht hat, gewinnt.

Ein Zug ist **entweder** ein Schritt in ein freies Nachbarloch **oder** eine
Kette von Spruengen: ueber genau einen Stein - eigen oder fremd - in das
freie Loch direkt dahinter, so oft es geht. Uebersprungene Steine bleiben
stehen.

Zwei Zusatzregeln, wie sie bei Halma ueblich sind:

- Ein Stein, der im Ziel angekommen ist, verlaesst es nicht mehr.
- Ist das Ziel voll und steht mindestens ein eigener Stein darin, ist das ein
  Sieg - sonst koennte der andere gewinnen verhindern, indem er einen Stein
  im eigenen Lager stehen laesst.

Koordinaten: axial (q, r) mit s = -q - r. Der Stern ist die Vereinigung
zweier Dreiecke: alle Koordinaten >= -4 (Spitze nach unten zeigend in der
Darstellung, r waechst nach unten) oder alle <= 4. Spieler 1 sitzt unten
(r >= 5), Spieler 2 oben (r <= -5).

Nichts ist verdeckt: Handys und Tafel sehen dieselben Steine. Nur die
erlaubten Zuege bekommt allein, wer dran ist.
"""

from __future__ import annotations

import random
from collections import deque
from collections.abc import Mapping, Sequence
from typing import Any, ClassVar, Literal

from pydantic import BaseModel, Field, TypeAdapter

from . import Ergebnis, Regelverstoss, Spiel, gegner, lies_zug, pruefe_dran

GROESSE = 4
RICHTUNGEN = ((1, 0), (-1, 0), (0, 1), (0, -1), (1, -1), (-1, 1))


def _im_stern(q: int, r: int) -> bool:
    s = -q - r
    unten = q >= -GROESSE and r >= -GROESSE and s >= -GROESSE
    oben = q <= GROESSE and r <= GROESSE and s <= GROESSE
    return unten or oben


#: Alle Loecher, zeilenweise von oben nach unten, je Zeile von links.
FELDER: tuple[tuple[int, int], ...] = tuple(
    sorted(
        ((q, r) for r in range(-8, 9) for q in range(-8, 9) if _im_stern(q, r)),
        key=lambda p: (p[1], p[0]),
    )
)
_NUMMER: dict[tuple[int, int], int] = {p: i for i, p in enumerate(FELDER)}

#: Wessen Startlager ein Loch ist: 1 unten, 2 oben, sonst 0.
LAGER: tuple[int, ...] = tuple(1 if r > GROESSE else 2 if r < -GROESSE else 0 for _q, r in FELDER)

#: Wo jedes Loch auf dem Bildschirm liegt: [Spalte 0-24, Zeile 0-16].
ORTE: tuple[tuple[int, int], ...] = tuple((2 * q + r + 12, r + 8) for q, r in FELDER)


def feld(q: int, r: int) -> int:
    """Die Nummer des Lochs bei (q, r)."""
    return _NUMMER[(q, r)]


def _nachbar(i: int, richtung: tuple[int, int], weite: int = 1) -> int | None:
    q, r = FELDER[i]
    return _NUMMER.get((q + richtung[0] * weite, r + richtung[1] * weite))


def _wege(steine: Sequence[int], von: int) -> dict[int, list[int]]:
    """Jedes Loch, das der Stein auf ``von`` erreicht, mit dem Weg dorthin
    (Start und Ziel eingeschlossen)."""
    wege: dict[int, list[int]] = {}
    for richtung in RICHTUNGEN:
        n = _nachbar(von, richtung)
        if n is not None and steine[n] == 0:
            wege[n] = [von, n]
    # Spruenge: Breitensuche, das Startloch gilt dabei als frei.
    besucht = {von: [von]}
    offen = deque([von])
    while offen:
        hier = offen.popleft()
        for richtung in RICHTUNGEN:
            ueber = _nachbar(hier, richtung)
            dahinter = _nachbar(hier, richtung, 2)
            if ueber is None or dahinter is None or dahinter in besucht:
                continue
            if ueber == von or steine[ueber] == 0:
                continue
            if steine[dahinter] != 0 and dahinter != von:
                continue
            besucht[dahinter] = [*besucht[hier], dahinter]
            offen.append(dahinter)
    for ziel, weg in besucht.items():
        if ziel != von:
            wege.setdefault(ziel, weg)
    return wege


def _erlaubte_wege(steine: Sequence[int], von: int, sitz: int) -> dict[int, list[int]]:
    wege = _wege(steine, von)
    if LAGER[von] == gegner(sitz):
        wege = {ziel: weg for ziel, weg in wege.items() if LAGER[ziel] == gegner(sitz)}
    return wege


def ziele(steine: Sequence[int], von: int, sitz: int) -> list[int]:
    """Wohin der Stein auf ``von`` ziehen darf - sortiert."""
    return sorted(_erlaubte_wege(steine, von, sitz))


class HalmaZustand(BaseModel):
    #: Je Loch (Reihenfolge wie FELDER): 0 frei, sonst der Platz.
    steine: list[int]
    dran: int
    beginner: int
    #: Der Weg des letzten Zugs: Start, Sprungpunkte, Ziel.
    letzter: list[int] | None = None
    zuege: int = 0


class Zug(BaseModel):
    art: Literal["zug"]
    von: int = Field(ge=0, lt=len(FELDER))
    nach: int = Field(ge=0, lt=len(FELDER))


_ZUG: TypeAdapter[Zug] = TypeAdapter(Zug)


class HalmaZiele(BaseModel):
    von: int
    nach: list[int]


class HalmaSicht(BaseModel):
    spiel: Literal["halma"] = "halma"
    #: [Spalte, Zeile] je Loch; Spieler 1 sitzt unten.
    orte: list[tuple[int, int]]
    steine: list[int]
    #: Wessen Startlager ein Loch ist - das Ziel des anderen.
    lager: list[int]
    dran: int | None
    letzter: list[int] | None
    #: Nur fuer den, der dran ist: jeder bewegliche Stein mit seinen Zielen.
    zuege: list[HalmaZiele]
    #: Wie viele Steine jeder schon im Ziel hat.
    im_ziel: list[int]
    zugzahl: int


def _im_ziel(steine: Sequence[int], sitz: int) -> int:
    return sum(1 for i, s in enumerate(steine) if s == sitz and LAGER[i] == gegner(sitz))


def _gewonnen(steine: Sequence[int], sitz: int) -> bool:
    ziel = [i for i, lager in enumerate(LAGER) if lager == gegner(sitz)]
    return all(steine[i] != 0 for i in ziel) and any(steine[i] == sitz for i in ziel)


def _alle_zuege(steine: Sequence[int], sitz: int) -> list[HalmaZiele]:
    zuege = []
    for i, s in enumerate(steine):
        if s == sitz:
            nach = ziele(steine, i, sitz)
            if nach:
                zuege.append(HalmaZiele(von=i, nach=nach))
    return zuege


class Halma(Spiel[HalmaZustand]):
    kennung: ClassVar[str] = "halma"
    titel: ClassVar[str] = "Halma"
    familie = "brett"
    beschreibung: ClassVar[str] = "Mit Schritten und Sprungketten ins Lager gegenüber."
    ziel: ClassVar[str] = "Als Erster alle zehn Steine in die Zacke gegenüber bringen."
    ablauf: ClassVar[tuple[str, ...]] = (
        "Ein Zug ist entweder ein Schritt in ein freies Nachbarloch oder eine Kette von Sprüngen.",
        (
            "Gesprungen wird über genau einen Stein - eigen oder fremd - in das freie "
            "Loch dahinter. Übersprungene Steine bleiben stehen."
        ),
        (
            "Eine Sprungkette darf so lang sein, wie es geht. Tipp den Stein an und dann "
            "nacheinander die Löcher."
        ),
        "Wer im Ziel angekommen ist, bleibt dort.",
    )
    zustand_typ: ClassVar[type[BaseModel]] = HalmaZustand

    def neu(self, beginner: int, zufall: random.Random) -> HalmaZustand:
        return HalmaZustand(steine=list(LAGER), dran=beginner, beginner=beginner)

    def ergebnis(self, zustand: HalmaZustand) -> Ergebnis | None:
        # Wer zuletzt gezogen hat, kann zuerst gewonnen haben.
        for sitz in (gegner(zustand.dran), zustand.dran):
            if _gewonnen(zustand.steine, sitz):
                return Ergebnis(gewinner=sitz, grund="Alle Steine im Ziel")
        if not _alle_zuege(zustand.steine, zustand.dran):
            return Ergebnis(gewinner=None, grund="Kein Zug mehr möglich")
        return None

    def am_zug(self, zustand: HalmaZustand) -> frozenset[int]:
        return frozenset() if self.ergebnis(zustand) else frozenset({zustand.dran})

    def ziehen(
        self, zustand: HalmaZustand, sitz: int, zug: Mapping[str, Any], zufall: random.Random
    ) -> HalmaZustand:
        z = lies_zug(_ZUG, zug)
        pruefe_dran(self, zustand, sitz)
        if zustand.steine[z.von] != sitz:
            raise Regelverstoss("Das ist nicht dein Stein.")
        wege = _erlaubte_wege(zustand.steine, z.von, sitz)
        if z.nach not in wege:
            raise Regelverstoss("Dieser Zug ist nicht erlaubt.")
        neu = zustand.model_copy(deep=True)
        neu.steine[z.von] = 0
        neu.steine[z.nach] = sitz
        neu.letzter = wege[z.nach]
        neu.dran = gegner(sitz)
        neu.zuege += 1
        return neu

    def sicht(self, zustand: HalmaZustand, sitz: int | None) -> HalmaSicht:
        vorbei = self.ergebnis(zustand) is not None
        dran = None if vorbei else zustand.dran
        return HalmaSicht(
            orte=list(ORTE),
            steine=zustand.steine,
            lager=list(LAGER),
            dran=dran,
            letzter=zustand.letzter,
            zuege=_alle_zuege(zustand.steine, sitz) if sitz is not None and sitz == dran else [],
            im_ziel=[_im_ziel(zustand.steine, 1), _im_ziel(zustand.steine, 2)],
            zugzahl=zustand.zuege,
        )


HALMA = Halma()
