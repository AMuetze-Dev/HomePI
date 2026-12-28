"""Höher oder tiefer - ein Kartenspiel ohne Nachdenken, für zwischendurch.

Eine Karte liegt offen. Beide tippen gleichzeitig, ob die nächste höher
oder tiefer ist; erst wenn beide getippt haben, kommt sie. Wer richtig lag,
bekommt einen Punkt, bei gleich hohen Karten keiner. Nach fünfzehn Karten
gewinnt, wer mehr Punkte hat.
"""

from __future__ import annotations

import random
from collections.abc import Mapping
from typing import Any, ClassVar, Literal

from pydantic import BaseModel, TypeAdapter

from . import Ergebnis, Regelverstoss, Spiel, lies_zug
from .karten import ALLE_RAENGE, FARBEN, rang

RUNDEN = 15
Richtung = Literal["hoeher", "tiefer"]
_WERT = {r: i for i, r in enumerate(ALLE_RAENGE)}


class Aufgedeckt(BaseModel):
    vorher: str
    karte: str
    tipps: list[Richtung]
    richtig: list[bool]


class HTZustand(BaseModel):
    stapel: list[str]
    offen: str
    tipps: list[Richtung | None] = [None, None]
    punkte: list[int] = [0, 0]
    runde: int = 1
    runden: int = RUNDEN
    letzte: Aufgedeckt | None = None


class TippZug(BaseModel):
    art: Literal["tipp"]
    richtung: Richtung


_ZUG: TypeAdapter[TippZug] = TypeAdapter(TippZug)


class HTSicht(BaseModel):
    spiel: Literal["hoehertiefer"] = "hoehertiefer"
    offen: str
    punkte: list[int]
    runde: int
    runden: int
    getippt: list[bool]
    mein_tipp: Richtung | None
    letzte: Aufgedeckt | None
    am_zug: list[int]


class HoeherTiefer(Spiel[HTZustand]):
    kennung: ClassVar[str] = "hoehertiefer"
    titel: ClassVar[str] = "Höher oder tiefer"
    familie = "karten"
    beschreibung: ClassVar[str] = "Kommt eine höhere oder tiefere Karte? Beide tippen gleichzeitig."
    ziel: ClassVar[str] = "Nach fünfzehn Karten öfter richtig gelegen haben."
    ablauf: ClassVar[tuple[str, ...]] = (
        "Eine Karte liegt offen. Tippe: Kommt als Nächstes eine höhere oder eine tiefere?",
        "Der andere tippt gleichzeitig - seinen Tipp siehst du erst, wenn die Karte liegt.",
        "Richtig gelegen: ein Punkt. Gleich hoch: für keinen. Das Ass ist die höchste Karte.",
        "Nach fünfzehn Karten gewinnt, wer mehr Punkte hat.",
    )
    zustand_typ: ClassVar[type[BaseModel]] = HTZustand

    def neu(self, beginner: int, zufall: random.Random) -> HTZustand:
        karten = [f"{f}-{r}" for f in FARBEN for r in ALLE_RAENGE]
        zufall.shuffle(karten)
        return HTZustand(stapel=karten[1 : RUNDEN + 1], offen=karten[0])

    def ergebnis(self, zustand: HTZustand) -> Ergebnis | None:
        if zustand.runde <= zustand.runden:
            return None
        a, b = zustand.punkte
        if a == b:
            return Ergebnis(gewinner=None, grund=f"Beide {a} richtig")
        return Ergebnis(gewinner=1 if a > b else 2, grund=f"{max(a, b)} zu {min(a, b)} richtig")

    def am_zug(self, zustand: HTZustand) -> frozenset[int]:
        if self.ergebnis(zustand) is not None:
            return frozenset()
        return frozenset(s for s in (1, 2) if zustand.tipps[s - 1] is None)

    def ziehen(
        self, zustand: HTZustand, sitz: int, zug: Mapping[str, Any], zufall: random.Random
    ) -> HTZustand:
        tipp = lies_zug(_ZUG, zug)
        if self.ergebnis(zustand) is not None:
            raise Regelverstoss("Die Partie ist vorbei.")
        if sitz not in (1, 2):
            raise Regelverstoss("Du spielst bei dieser Partie nicht mit.")
        if zustand.tipps[sitz - 1] is not None:
            raise Regelverstoss("Dein Tipp steht schon - jetzt ist der andere dran.")
        z = zustand.model_copy(deep=True)
        z.tipps[sitz - 1] = tipp.richtung
        if None in z.tipps:
            return z
        karte = z.stapel.pop(0)
        vorher, nachher = _WERT[rang(z.offen)], _WERT[rang(karte)]
        tipps: list[Richtung] = [t for t in z.tipps if t is not None]
        richtig = [
            (t == "hoeher" and nachher > vorher) or (t == "tiefer" and nachher < vorher)
            for t in tipps
        ]
        z.punkte = [p + int(r) for p, r in zip(z.punkte, richtig, strict=True)]
        z.letzte = Aufgedeckt(vorher=z.offen, karte=karte, tipps=tipps, richtig=richtig)
        z.offen, z.tipps, z.runde = karte, [None, None], z.runde + 1
        return z

    def sicht(self, zustand: HTZustand, sitz: int | None) -> HTSicht:
        return HTSicht(
            offen=zustand.offen,
            punkte=zustand.punkte,
            runde=min(zustand.runde, zustand.runden),
            runden=zustand.runden,
            getippt=[t is not None for t in zustand.tipps],
            mein_tipp=zustand.tipps[sitz - 1] if sitz in (1, 2) else None,
            letzte=zustand.letzte,
            am_zug=sorted(self.am_zug(zustand)),
        )


HOEHER = HoeherTiefer()
