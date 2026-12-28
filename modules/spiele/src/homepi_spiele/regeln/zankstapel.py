"""Zankstapel - wer seinen Vorrat zuerst los ist, gewinnt.

Zwei Blätter, 104 Karten. Jeder hat einen **Vorrat** von fünfzehn Karten,
die oberste liegt offen, dazu fünf Karten auf der Hand und vier eigene
**Ablagen**. In der Mitte entstehen bis zu vier **Baustapel**, jeder von
Ass bis Dame aufwärts; der **König** ist Joker und passt überall.

Wer dran ist, füllt seine Hand auf fünf auf und legt an die Baustapel -
aus der Hand, vom Vorrat oder von einer seiner Ablagen. Ist die Hand dabei
leer, gibt es fünf neue. Am Ende legt er eine Handkarte auf eine seiner
Ablagen; damit ist der andere dran. Ein Baustapel mit Dame ist voll und
wandert zurück in den Stapel.
"""

from __future__ import annotations

import random
from collections.abc import Mapping
from typing import Annotated, Any, ClassVar, Literal

from pydantic import BaseModel, Field, TypeAdapter

from . import Ergebnis, Regelverstoss, Spiel, gegner, lies_zug, pruefe_dran
from .karten import ALLE_RAENGE, FARBEN, name, rang

VORRAT = 15
HAND = 5
ABLAGEN = 4
BAUSTAPEL = 4
#: Ass, 2 ... 10, Bube, Dame - der König ist Joker.
FOLGE = ("A", "2", "3", "4", "5", "6", "7", "8", "9", "10", "B", "D")
VOLL = len(FOLGE)


def naechste(bau: list[str]) -> str:
    """Was als Nächstes auf diesen Baustapel gehört, als halber Satz."""
    r = FOLGE[len(bau)]
    return {"A": "ein Ass", "B": "ein Bube", "D": "eine Dame"}.get(r, f"eine {r}")


def wert(karte: str) -> int | None:
    """1 für das Ass bis 12 für die Dame; der König hat keinen eigenen."""
    r = rang(karte)
    return None if r == "K" else FOLGE.index(r) + 1


class ZankZustand(BaseModel):
    stapel: list[str]
    vorrat: list[list[str]]
    haende: list[list[str]]
    ablagen: list[list[list[str]]]
    bau: list[list[str]] = [[] for _ in range(BAUSTAPEL)]
    #: Volle Baustapel, die gemischt werden, wenn der Stapel leer ist.
    fertig: list[str] = []
    dran: int
    #: Wer was getan hat, für die Zeile unter dem Tisch.
    letztes: tuple[int, str] | None = None


Quelle = Literal["hand", "vorrat", "ablage"]


class LegenZug(BaseModel):
    art: Literal["legen"]
    von: Quelle
    #: Welche Handkarte oder welche Ablage; beim Vorrat egal.
    index: int = 0
    ziel: int = Field(ge=0, lt=BAUSTAPEL)


class AbwerfenZug(BaseModel):
    art: Literal["abwerfen"]
    index: int
    ablage: int = Field(ge=0, lt=ABLAGEN)


class PassenZug(BaseModel):
    art: Literal["passen"]


_ZUG: TypeAdapter[LegenZug | AbwerfenZug | PassenZug] = TypeAdapter(
    Annotated[LegenZug | AbwerfenZug | PassenZug, Field(discriminator="art")]
)


class Ablage(BaseModel):
    oben: str | None
    anzahl: int


class Bau(BaseModel):
    oben: str | None
    #: Wie weit der Stapel ist: 0 leer, 12 heißt bis zur Dame.
    wert: int


class ZankSicht(BaseModel):
    spiel: Literal["zankstapel"] = "zankstapel"
    hand: list[str] | None
    karten: list[int]
    #: Je Platz die offene Karte des Vorrats und wie viele es noch sind.
    vorrat_oben: list[str | None]
    vorrat: list[int]
    ablagen: list[list[Ablage]]
    bau: list[Bau]
    stapel: int
    dran: int | None
    letztes: tuple[int, str] | None
    am_zug: list[int]


def _ziehen(z: ZankZustand, sitz: int, zufall: random.Random) -> None:
    hand = z.haende[sitz - 1]
    while len(hand) < HAND:
        if not z.stapel and z.fertig:
            z.stapel, z.fertig = z.fertig, []
            zufall.shuffle(z.stapel)
        if not z.stapel:
            return
        hand.append(z.stapel.pop())


class Zankstapel(Spiel[ZankZustand]):
    kennung: ClassVar[str] = "zankstapel"
    titel: ClassVar[str] = "Zankstapel"
    familie = "karten"
    beschreibung: ClassVar[str] = "Baustapel von Ass bis Dame - wer seinen Vorrat zuerst los ist."
    ziel: ClassVar[str] = f"Als Erster alle {VORRAT} Karten deines Vorrats loswerden."
    ablauf: ClassVar[tuple[str, ...]] = (
        "Jeder hat einen Vorrat, die oberste Karte liegt offen. Den musst du loswerden.",
        "In der Mitte baut ihr bis zu vier Stapel von Ass bis Dame auf. Der König passt überall.",
        "Wer dran ist, hat fünf Handkarten und legt an die Stapel: aus der Hand, vom Vorrat "
        "oder von einer seiner Ablagen.",
        "Ist die Hand leer, gibt es fünf neue.",
        "Zum Schluss legst du eine Handkarte auf eine deiner vier Ablagen.",
        "Dann ist der andere dran.",
        "Ein Stapel mit Dame ist voll und wandert zurück in den Stapel.",
    )
    zustand_typ: ClassVar[type[BaseModel]] = ZankZustand

    def neu(self, beginner: int, zufall: random.Random) -> ZankZustand:
        karten = [f"{f}-{r}" for f in FARBEN for r in ALLE_RAENGE] * 2
        zufall.shuffle(karten)
        vorrat = [karten[:VORRAT], karten[VORRAT : 2 * VORRAT]]
        z = ZankZustand(
            stapel=karten[2 * VORRAT :],
            vorrat=vorrat,
            haende=[[], []],
            ablagen=[[[] for _ in range(ABLAGEN)] for _ in range(2)],
            dran=beginner,
        )
        _ziehen(z, beginner, zufall)
        return z

    def ergebnis(self, zustand: ZankZustand) -> Ergebnis | None:
        for sitz in (1, 2):
            if not zustand.vorrat[sitz - 1]:
                return Ergebnis(gewinner=sitz, grund="Vorrat leer")
        return None

    def am_zug(self, zustand: ZankZustand) -> frozenset[int]:
        if self.ergebnis(zustand) is not None:
            return frozenset()
        return frozenset({zustand.dran})

    def ziehen(
        self, zustand: ZankZustand, sitz: int, zug: Mapping[str, Any], zufall: random.Random
    ) -> ZankZustand:
        befehl = lies_zug(_ZUG, zug)
        pruefe_dran(self, zustand, sitz)
        z = zustand.model_copy(deep=True)
        hand = z.haende[sitz - 1]
        match befehl:
            case LegenZug(von=von, index=i, ziel=ziel):
                karte = self._nimm(z, sitz, von, i)
                bau = z.bau[ziel]
                if wert(karte) not in (None, len(bau) + 1):
                    raise Regelverstoss(
                        f"Auf diesen Stapel gehört als Nächstes {naechste(bau)} - oder ein König."
                    )
                self._entferne(z, sitz, von, i)
                bau.append(karte)
                woher = {"hand": "", "vorrat": " vom Vorrat", "ablage": " von der Ablage"}[von]
                z.letztes = (sitz, f"legt {name(karte)}{woher} an")
                if len(bau) == VOLL:
                    z.fertig.extend(bau)
                    z.bau[ziel] = []
                if not hand:
                    _ziehen(z, sitz, zufall)
            case AbwerfenZug(index=i, ablage=a):
                if not 0 <= i < len(hand):
                    raise Regelverstoss("Diese Karte hast du nicht.")
                karte = hand.pop(i)
                z.ablagen[sitz - 1][a].append(karte)
                z.letztes = (sitz, f"legt {name(karte)} auf eine Ablage")
                self._wechsel(z, zufall)
            case PassenZug():
                if hand:
                    raise Regelverstoss("Zum Schluss legst du eine Handkarte auf eine Ablage.")
                self._wechsel(z, zufall)
        return z

    def _nimm(self, z: ZankZustand, sitz: int, von: Quelle, i: int) -> str:
        match von:
            case "hand":
                hand = z.haende[sitz - 1]
                if not 0 <= i < len(hand):
                    raise Regelverstoss("Diese Karte hast du nicht.")
                return hand[i]
            case "vorrat":
                return z.vorrat[sitz - 1][-1]
            case "ablage":
                if not 0 <= i < ABLAGEN or not z.ablagen[sitz - 1][i]:
                    raise Regelverstoss("Auf dieser Ablage liegt nichts.")
                return z.ablagen[sitz - 1][i][-1]

    def _entferne(self, z: ZankZustand, sitz: int, von: Quelle, i: int) -> None:
        match von:
            case "hand":
                z.haende[sitz - 1].pop(i)
            case "vorrat":
                z.vorrat[sitz - 1].pop()
            case "ablage":
                z.ablagen[sitz - 1][i].pop()

    def _wechsel(self, z: ZankZustand, zufall: random.Random) -> None:
        z.dran = gegner(z.dran)
        _ziehen(z, z.dran, zufall)

    def sicht(self, zustand: ZankZustand, sitz: int | None) -> ZankSicht:
        vorbei = self.ergebnis(zustand) is not None
        return ZankSicht(
            # Die Hand bleibt in ihrer Reihenfolge - sonst verrutschen die
            # Nummern, mit denen der Zug sie meint.
            hand=list(zustand.haende[sitz - 1]) if sitz in (1, 2) else None,
            karten=[len(h) for h in zustand.haende],
            vorrat_oben=[v[-1] if v else None for v in zustand.vorrat],
            vorrat=[len(v) for v in zustand.vorrat],
            ablagen=[
                [Ablage(oben=a[-1] if a else None, anzahl=len(a)) for a in eigene]
                for eigene in zustand.ablagen
            ],
            bau=[Bau(oben=b[-1] if b else None, wert=len(b)) for b in zustand.bau],
            stapel=len(zustand.stapel),
            dran=None if vorbei else zustand.dran,
            letztes=zustand.letztes,
            am_zug=sorted(self.am_zug(zustand)),
        )


ZANKSTAPEL = Zankstapel()
