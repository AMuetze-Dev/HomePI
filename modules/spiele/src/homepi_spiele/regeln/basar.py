"""Basar - Waren vom Markt holen, Sätze sammeln, zur rechten Zeit verkaufen.

Fünf Waren, vierzig Karten. Fünf liegen offen auf dem Markt, jeder hat fünf
auf der Hand, höchstens sieben. Wer dran ist, tut genau eines:

- **Nehmen:** eine Karte vom Markt; sie wird aus dem Stapel ersetzt.
- **Tauschen:** zwei oder mehr Handkarten gegen ebenso viele vom Markt.
- **Verkaufen:** Karten einer Ware ablegen und Münzen bekommen.

Jede Ware hat eine Preisleiste, die mit jedem Verkauf sinkt: Wer zuerst
verkauft, bekommt mehr. Ab drei Karten auf einmal gibt es einen Bonus.
Safran und Seide verkauft man nur zu zweit oder mehr.

Vorbei ist es, wenn der Markt nicht mehr aufgefüllt werden kann oder drei
Waren ausverkauft sind. Mehr Münzen gewinnen.
"""

from __future__ import annotations

import random
from collections.abc import Mapping
from typing import Annotated, Any, ClassVar, Literal

from pydantic import BaseModel, Field, TypeAdapter

from . import Ergebnis, Regelverstoss, Spiel, gegner, lies_zug, pruefe_dran

Ware = Literal["safran", "seide", "tee", "salz", "wolle"]
WAREN: tuple[Ware, ...] = ("safran", "seide", "tee", "salz", "wolle")
WARENNAME: dict[str, str] = {
    "safran": "Safran",
    "seide": "Seide",
    "tee": "Tee",
    "salz": "Salz",
    "wolle": "Wolle",
}
ANZAHL: dict[str, int] = {"safran": 6, "seide": 7, "tee": 8, "salz": 9, "wolle": 10}
PREISE: dict[str, list[int]] = {
    "safran": [8, 6, 5, 4],
    "seide": [6, 5, 4, 3, 2],
    "tee": [5, 4, 3, 3, 2, 1],
    "salz": [4, 3, 3, 2, 2, 1, 1],
    "wolle": [3, 3, 2, 2, 1, 1, 1, 1],
}
#: Diese Waren gehen nur zu zweit oder mehr über den Tisch.
WERTVOLL = ("safran", "seide")
MARKT = 5
HAND = 5
HAND_MAX = 7
AUSVERKAUFT = 3


def bonus(anzahl: int) -> int:
    if anzahl >= 5:
        return 6
    return {3: 2, 4: 4}.get(anzahl, 0)


class BasarZustand(BaseModel):
    stapel: list[Ware]
    markt: list[Ware]
    haende: list[list[Ware]]
    preise: dict[str, list[int]]
    muenzen: list[int] = [0, 0]
    verkauft: list[int] = [0, 0]
    dran: int
    #: Der Markt konnte nicht mehr aufgefüllt werden.
    leer: bool = False
    letztes: tuple[int, str] | None = None


class NehmenZug(BaseModel):
    art: Literal["nehmen"]
    index: int = Field(ge=0, lt=MARKT)


class TauschenZug(BaseModel):
    art: Literal["tauschen"]
    hand: list[int]
    markt: list[int]


class VerkaufenZug(BaseModel):
    art: Literal["verkaufen"]
    ware: Ware
    anzahl: int = Field(ge=1)


_ZUG: TypeAdapter[NehmenZug | TauschenZug | VerkaufenZug] = TypeAdapter(
    Annotated[NehmenZug | TauschenZug | VerkaufenZug, Field(discriminator="art")]
)


class BasarSicht(BaseModel):
    spiel: Literal["basar"] = "basar"
    markt: list[Ware]
    hand: list[Ware] | None
    karten: list[int]
    muenzen: list[int]
    preise: dict[str, list[int]]
    stapel: int
    dran: int | None
    letztes: tuple[int, str] | None
    am_zug: list[int]


def _ordnen(hand: list[Ware]) -> list[Ware]:
    return sorted(hand, key=WAREN.index)


class Basar(Spiel[BasarZustand]):
    kennung: ClassVar[str] = "basar"
    titel: ClassVar[str] = "Basar"
    familie = "karten"
    beschreibung: ClassVar[str] = "Waren sammeln, früh verkaufen - wer zögert, bekommt weniger."
    ziel: ClassVar[str] = "Am Ende mehr Münzen haben als der andere."
    ablauf: ClassVar[tuple[str, ...]] = (
        "Auf dem Markt liegen fünf Waren. Du hast fünf auf der Hand, höchstens sieben.",
        "Wer dran ist, nimmt eine Ware, tauscht zwei oder mehr - oder verkauft.",
        "Verkaufen: Karten einer Ware ablegen. Jede bringt den obersten Preis, und der sinkt.",
        "Ab drei Karten auf einmal gibt es Bonus: 2, bei vier 4, ab fünf 6 Münzen.",
        "Safran und Seide verkauft man nur zu zweit oder mehr.",
        "Schluss ist, wenn der Markt leer bleibt oder drei Waren ausverkauft sind.",
    )
    zustand_typ: ClassVar[type[BaseModel]] = BasarZustand

    def neu(self, beginner: int, zufall: random.Random) -> BasarZustand:
        karten: list[Ware] = [w for w in WAREN for _ in range(ANZAHL[w])]
        zufall.shuffle(karten)
        return BasarZustand(
            markt=karten[:MARKT],
            haende=[_ordnen(karten[MARKT : MARKT + HAND]), _ordnen(karten[MARKT + HAND : 15])],
            stapel=karten[15:],
            preise={w: list(PREISE[w]) for w in WAREN},
            dran=beginner,
        )

    def ergebnis(self, zustand: BasarZustand) -> Ergebnis | None:
        aus = sum(1 for p in zustand.preise.values() if not p)
        if not zustand.leer and aus < AUSVERKAUFT:
            return None
        grund = "Der Markt ist leer" if zustand.leer else "Drei Waren sind ausverkauft"
        a, b = zustand.muenzen
        if a == b:
            va, vb = zustand.verkauft
            if va == vb:
                return Ergebnis(gewinner=None, grund=f"{grund} - beide {a} Münzen")
            return Ergebnis(
                gewinner=1 if va > vb else 2,
                grund=f"{grund} - {a} zu {a}, mehr Karten verkauft",
            )
        return Ergebnis(
            gewinner=1 if a > b else 2, grund=f"{grund} - {max(a, b)} zu {min(a, b)} Münzen"
        )

    def am_zug(self, zustand: BasarZustand) -> frozenset[int]:
        if self.ergebnis(zustand) is not None:
            return frozenset()
        return frozenset({zustand.dran})

    def ziehen(
        self, zustand: BasarZustand, sitz: int, zug: Mapping[str, Any], zufall: random.Random
    ) -> BasarZustand:
        befehl = lies_zug(_ZUG, zug)
        pruefe_dran(self, zustand, sitz)
        z = zustand.model_copy(deep=True)
        hand = z.haende[sitz - 1]
        match befehl:
            case NehmenZug(index=i):
                if len(hand) >= HAND_MAX:
                    raise Regelverstoss(f"Mehr als {HAND_MAX} Karten darfst du nicht halten.")
                if i >= len(z.markt):
                    raise Regelverstoss("Da liegt nichts.")
                ware = z.markt.pop(i)
                hand.append(ware)
                if z.stapel:
                    z.markt.insert(i, z.stapel.pop())
                else:
                    z.leer = True
                z.letztes = (sitz, f"nimmt {WARENNAME[ware]}")
            case TauschenZug(hand=h, markt=m):
                if len(h) != len(m) or len(h) < 2:
                    raise Regelverstoss("Getauscht werden zwei oder mehr Karten, gleich viele.")
                if len(set(h)) != len(h) or any(not 0 <= i < len(hand) for i in h):
                    raise Regelverstoss("Diese Handkarten hast du nicht.")
                if len(set(m)) != len(m) or any(not 0 <= i < len(z.markt) for i in m):
                    raise Regelverstoss("Diese Karten liegen nicht auf dem Markt.")
                geben, nehmen = [hand[i] for i in h], [z.markt[i] for i in m]
                if set(geben) & set(nehmen):
                    raise Regelverstoss("Eine Ware gegen dieselbe zu tauschen bringt nichts.")
                for i, ware in zip(m, geben, strict=True):
                    z.markt[i] = ware
                for i in sorted(h, reverse=True):
                    hand.pop(i)
                hand.extend(nehmen)
                z.letztes = (sitz, f"tauscht {len(h)} Karten")
            case VerkaufenZug(ware=ware, anzahl=n):
                if hand.count(ware) < n:
                    raise Regelverstoss(f"So viel {WARENNAME[ware]} hast du nicht.")
                if ware in WERTVOLL and n < 2:
                    raise Regelverstoss(f"{WARENNAME[ware]} verkaufst du nur zu zweit oder mehr.")
                for _ in range(n):
                    hand.remove(ware)
                leiste = z.preise[ware]
                erloes = sum(leiste[:n]) + bonus(n)
                del leiste[:n]
                z.muenzen[sitz - 1] += erloes
                z.verkauft[sitz - 1] += n
                z.letztes = (sitz, f"verkauft {n}-mal {WARENNAME[ware]} für {erloes} Münzen")
        z.haende[sitz - 1] = _ordnen(hand)
        z.dran = gegner(sitz)
        return z

    def sicht(self, zustand: BasarZustand, sitz: int | None) -> BasarSicht:
        vorbei = self.ergebnis(zustand) is not None
        return BasarSicht(
            markt=list(zustand.markt),
            hand=list(zustand.haende[sitz - 1]) if sitz in (1, 2) else None,
            karten=[len(h) for h in zustand.haende],
            muenzen=list(zustand.muenzen),
            preise={w: list(p) for w, p in zustand.preise.items()},
            stapel=len(zustand.stapel),
            dran=None if vorbei else zustand.dran,
            letztes=zustand.letztes,
            am_zug=sorted(self.am_zug(zustand)),
        )


BASAR = Basar()
