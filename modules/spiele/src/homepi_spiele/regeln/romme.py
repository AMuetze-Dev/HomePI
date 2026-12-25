"""Rommé zu zweit.

52 Karten und zwei Joker; jeder bekommt dreizehn. Wer dran ist, zieht eine
Karte - vom Stapel oder die oberste der Ablage -, darf dann auslegen und
anlegen und legt zum Schluss eine Karte ab.

- **Satz:** drei oder vier Karten gleichen Rangs in verschiedenen Farben.
- **Folge:** mindestens drei Karten einer Farbe in Reihe. Das Ass steht vor
  der Zwei oder hinter dem König, nie dazwischen.
- Ein **Joker** ersetzt jede Karte; jede Meldung braucht aber mindestens zwei
  echte.
- Die **Erstauslage** muss zusammen mindestens 40 Punkte bringen: Ass 11 (vor
  der Zwei 1), Bilder 10, sonst die Augen; ein Joker zählt wie die Karte, die
  er ersetzt. Erst danach darf man an fremde und eigene Meldungen anlegen.

Wer keine Karte mehr hat, gewinnt; der andere bleibt auf den Punkten seiner
Hand sitzen, ein Joker zählt dort 20.
"""

from __future__ import annotations

import random
from collections.abc import Mapping
from typing import Any, ClassVar, Literal

from pydantic import BaseModel, Field, TypeAdapter

from . import Ergebnis, Regelverstoss, Spiel, gegner, lies_zug, pruefe_dran
from .karten import ALLE_RAENGE, blatt, farbe, ist_joker, nachmischen, rang, sortiert

HAND = 13
JOKER = 2
ERSTAUSLAGE = 40
#: Wert eines Rangs in einer Folge; das Ass ist 1 oder 14.
STUFE = {r: i + 2 for i, r in enumerate(ALLE_RAENGE[:-1])} | {"A": 14}


def _punkte(stufe: int) -> int:
    """Was eine Karte dieser Stufe bei der Erstauslage zählt."""
    if stufe == 1:
        return 1
    if stufe == 14:
        return 11
    return min(stufe, 10)


def handpunkte(karte: str) -> int:
    if ist_joker(karte):
        return 20
    return 11 if rang(karte) == "A" else min(STUFE[rang(karte)], 10)


class Meldung(BaseModel):
    art: Literal["satz", "folge"]
    #: Bei einer Folge von unten nach oben, Joker an ihrem Platz.
    karten: list[str]
    #: Die Stufe der ersten Karte einer Folge (1 heißt: Ass vor der Zwei).
    start: int = 0

    def wert(self) -> int:
        if self.art == "folge":
            return sum(_punkte(self.start + i) for i in range(len(self.karten)))
        echte = [k for k in self.karten if not ist_joker(k)]
        return handpunkte(echte[0]) * len(self.karten)


def _folge(echte: list[str], joker: list[str]) -> Meldung | None:
    if len({farbe(k) for k in echte}) != 1:
        return None
    for ass in (1, 14):
        stufen = sorted(ass if rang(k) == "A" else STUFE[rang(k)] for k in echte)
        if len(set(stufen)) != len(stufen):
            return None
        luecken = stufen[-1] - stufen[0] + 1 - len(stufen)
        if luecken > len(joker):
            continue
        frei = list(joker)
        nach_stufe = {(ass if rang(k) == "A" else STUFE[rang(k)]): k for k in echte}
        reihe = [nach_stufe.get(s) or frei.pop() for s in range(stufen[0], stufen[-1] + 1)]
        start = stufen[0]
        oben = stufen[-1]
        while frei and oben < 14:
            reihe.append(frei.pop())
            oben += 1
        while frei and start > 1:
            reihe.insert(0, frei.pop())
            start -= 1
        if frei:
            continue
        return Meldung(art="folge", karten=reihe, start=start)
    return None


def ordne(karten: list[str]) -> Meldung:
    """Prüft eine Meldung und bringt sie in Ordnung - oder sagt, was nicht stimmt."""
    if len(karten) < 3:
        raise Regelverstoss("Eine Meldung braucht mindestens drei Karten.")
    if len(set(karten)) != len(karten):
        raise Regelverstoss("Eine Karte kommt doppelt vor.")
    echte = [k for k in karten if not ist_joker(k)]
    joker = [k for k in karten if ist_joker(k)]
    if len(echte) < 2:
        raise Regelverstoss("Jede Meldung braucht mindestens zwei echte Karten.")
    if len({rang(k) for k in echte}) == 1:
        if len(karten) > 4 or len({farbe(k) for k in echte}) != len(echte):
            raise Regelverstoss("Ein Satz: drei oder vier gleiche Ränge, jede Farbe einmal.")
        return Meldung(art="satz", karten=echte + joker)
    folge = _folge(echte, joker)
    if folge is None:
        raise Regelverstoss(
            "Das ist weder ein Satz noch eine Folge - eine Folge braucht eine Farbe und eine Reihe."
        )
    return folge


def _anlegen(meldung: Meldung, karte: str) -> Meldung:
    m = meldung.model_copy(deep=True)
    if m.art == "satz":
        echte = [k for k in m.karten if not ist_joker(k)]
        if len(m.karten) >= 4:
            raise Regelverstoss("Der Satz ist schon voll.")
        if not ist_joker(karte) and (
            rang(karte) != rang(echte[0]) or farbe(karte) in {farbe(k) for k in echte}
        ):
            raise Regelverstoss("Die Karte passt nicht an diesen Satz.")
        m.karten.append(karte)
        return m
    oben = m.start + len(m.karten) - 1
    if ist_joker(karte):
        if oben < 14:
            m.karten.append(karte)
        elif m.start > 1:
            m.karten.insert(0, karte)
            m.start -= 1
        else:
            raise Regelverstoss("Die Folge ist schon voll.")
        return m
    echte_farbe = next(farbe(k) for k in m.karten if not ist_joker(k))
    stufen = (1, 14) if rang(karte) == "A" else (STUFE[rang(karte)],)
    if farbe(karte) == echte_farbe:
        if oben + 1 in stufen and oben < 14:
            m.karten.append(karte)
            return m
        if m.start - 1 in stufen and m.start > 1:
            m.karten.insert(0, karte)
            m.start -= 1
            return m
    raise Regelverstoss("Die Karte passt nicht an diese Folge.")


class RommeZustand(BaseModel):
    stapel: list[str]
    ablage: list[str]
    haende: list[list[str]]
    tisch: list[Meldung] = []
    draussen: list[bool] = [False, False]
    dran: int
    beginner: int
    schritt: Literal["ziehen", "handeln"] = "ziehen"
    letztes: tuple[int, str] | None = None


class ZiehenZug(BaseModel):
    art: Literal["ziehen"]
    von: Literal["stapel", "ablage"]


class AuslegenZug(BaseModel):
    art: Literal["auslegen"]
    meldungen: list[list[str]] = Field(min_length=1, max_length=5)


class AnlegenZug(BaseModel):
    art: Literal["anlegen"]
    karte: str
    an: int = Field(ge=0)


class AblegenZug(BaseModel):
    art: Literal["ablegen"]
    karte: str


_ZUG: TypeAdapter[ZiehenZug | AuslegenZug | AnlegenZug | AblegenZug] = TypeAdapter(
    ZiehenZug | AuslegenZug | AnlegenZug | AblegenZug
)


class RommeSicht(BaseModel):
    spiel: Literal["romme"] = "romme"
    hand: list[str] | None
    karten: list[int]
    tisch: list[Meldung]
    ablage: str | None
    stapel: int
    draussen: list[bool]
    dran: int | None
    schritt: Literal["ziehen", "handeln"]
    erstauslage: int = ERSTAUSLAGE
    letztes: tuple[int, str] | None
    #: Am Ende: die Hand des Verlierers.
    rest: list[str] | None


def _nimm(hand: list[str], karten: list[str]) -> None:
    for k in karten:
        if k not in hand:
            raise Regelverstoss("Diese Karte hast du nicht auf der Hand.")
        hand.remove(k)


class Romme(Spiel[RommeZustand]):
    kennung: ClassVar[str] = "romme"
    titel: ClassVar[str] = "Rommé"
    familie = "karten"
    beschreibung: ClassVar[str] = "Sätze und Folgen auslegen, anlegen, als Erster leer sein."
    ziel: ClassVar[str] = "Als Erster alle Karten auslegen, anlegen oder ablegen."
    ablauf: ClassVar[tuple[str, ...]] = (
        (
            "Zieh zuerst eine Karte: vom Stapel oder die oberste der Ablage. Am Ende legst"
            " du eine Karte ab."
        ),
        (
            "Dazwischen darfst du auslegen: Sätze (drei oder vier gleiche Ränge in"
            " verschiedenen Farben) und Folgen (drei oder mehr einer Farbe in Reihe)."
        ),
        "Ein Joker ersetzt jede Karte. Jede Meldung braucht mindestens zwei echte.",
        (
            "Das erste Auslegen muss zusammen 40 Punkte bringen: Ass 11, Bilder 10, sonst"
            " die Augen. Erst danach darfst du an Meldungen anlegen."
        ),
        "Wer leer ist, gewinnt. Der andere zählt seine Hand - ein Joker 20.",
    )
    zustand_typ: ClassVar[type[BaseModel]] = RommeZustand

    def neu(self, beginner: int, zufall: random.Random) -> RommeZustand:
        karten = blatt(ALLE_RAENGE, zufall, joker=JOKER)
        return RommeZustand(
            haende=[karten[:HAND], karten[HAND : 2 * HAND]],
            ablage=[karten[2 * HAND]],
            stapel=karten[2 * HAND + 1 :],
            dran=beginner,
            beginner=beginner,
        )

    def ergebnis(self, zustand: RommeZustand) -> Ergebnis | None:
        for sitz in (1, 2):
            if not zustand.haende[sitz - 1]:
                rest = sum(handpunkte(k) for k in zustand.haende[gegner(sitz) - 1])
                return Ergebnis(gewinner=sitz, grund=f"Der andere bleibt auf {rest} Punkten sitzen")
        return None

    def am_zug(self, zustand: RommeZustand) -> frozenset[int]:
        return frozenset() if self.ergebnis(zustand) else frozenset({zustand.dran})

    def ziehen(
        self, zustand: RommeZustand, sitz: int, zug: Mapping[str, Any], zufall: random.Random
    ) -> RommeZustand:
        gelesen = lies_zug(_ZUG, zug)
        pruefe_dran(self, zustand, sitz)
        z = zustand.model_copy(deep=True)
        hand = z.haende[sitz - 1]
        if isinstance(gelesen, ZiehenZug):
            if z.schritt != "ziehen":
                raise Regelverstoss("Du hast schon gezogen.")
            if gelesen.von == "ablage":
                if not z.ablage:
                    raise Regelverstoss("Die Ablage ist leer.")
                hand.append(z.ablage.pop())
                z.letztes = (sitz, "nimmt die Ablage")
            else:
                nachmischen(z.stapel, z.ablage, zufall)
                if not z.stapel:
                    raise Regelverstoss("Der Stapel ist leer - nimm die Ablage.")
                hand.append(z.stapel.pop())
                z.letztes = (sitz, "zieht vom Stapel")
            z.schritt = "handeln"
            return z
        if z.schritt == "ziehen":
            raise Regelverstoss("Erst eine Karte ziehen.")
        if isinstance(gelesen, AuslegenZug):
            neue = [ordne(m) for m in gelesen.meldungen]
            if not z.draussen[sitz - 1]:
                summe = sum(m.wert() for m in neue)
                if summe < ERSTAUSLAGE:
                    raise Regelverstoss(
                        f"Das erste Auslegen braucht {ERSTAUSLAGE} Punkte - das sind {summe}."
                    )
            _nimm(hand, [k for m in gelesen.meldungen for k in m])
            z.tisch.extend(neue)
            z.draussen[sitz - 1] = True
            anzahl = "eine Meldung" if len(neue) == 1 else f"{len(neue)} Meldungen"
            z.letztes = (sitz, f"legt {anzahl} aus")
            return z
        if isinstance(gelesen, AnlegenZug):
            if not z.draussen[sitz - 1]:
                raise Regelverstoss("Anlegen geht erst, wenn du draußen bist.")
            if gelesen.an >= len(z.tisch):
                raise Regelverstoss("Diese Meldung gibt es nicht.")
            if gelesen.karte not in hand:
                raise Regelverstoss("Diese Karte hast du nicht auf der Hand.")
            z.tisch[gelesen.an] = _anlegen(z.tisch[gelesen.an], gelesen.karte)
            hand.remove(gelesen.karte)
            z.letztes = (sitz, "legt an")
            return z
        _nimm(hand, [gelesen.karte])
        z.ablage.append(gelesen.karte)
        z.letztes = (sitz, "legt ab")
        z.schritt = "ziehen"
        z.dran = gegner(sitz)
        return z

    def sicht(self, zustand: RommeZustand, sitz: int | None) -> RommeSicht:
        ergebnis = self.ergebnis(zustand)
        rest = None
        if ergebnis and ergebnis.gewinner:
            rest = sortiert(zustand.haende[gegner(ergebnis.gewinner) - 1])
        return RommeSicht(
            hand=sortiert(zustand.haende[sitz - 1]) if sitz else None,
            karten=[len(h) for h in zustand.haende],
            tisch=zustand.tisch,
            ablage=zustand.ablage[-1] if zustand.ablage else None,
            stapel=len(zustand.stapel),
            draussen=zustand.draussen,
            dran=None if ergebnis else zustand.dran,
            schritt=zustand.schritt,
            letztes=zustand.letztes,
            rest=rest,
        )


ROMME = Romme()
