"""Blackjack - beide gegen die Bank, und am Ende zählen die Chips.

Jeder setzt, bekommt zwei Karten und versucht, näher an 21 zu kommen als
die Bank, ohne darüber zu gehen. Gegeneinander gespielt wird über die
Chips: Nach acht Runden gewinnt, wer mehr hat - oder sofort, wenn der
andere pleite ist. Beide spielen gleichzeitig, jeder seine eigene Hand.

Werte: 2 bis 10 wie aufgedruckt, Bube, Dame und König zählen 10, das Ass 11
oder 1 - was besser passt. Die Bank zieht bis mindestens 17. Ein Black
Jack (Ass und Zehner als erste zwei Karten) zahlt 3 zu 2, sonst zahlt ein
Sieg den Einsatz. Gleichstand mit der Bank: Der Einsatz bleibt.
"""

from __future__ import annotations

import random
from collections.abc import Mapping
from typing import Any, ClassVar, Literal

from pydantic import BaseModel, TypeAdapter

from . import Ergebnis, Regelverstoss, Spiel, lies_zug
from .karten import ALLE_RAENGE, FARBEN, rang

START = 100
RUNDEN = 8
EINSAETZE = (10, 20, 50)

Status = Literal["setzt", "spielt", "steht", "ueber", "blackjack"]


def _neuer_stapel(zufall: random.Random) -> list[str]:
    """Zwei Blätter, frisch gemischt - jede Runde neu, so zählt niemand mit."""
    karten = [f"{f}-{r}" for _ in range(2) for f in FARBEN for r in ALLE_RAENGE]
    zufall.shuffle(karten)
    return karten


def wert(hand: list[str]) -> tuple[int, bool]:
    """Der Wert der Hand und ob ein Ass gerade als 11 zählt."""
    summe, asse = 0, 0
    for karte in hand:
        r = rang(karte)
        if r == "A":
            summe, asse = summe + 11, asse + 1
        elif r in ("B", "D", "K"):
            summe += 10
        else:
            summe += int(r)
    while summe > 21 and asse:
        summe, asse = summe - 10, asse - 1
    return summe, asse > 0


def _natur(hand: list[str]) -> bool:
    return len(hand) == 2 and wert(hand)[0] == 21


class BJZustand(BaseModel):
    stapel: list[str]
    bank: list[str] = []
    haende: list[list[str]] = [[], []]
    einsatz: list[int] = [0, 0]
    status: list[Status] = ["setzt", "setzt"]
    chips: list[int] = [START, START]
    #: Was die letzte Runde jedem gebracht hat.
    gewinn: list[int] = [0, 0]
    phase: Literal["setzen", "spielen", "auswertung"] = "setzen"
    runde: int = 1
    runden: int = RUNDEN
    beginner: int


class SetzenZug(BaseModel):
    art: Literal["setzen"]
    einsatz: int


class HandZug(BaseModel):
    art: Literal["karte", "stehen", "doppeln", "weiter"]


_ZUG: TypeAdapter[SetzenZug | HandZug] = TypeAdapter(SetzenZug | HandZug)


class BJSicht(BaseModel):
    spiel: Literal["blackjack"] = "blackjack"
    #: Die zweite Karte der Bank bleibt verdeckt, solange gespielt wird.
    bank: list[str | None]
    bank_wert: int | None
    haende: list[list[str]]
    werte: list[int]
    einsatz: list[int]
    status: list[Status]
    chips: list[int]
    gewinn: list[int]
    phase: Literal["setzen", "spielen", "auswertung"]
    runde: int
    runden: int
    einsaetze: list[int]
    #: Wer gerade etwas tun kann.
    am_zug: list[int]
    darf_doppeln: bool


class Blackjack(Spiel[BJZustand]):
    kennung: ClassVar[str] = "blackjack"
    titel: ClassVar[str] = "Blackjack"
    familie = "karten"
    beschreibung: ClassVar[str] = "Beide gegen die Bank - wer nach acht Runden mehr Chips hat."
    ziel: ClassVar[str] = "Nach acht Runden mehr Chips haben als der andere."
    ablauf: ClassVar[tuple[str, ...]] = (
        "Jeder hat 100 Chips und setzt 10, 20 oder 50. Dann gibt es zwei Karten.",
        "Ziel: näher an 21 als die Bank - ohne darüber. Bilder zählen 10, das Ass 1 oder 11.",
        "Karte: noch eine. Stehen: aufhören. Verdoppeln: doppelter Einsatz, genau eine Karte.",
        "Über 21 ist verloren. Dann zieht die Bank, bis sie mindestens 17 hat.",
        "Näher dran gewinnt den Einsatz, ein Black Jack (Ass + Zehner) sogar das Anderthalbfache.",
        "Nach acht Runden gewinnt, wer mehr Chips hat. Wer pleite ist, verliert sofort.",
    )
    zustand_typ: ClassVar[type[BaseModel]] = BJZustand

    def neu(self, beginner: int, zufall: random.Random) -> BJZustand:
        return BJZustand(stapel=_neuer_stapel(zufall), beginner=beginner)

    def ergebnis(self, zustand: BJZustand) -> Ergebnis | None:
        if zustand.phase != "auswertung":
            return None
        a, b = zustand.chips
        pleite = 0 in zustand.chips
        if not pleite and zustand.runde < zustand.runden:
            return None
        if a == b:
            return Ergebnis(gewinner=None, grund=f"Beide {a} Chips")
        sieger = 1 if a > b else 2
        if pleite:
            return Ergebnis(gewinner=sieger, grund="Der andere hat keine Chips mehr")
        return Ergebnis(gewinner=sieger, grund=f"{max(a, b)} zu {min(a, b)} Chips")

    def _am_zug(self, z: BJZustand) -> list[int]:
        if z.phase == "setzen":
            return [s for s in (1, 2) if z.status[s - 1] == "setzt"]
        if z.phase == "spielen":
            return [s for s in (1, 2) if z.status[s - 1] == "spielt"]
        return [1, 2]

    def am_zug(self, zustand: BJZustand) -> frozenset[int]:
        if self.ergebnis(zustand) is not None:
            return frozenset()
        return frozenset(self._am_zug(zustand))

    def _karte(self, z: BJZustand) -> str:
        return z.stapel.pop(0)

    def _austeilen(self, z: BJZustand) -> None:
        for _ in range(2):
            for i in (0, 1):
                z.haende[i].append(self._karte(z))
        z.bank = [self._karte(z), self._karte(z)]
        z.status = ["blackjack" if _natur(h) else "spielt" for h in z.haende]
        z.phase = "spielen"
        self._vielleicht_bank(z)

    def _vielleicht_bank(self, z: BJZustand) -> None:
        if any(s == "spielt" for s in z.status):
            return
        # Wer noch im Spiel ist, wartet auf die Bank; sind alle drüber, zieht sie nicht.
        if any(s in ("steht", "blackjack") for s in z.status):
            while wert(z.bank)[0] < 17:
                z.bank.append(self._karte(z))
        bank, _ = wert(z.bank)
        bank_natur = _natur(z.bank)
        for i in (0, 1):
            hand, einsatz, status = z.haende[i], z.einsatz[i], z.status[i]
            punkte, _ = wert(hand)
            if status == "ueber":
                plus = -einsatz
            elif status == "blackjack":
                plus = 0 if bank_natur else einsatz * 3 // 2
            elif bank_natur or (bank <= 21 and bank > punkte):
                plus = -einsatz
            elif bank > 21 or punkte > bank:
                plus = einsatz
            else:
                plus = 0
            z.gewinn[i] = plus
            z.chips[i] = max(0, z.chips[i] + plus)
        z.phase = "auswertung"

    def ziehen(
        self, zustand: BJZustand, sitz: int, zug: Mapping[str, Any], zufall: random.Random
    ) -> BJZustand:
        gelesen = lies_zug(_ZUG, zug)
        if self.ergebnis(zustand) is not None:
            raise Regelverstoss("Die Partie ist vorbei.")
        if sitz not in (1, 2):
            raise Regelverstoss("Du spielst bei dieser Partie nicht mit.")
        z = zustand.model_copy(deep=True)
        i = sitz - 1
        if gelesen.art == "weiter":
            if z.phase != "auswertung":
                raise Regelverstoss("Die Runde läuft noch.")
            z.runde += 1
            z.stapel = _neuer_stapel(zufall)
            z.bank, z.haende, z.einsatz = [], [[], []], [0, 0]
            z.status, z.gewinn, z.phase = ["setzt", "setzt"], [0, 0], "setzen"
            return z
        if isinstance(gelesen, SetzenZug):
            if z.phase != "setzen" or z.status[i] != "setzt":
                raise Regelverstoss("Gesetzt wird zu Beginn der Runde.")
            erlaubt = [e for e in EINSAETZE if e <= z.chips[i]] or [z.chips[i]]
            if gelesen.einsatz not in erlaubt:
                raise Regelverstoss(
                    f"Einsatz: {', '.join(map(str, erlaubt))} - mehr Chips hast du nicht."
                )
            z.einsatz[i] = gelesen.einsatz
            z.status[i] = "spielt"
            if all(e > 0 for e in z.einsatz):
                self._austeilen(z)
            return z
        if z.phase != "spielen":
            raise Regelverstoss("Erst setzen beide ihren Einsatz.")
        if z.status[i] != "spielt":
            raise Regelverstoss("Deine Hand ist fertig - jetzt ist der andere dran.")
        if gelesen.art == "karte":
            z.haende[i].append(self._karte(z))
            punkte, _ = wert(z.haende[i])
            if punkte > 21:
                z.status[i] = "ueber"
            elif punkte == 21:
                z.status[i] = "steht"
        elif gelesen.art == "stehen":
            z.status[i] = "steht"
        else:
            if len(z.haende[i]) != 2:
                raise Regelverstoss("Verdoppeln geht nur mit den ersten zwei Karten.")
            if z.chips[i] < 2 * z.einsatz[i]:
                raise Regelverstoss("Für den doppelten Einsatz reichen deine Chips nicht.")
            z.einsatz[i] *= 2
            z.haende[i].append(self._karte(z))
            z.status[i] = "ueber" if wert(z.haende[i])[0] > 21 else "steht"
        self._vielleicht_bank(z)
        return z

    def sicht(self, zustand: BJZustand, sitz: int | None) -> BJSicht:
        verdeckt = zustand.phase == "spielen"
        bank: list[str | None] = list(zustand.bank)
        if verdeckt and len(bank) > 1:
            bank[1] = None
        i = (sitz or 0) - 1
        darf = (
            sitz in (1, 2)
            and zustand.phase == "spielen"
            and zustand.status[i] == "spielt"
            and len(zustand.haende[i]) == 2
            and zustand.chips[i] >= 2 * zustand.einsatz[i]
        )
        laeuft = self.ergebnis(zustand) is None
        return BJSicht(
            bank=bank,
            bank_wert=wert([k for k in bank if k])[0] if bank else None,
            haende=zustand.haende,
            werte=[wert(h)[0] for h in zustand.haende],
            einsatz=zustand.einsatz,
            status=zustand.status,
            chips=zustand.chips,
            gewinn=zustand.gewinn,
            phase=zustand.phase,
            runde=zustand.runde,
            runden=zustand.runden,
            einsaetze=(
                [e for e in EINSAETZE if e <= zustand.chips[i]] or [zustand.chips[i]]
                if sitz in (1, 2)
                else []
            ),
            am_zug=self._am_zug(zustand) if laeuft else [],
            darf_doppeln=bool(darf),
        )


BLACKJACK = Blackjack()
