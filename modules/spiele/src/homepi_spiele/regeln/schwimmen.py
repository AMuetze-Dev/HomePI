"""Schwimmen, auch 31.

32 Karten. Jeder hat drei Karten, drei liegen offen in der Mitte. Gezählt
wird die beste Farbe: Ass 11, Bilder und Zehn 10, sonst die Augen. Drei
gleiche Ränge zählen 30,5. Das Höchste sind 31 in einer Farbe - der
**Schnauz** beendet die Runde sofort.

Wer dran ist, tauscht eine Karte mit der Mitte, tauscht alle drei, schiebt
(tut nichts) oder **klopft**: Dann hat der andere noch genau einen Zug, und
es wird aufgedeckt. Schieben beide hintereinander, kommt eine neue Mitte vom
Stapel.

Am Ende einer Runde verliert, wer weniger hat, ein Leben; bei Gleichstand der,
der geklopft hat. Wer kein Leben mehr hat, verliert die Partie. Jeder hat drei.
"""

from __future__ import annotations

import random
from collections import Counter
from collections.abc import Mapping
from typing import Any, ClassVar, Literal

from pydantic import BaseModel, TypeAdapter

from . import Ergebnis, Regelverstoss, Spiel, gegner, lies_zug, pruefe_dran
from .karten import blatt, farbe, rang

RAENGE = ("7", "8", "9", "10", "B", "D", "K", "A")
LEBEN = 3
SCHNAUZ = 31


def _augen(karte: str) -> int:
    r = rang(karte)
    if r == "A":
        return 11
    if r in ("10", "B", "D", "K"):
        return 10
    return int(r)


def wert(hand: list[str]) -> float:
    """Was eine Hand zählt: die beste Farbe, oder 30,5 für drei gleiche."""
    if len(hand) == 3 and len({rang(k) for k in hand}) == 1:
        return 30.5
    je_farbe: Counter[str] = Counter()
    for k in hand:
        je_farbe[farbe(k)] += _augen(k)
    return max(je_farbe.values(), default=0)


class SchwimmZustand(BaseModel):
    stapel: list[str]
    mitte: list[str]
    haende: list[list[str]]
    dran: int
    beginner: int
    #: Wer in dieser Runde begonnen hat - die nächste beginnt der andere.
    rundenbeginner: int
    runde: int = 1
    leben: list[int]
    phase: Literal["runde", "auswertung"] = "runde"
    geklopft: int | None = None
    #: Wie oft zuletzt hintereinander geschoben wurde.
    geschoben: int = 0
    #: Am Ende der Runde: wer ein Leben verliert, und warum.
    verlierer: int | None = None
    grund: str | None = None
    letztes: tuple[int, str] | None = None


class TauschenZug(BaseModel):
    art: Literal["tauschen"]
    hand: str
    mitte: str


class EinfachZug(BaseModel):
    art: Literal["alle", "schieben", "klopfen", "weiter"]


_ZUG: TypeAdapter[TauschenZug | EinfachZug] = TypeAdapter(TauschenZug | EinfachZug)


class SchwimmSicht(BaseModel):
    spiel: Literal["schwimmen"] = "schwimmen"
    #: Je Platz die Hand - die eigene immer, beide erst bei der Auswertung.
    haende: list[list[str] | None]
    werte: list[float | None]
    mitte: list[str]
    stapel: int
    dran: int | None
    phase: Literal["runde", "auswertung"]
    runde: int
    leben: list[int]
    geklopft: int | None
    geschoben: int
    verlierer: int | None
    grund: str | None
    letztes: tuple[int, str] | None


def _austeilen(z: SchwimmZustand, zufall: random.Random) -> None:
    karten = blatt(RAENGE, zufall)
    z.haende = [karten[0:3], karten[3:6]]
    z.mitte = karten[6:9]
    z.stapel = karten[9:]
    z.dran = z.rundenbeginner
    z.phase = "runde"
    z.geklopft = None
    z.geschoben = 0
    z.verlierer = None
    z.grund = None
    z.letztes = None
    _schnauz(z)


def _auswerten(z: SchwimmZustand, verlierer: int | None, grund: str) -> None:
    z.phase = "auswertung"
    z.verlierer = verlierer
    z.grund = grund
    if verlierer is not None:
        z.leben[verlierer - 1] -= 1


def _schnauz(z: SchwimmZustand) -> bool:
    for sitz in (1, 2):
        if wert(z.haende[sitz - 1]) == SCHNAUZ:
            _auswerten(z, gegner(sitz), "Schnauz - 31!")
            return True
    return False


def _vergleichen(z: SchwimmZustand) -> None:
    a, b = (wert(h) for h in z.haende)
    if a == b:
        verlierer = z.geklopft
        grund = "Gleichstand - wer klopft, verliert ihn"
    else:
        verlierer = 1 if a < b else 2
        grund = f"{_zahl(max(a, b))} gegen {_zahl(min(a, b))}"
    _auswerten(z, verlierer, grund)


def _zahl(wert: float) -> str:
    return f"{wert:g}".replace(".", ",")


class Schwimmen(Spiel[SchwimmZustand]):
    kennung: ClassVar[str] = "schwimmen"
    titel: ClassVar[str] = "Schwimmen"
    familie = "karten"
    beschreibung: ClassVar[str] = "Karten mit der Mitte tauschen, bis 31 - oder klopfen."
    ziel: ClassVar[str] = (
        "Möglichst nah an 31 Punkte in einer Farbe - und nicht als Erster baden gehen."
    )
    ablauf: ClassVar[tuple[str, ...]] = (
        (
            "Gezählt wird die beste Farbe deiner drei Karten: Ass 11, Bilder und Zehn 10,"
            " sonst die Augen. Drei gleiche Ränge zählen 30,5."
        ),
        (
            "Wer dran ist, tauscht eine Karte mit der Mitte, tauscht alle drei oder schiebt."
            " Schieben beide, kommt eine neue Mitte."
        ),
        (
            "Glaubst du, du liegst vorn, klopfst du. Der andere hat noch einen Zug, dann"
            " wird aufgedeckt."
        ),
        "Wer weniger hat, verliert ein Leben - bei Gleichstand der, der geklopft hat.",
        "31 in einer Farbe ist ein Schnauz: sofort aufdecken, der andere verliert ein Leben.",
        "Jeder hat drei Leben. Wer keines mehr hat, verliert.",
    )
    zustand_typ: ClassVar[type[BaseModel]] = SchwimmZustand

    def neu(self, beginner: int, zufall: random.Random) -> SchwimmZustand:
        z = SchwimmZustand(
            stapel=[],
            mitte=[],
            haende=[[], []],
            dran=beginner,
            beginner=beginner,
            rundenbeginner=beginner,
            leben=[LEBEN, LEBEN],
        )
        _austeilen(z, zufall)
        return z

    def ergebnis(self, zustand: SchwimmZustand) -> Ergebnis | None:
        for sitz in (1, 2):
            if zustand.leben[sitz - 1] <= 0:
                runden = zustand.runde
                return Ergebnis(gewinner=gegner(sitz), grund=f"Nach {runden} Runden")
        return None

    def am_zug(self, zustand: SchwimmZustand) -> frozenset[int]:
        if self.ergebnis(zustand):
            return frozenset()
        if zustand.phase == "auswertung":
            return frozenset({1, 2})
        return frozenset({zustand.dran})

    def ziehen(
        self, zustand: SchwimmZustand, sitz: int, zug: Mapping[str, Any], zufall: random.Random
    ) -> SchwimmZustand:
        gelesen = lies_zug(_ZUG, zug)
        pruefe_dran(self, zustand, sitz)
        z = zustand.model_copy(deep=True)
        if z.phase == "auswertung":
            if gelesen.art != "weiter":
                raise Regelverstoss("Die Runde ist aus - weiter geht es mit der nächsten Runde.")
            z.runde += 1
            z.rundenbeginner = gegner(z.rundenbeginner)
            _austeilen(z, zufall)
            return z
        hand = z.haende[sitz - 1]
        if isinstance(gelesen, TauschenZug):
            if gelesen.hand not in hand or gelesen.mitte not in z.mitte:
                raise Regelverstoss("Diese Karten liegen dort nicht.")
            hand[hand.index(gelesen.hand)] = gelesen.mitte
            z.mitte[z.mitte.index(gelesen.mitte)] = gelesen.hand
            z.geschoben = 0
            z.letztes = (sitz, "tauscht eine Karte")
        elif gelesen.art == "alle":
            z.haende[sitz - 1], z.mitte = z.mitte, hand
            z.geschoben = 0
            z.letztes = (sitz, "tauscht alle drei")
        elif gelesen.art == "schieben":
            z.geschoben += 1
            z.letztes = (sitz, "schiebt")
        elif gelesen.art == "klopfen":
            if z.geklopft is not None:
                raise Regelverstoss("Es wurde schon geklopft.")
            z.geklopft = sitz
            z.geschoben = 0
            z.letztes = (sitz, "klopft")
        else:
            raise Regelverstoss("Erst wenn die Runde aus ist.")
        if _schnauz(z):
            return z
        if z.geklopft is not None and z.geklopft != sitz:
            _vergleichen(z)
            return z
        if z.geschoben >= 2:
            if len(z.stapel) < 3:
                _vergleichen(z)
                z.grund = f"Stapel leer - {z.grund}"
                return z
            z.mitte = [z.stapel.pop() for _ in range(3)]
            z.geschoben = 0
            z.letztes = (sitz, "schiebt - neue Mitte")
        z.dran = gegner(sitz)
        return z

    def sicht(self, zustand: SchwimmZustand, sitz: int | None) -> SchwimmSicht:
        offen = zustand.phase == "auswertung"
        haende = [h if offen or s == sitz else None for s, h in enumerate(zustand.haende, 1)]
        return SchwimmSicht(
            haende=haende,
            werte=[wert(h) if h is not None else None for h in haende],
            mitte=zustand.mitte,
            stapel=len(zustand.stapel),
            dran=None if offen or self.ergebnis(zustand) else zustand.dran,
            phase=zustand.phase,
            runde=zustand.runde,
            leben=zustand.leben,
            geklopft=zustand.geklopft,
            geschoben=zustand.geschoben,
            verlierer=zustand.verlierer,
            grund=zustand.grund,
            letztes=zustand.letztes,
        )


SCHWIMMEN = Schwimmen()
