"""Gleichtakt - Zahlen aufsteigend ablegen, ohne sich abzusprechen.

Jeder hat ein paar Karten von 1 bis 100. Zusammen legt ihr sie alle in
aufsteigender Reihenfolge auf einen Stapel - ohne Reihenfolge, ohne Worte.
Wer meint, seine kleinste Karte sei jetzt dran, legt sie. Hatte der andere
eine kleinere, kostet das ein Leben, und alle kleineren Karten fliegen raus.

Stufe 1 heißt eine Karte je Hand, Stufe 2 zwei und so weiter bis acht.
Jede Stufe beginnt erst, wenn beide "Bereit" gedrückt haben. Nach Stufe 3
und 6 gibt es ein Leben dazu.
"""

from __future__ import annotations

import random
from collections.abc import Mapping
from typing import Annotated, Any, ClassVar, Literal

from pydantic import BaseModel, Field, TypeAdapter

from . import Ergebnis, Regelverstoss, Spiel, gegner, lies_zug

STUFEN = 8
LEBEN = 3
LEBEN_MAX = 5
#: Nach diesen Stufen gibt es ein Leben dazu.
BONUS = (3, 6)
HOECHSTE = 100


class Fehler(BaseModel):
    wer: int
    karte: int
    #: Die kleineren Karten, die dabei aus beiden Händen geflogen sind.
    verworfen: list[int]


class TaktZustand(BaseModel):
    stufe: int = 1
    stufen: int = STUFEN
    leben: int = LEBEN
    haende: list[list[int]]
    ablage: list[int] = []
    bereit: list[bool] = [False, False]
    phase: Literal["bereit", "spielen"] = "bereit"
    fehler: Fehler | None = None
    #: Die Stufe ist gerade geschafft - für den Satz auf der Tafel.
    geschafft: int | None = None


class BereitZug(BaseModel):
    art: Literal["bereit"]


class LegenZug(BaseModel):
    art: Literal["legen"]


_ZUG: TypeAdapter[BereitZug | LegenZug] = TypeAdapter(
    Annotated[BereitZug | LegenZug, Field(discriminator="art")]
)


class TaktSicht(BaseModel):
    spiel: Literal["gleichtakt"] = "gleichtakt"
    stufe: int
    stufen: int
    leben: int
    #: Die eigenen Karten, aufsteigend; die Tafel hat keine.
    meine: list[int] | None
    karten: list[int]
    #: Die zuletzt gelegten Karten, die oberste zuletzt.
    ablage: list[int]
    bereit: list[bool]
    phase: Literal["bereit", "spielen"]
    fehler: Fehler | None
    geschafft: int | None
    am_zug: list[int]


def _austeilen(stufe: int, zufall: random.Random) -> list[list[int]]:
    karten = zufall.sample(range(1, HOECHSTE + 1), 2 * stufe)
    return [sorted(karten[:stufe]), sorted(karten[stufe:])]


class Gleichtakt(Spiel[TaktZustand]):
    kennung: ClassVar[str] = "gleichtakt"
    titel: ClassVar[str] = "Gleichtakt"
    familie = "karten"
    modus = "gemeinsam"
    beschreibung: ClassVar[str] = "Zahlen aufsteigend ablegen - ohne ein Wort, nur mit Gefühl."
    ziel: ClassVar[str] = f"Alle {STUFEN} Stufen schaffen, bevor die Leben aufgebraucht sind."
    ablauf: ClassVar[tuple[str, ...]] = (
        "Jeder hat Karten von 1 bis 100. In Stufe 1 eine, in Stufe 2 zwei und so weiter.",
        "Drückt beide „Bereit“ - dann geht's los, ohne Reihenfolge und ohne Worte.",
        "Glaubst du, deine kleinste Karte ist dran, leg sie.",
        "Hatte der andere eine kleinere, kostet das ein Leben. Die kleineren Karten fliegen raus.",
        "Sind alle Karten gelegt, ist die Stufe geschafft.",
        "Nach Stufe 3 und 6 gibt es ein Leben dazu.",
    )
    zustand_typ: ClassVar[type[BaseModel]] = TaktZustand

    def neu(self, beginner: int, zufall: random.Random) -> TaktZustand:
        return TaktZustand(haende=_austeilen(1, zufall))

    def ergebnis(self, zustand: TaktZustand) -> Ergebnis | None:
        if zustand.leben <= 0:
            return Ergebnis(
                gewinner=None,
                grund=f"Aus in Stufe {zustand.stufe}",
                gemeinsam=True,
            )
        if zustand.geschafft == zustand.stufen:
            return Ergebnis(
                gewinner=None,
                grund=f"Alle {zustand.stufen} Stufen geschafft",
                gemeinsam=True,
                geschafft=True,
            )
        return None

    def am_zug(self, zustand: TaktZustand) -> frozenset[int]:
        if self.ergebnis(zustand) is not None:
            return frozenset()
        if zustand.phase == "bereit":
            return frozenset(s for s in (1, 2) if not zustand.bereit[s - 1])
        return frozenset(s for s in (1, 2) if zustand.haende[s - 1])

    def ziehen(
        self, zustand: TaktZustand, sitz: int, zug: Mapping[str, Any], zufall: random.Random
    ) -> TaktZustand:
        befehl = lies_zug(_ZUG, zug)
        if self.ergebnis(zustand) is not None:
            raise Regelverstoss("Die Partie ist vorbei.")
        if sitz not in (1, 2):
            raise Regelverstoss("Du spielst bei dieser Partie nicht mit.")
        z = zustand.model_copy(deep=True)
        match befehl:
            case BereitZug():
                if z.phase != "bereit":
                    return zustand  # Läuft schon.
                z.bereit[sitz - 1] = True
                if all(z.bereit):
                    z.phase, z.fehler, z.geschafft, z.ablage = "spielen", None, None, []
            case LegenZug():
                if z.phase != "spielen":
                    raise Regelverstoss("Erst drücken beide „Bereit“.")
                hand = z.haende[sitz - 1]
                if not hand:
                    raise Regelverstoss("Du hast keine Karte mehr.")
                karte = hand.pop(0)
                z.ablage.append(karte)
                andere = z.haende[gegner(sitz) - 1]
                kleiner = [k for k in andere if k < karte]
                if kleiner:
                    z.leben -= 1
                    z.haende[gegner(sitz) - 1] = [k for k in andere if k > karte]
                    z.fehler = Fehler(wer=sitz, karte=karte, verworfen=kleiner)
                if not any(z.haende) and z.leben > 0:
                    self._stufe_geschafft(z, zufall)
        return z

    def _stufe_geschafft(self, z: TaktZustand, zufall: random.Random) -> None:
        z.geschafft = z.stufe
        if z.stufe >= z.stufen:
            return
        if z.stufe in BONUS:
            z.leben = min(z.leben + 1, LEBEN_MAX)
        z.stufe += 1
        z.haende = _austeilen(z.stufe, zufall)
        z.phase, z.bereit = "bereit", [False, False]

    def sicht(self, zustand: TaktZustand, sitz: int | None) -> TaktSicht:
        return TaktSicht(
            stufe=zustand.stufe,
            stufen=zustand.stufen,
            leben=zustand.leben,
            # Vor dem Bereit sieht man seine Karten schon - man soll sie
            # sich anschauen können, bevor es losgeht.
            meine=list(zustand.haende[sitz - 1]) if sitz in (1, 2) else None,
            karten=[len(h) for h in zustand.haende],
            ablage=zustand.ablage[-6:],
            bereit=list(zustand.bereit),
            phase=zustand.phase,
            fehler=zustand.fehler,
            geschafft=zustand.geschafft,
            am_zug=sorted(self.am_zug(zustand)),
        )


GLEICHTAKT = Gleichtakt()
