"""Mau-Mau zu zweit.

32 Karten (7 bis Ass), jeder bekommt fünf, eine liegt offen. Wer dran ist,
legt eine Karte, die in Farbe oder Rang zur obersten passt - oder zieht.

- **Sieben:** Der andere muss zwei ziehen - es sei denn, er legt selbst eine
  Sieben drauf, dann zieht der Nächste vier, und so fort.
- **Acht:** Der andere setzt aus - zu zweit heißt das: noch einmal.
- **Bube:** geht auf alles außer auf einen Buben und wünscht eine Farbe.
- Wer gezogen hat, darf danach noch eine passende Karte legen oder gibt
  weiter.

Wer zuerst keine Karte mehr hat, gewinnt. Ist der Stapel leer, wird die
Ablage unter der obersten Karte neu gemischt.
"""

from __future__ import annotations

import random
from collections.abc import Mapping
from typing import Any, ClassVar, Literal

from pydantic import BaseModel, TypeAdapter

from . import Ergebnis, Regelverstoss, Spiel, gegner, lies_zug, pruefe_dran
from .karten import FARBNAME, blatt, farbe, nachmischen, rang, sortiert

RAENGE = ("7", "8", "9", "10", "B", "D", "K", "A")
KARTEN_AM_ANFANG = 5

Farbe = Literal["kreuz", "pik", "herz", "karo"]


class MauZustand(BaseModel):
    stapel: list[str]
    ablage: list[str]
    haende: list[list[str]]
    dran: int
    beginner: int
    wunsch: str | None = None
    #: So viele Karten muss der ziehen, der dran ist - von Siebenen.
    strafe: int = 0
    #: Wer dran ist, hat schon eine Karte gezogen.
    gezogen: bool = False
    #: Was zuletzt geschah, für die Tafel: [Platz, Satz].
    letztes: tuple[int, str] | None = None


class LegenZug(BaseModel):
    art: Literal["legen"]
    karte: str
    wunsch: Farbe | None = None


class ZiehenZug(BaseModel):
    art: Literal["ziehen"]


class WeiterZug(BaseModel):
    art: Literal["weiter"]


_ZUG: TypeAdapter[LegenZug | ZiehenZug | WeiterZug] = TypeAdapter(LegenZug | ZiehenZug | WeiterZug)


class MauSicht(BaseModel):
    spiel: Literal["maumau"] = "maumau"
    #: Die eigene Hand; die Tafel bekommt keine.
    hand: list[str] | None
    #: Was davon gerade gelegt werden darf.
    spielbar: list[str]
    karten: list[int]
    oben: str
    wunsch: str | None
    strafe: int
    stapel: int
    dran: int | None
    gezogen: bool
    letztes: tuple[int, str] | None


def _passt(z: MauZustand, karte: str) -> str | None:
    """Warum die Karte nicht passt - oder ``None``, wenn sie passt."""
    oben = z.ablage[-1]
    if z.strafe:
        return None if rang(karte) == "7" else "Erst die Sieben: zieh oder leg selbst eine Sieben."
    if rang(karte) == "B":
        return "Bube auf Bube geht nicht." if rang(oben) == "B" else None
    if z.wunsch is not None:
        if farbe(karte) == z.wunsch:
            return None
        return f"Gewünscht ist {FARBNAME[z.wunsch]}."
    if farbe(karte) == farbe(oben) or rang(karte) == rang(oben):
        return None
    return "Die Karte passt nicht - Farbe oder Rang muss stimmen."


def _ziehe(z: MauZustand, sitz: int, anzahl: int, zufall: random.Random) -> int:
    gezogen = 0
    for _ in range(anzahl):
        nachmischen(z.stapel, z.ablage, zufall)
        if not z.stapel:
            break
        z.haende[sitz - 1].append(z.stapel.pop())
        gezogen += 1
    return gezogen


class MauMau(Spiel[MauZustand]):
    kennung: ClassVar[str] = "maumau"
    titel: ClassVar[str] = "Mau-Mau"
    familie = "karten"
    beschreibung: ClassVar[str] = "Farbe oder Bild bedienen. Wer zuerst blank ist, gewinnt."
    ziel: ClassVar[str] = "Als Erster alle Karten loswerden."
    ablauf: ClassVar[tuple[str, ...]] = (
        "Leg eine Karte, die in Farbe oder Rang zur obersten passt. Sonst ziehst du eine.",
        "Nach dem Ziehen darfst du noch eine passende Karte legen - oder du gibst weiter.",
        (
            "Sieben: Der andere zieht zwei, außer er legt selbst eine Sieben - dann zieht"
            " der Nächste vier."
        ),
        "Acht: Der andere setzt aus, du bist gleich noch einmal dran.",
        "Bube: geht auf alles außer auf einen Buben. Du wünschst dir eine Farbe.",
    )
    zustand_typ: ClassVar[type[BaseModel]] = MauZustand

    def neu(self, beginner: int, zufall: random.Random) -> MauZustand:
        karten = blatt(RAENGE, zufall)
        haende = [karten[:KARTEN_AM_ANFANG], karten[KARTEN_AM_ANFANG : 2 * KARTEN_AM_ANFANG]]
        rest = karten[2 * KARTEN_AM_ANFANG :]
        return MauZustand(
            stapel=rest[1:], ablage=rest[:1], haende=haende, dran=beginner, beginner=beginner
        )

    def ergebnis(self, zustand: MauZustand) -> Ergebnis | None:
        for sitz in (1, 2):
            if not zustand.haende[sitz - 1]:
                rest = len(zustand.haende[gegner(sitz) - 1])
                karten = "eine Karte" if rest == 1 else f"{rest} Karten"
                return Ergebnis(gewinner=sitz, grund=f"Blank - der andere hält noch {karten}")
        return None

    def am_zug(self, zustand: MauZustand) -> frozenset[int]:
        return frozenset() if self.ergebnis(zustand) else frozenset({zustand.dran})

    def ziehen(
        self, zustand: MauZustand, sitz: int, zug: Mapping[str, Any], zufall: random.Random
    ) -> MauZustand:
        gelesen = lies_zug(_ZUG, zug)
        pruefe_dran(self, zustand, sitz)
        z = zustand.model_copy(deep=True)
        hand = z.haende[sitz - 1]
        if isinstance(gelesen, ZiehenZug):
            if z.strafe:
                anzahl = _ziehe(z, sitz, z.strafe, zufall)
                z.strafe = 0
                z.letztes = (sitz, f"zieht {anzahl} Karten")
                z.dran = gegner(sitz)
                return z
            if z.gezogen:
                raise Regelverstoss("Du hast schon gezogen - leg eine Karte oder gib weiter.")
            _ziehe(z, sitz, 1, zufall)
            z.gezogen = True
            z.letztes = (sitz, "zieht eine Karte")
            return z
        if isinstance(gelesen, WeiterZug):
            if not z.gezogen:
                raise Regelverstoss("Erst ziehen, dann weitergeben.")
            z.gezogen = False
            z.letztes = (sitz, "gibt weiter")
            z.dran = gegner(sitz)
            return z
        karte = gelesen.karte
        if karte not in hand:
            raise Regelverstoss("Diese Karte hast du nicht auf der Hand.")
        grund = _passt(z, karte)
        if grund:
            raise Regelverstoss(grund)
        if rang(karte) == "B" and gelesen.wunsch is None:
            raise Regelverstoss("Mit dem Buben wünschst du dir eine Farbe.")
        hand.remove(karte)
        z.ablage.append(karte)
        z.gezogen = False
        z.wunsch = None
        satz = "legt"
        match rang(karte):
            case "7":
                z.strafe += 2
                satz = f"legt eine Sieben - {z.strafe} ziehen"
            case "B":
                z.wunsch = gelesen.wunsch
                satz = f"wünscht sich {FARBNAME[gelesen.wunsch or 'herz']}"
            case "8":
                satz = "legt eine Acht - nochmal"
        z.letztes = (sitz, satz)
        if rang(karte) != "8":
            z.dran = gegner(sitz)
        return z

    def sicht(self, zustand: MauZustand, sitz: int | None) -> MauSicht:
        vorbei = self.ergebnis(zustand) is not None
        hand = sortiert(zustand.haende[sitz - 1]) if sitz else None
        spielbar = (
            [k for k in hand if _passt(zustand, k) is None]
            if hand is not None and zustand.dran == sitz and not vorbei
            else []
        )
        return MauSicht(
            hand=hand,
            spielbar=spielbar,
            karten=[len(h) for h in zustand.haende],
            oben=zustand.ablage[-1],
            wunsch=zustand.wunsch,
            strafe=zustand.strafe,
            stapel=len(zustand.stapel),
            dran=None if vorbei else zustand.dran,
            gezogen=zustand.gezogen,
            letztes=zustand.letztes,
        )


MAUMAU = MauMau()
