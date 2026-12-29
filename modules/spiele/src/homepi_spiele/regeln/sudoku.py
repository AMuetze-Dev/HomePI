"""Sudoku zu zweit.

Ein Raetsel mit genau einer Loesung, das beide gemeinsam ausfuellen - jeder
auf seinem Handy, gleichzeitig. Wer was eingetragen hat, ist zu sehen;
Notizen (kleine Kandidaten) teilen sich beide.

Doppelte Zahlen in Zeile, Spalte oder Block zeigt die Sicht sofort - das
verraet nichts ueber die Loesung. ``pruefen`` markiert dagegen, was falsch
ist, und wird gezaehlt.

Das Raetsel entsteht beim Start: ein volles Gitter durch Rueckverfolgung,
dann so lange Zahlen weg, wie die Loesung eindeutig bleibt.
"""

from __future__ import annotations

import random
from collections.abc import Mapping
from typing import Any, ClassVar, Literal

from pydantic import BaseModel, Field, TypeAdapter

from . import Ergebnis, Regelverstoss, Spiel, Stufe, lies_zug

#: Bis hierhin werden Zahlen weggenommen, solange die Loesung eindeutig bleibt.
VORGABEN_ZIEL = 28
#: Je Stufe: so viele Zahlen bleiben stehen. 0 heisst: so wenige wie moeglich.
VORGABEN: dict[Stufe, int] = {"leicht": 38, "mittel": VORGABEN_ZIEL, "schwer": 0}
STUFEN_TEXT: dict[Stufe, str] = {
    "leicht": "38 Zahlen stehen schon da.",
    "mittel": "28 Zahlen stehen da - der Klassiker.",
    "schwer": "So wenige Zahlen wie möglich, meist um die 24.",
}

_ZEILE = [i // 9 for i in range(81)]
_SPALTE = [i % 9 for i in range(81)]
_BLOCK = [(i // 27) * 3 + (i % 9) // 3 for i in range(81)]
_NACHBARN = [
    frozenset(
        j
        for j in range(81)
        if j != i and (_ZEILE[j] == _ZEILE[i] or _SPALTE[j] == _SPALTE[i] or _BLOCK[j] == _BLOCK[i])
    )
    for i in range(81)
]
_ALLE = 0b1111111110


def loesungen(
    gitter: list[int], hoechstens: int, zufall: random.Random | None = None
) -> list[list[int]]:
    """Bis zu ``hoechstens`` Loesungen - mit Bitmasken und dem engsten Feld zuerst."""
    zeilen = [0] * 9
    spalten = [0] * 9
    bloecke = [0] * 9
    feld = list(gitter)
    for i, v in enumerate(feld):
        if v:
            bit = 1 << v
            if zeilen[_ZEILE[i]] & bit or spalten[_SPALTE[i]] & bit or bloecke[_BLOCK[i]] & bit:
                return []
            zeilen[_ZEILE[i]] |= bit
            spalten[_SPALTE[i]] |= bit
            bloecke[_BLOCK[i]] |= bit
    gefunden: list[list[int]] = []

    def suche() -> bool:
        bestes, beste_frei = -1, 0
        anzahl = 10
        for i in range(81):
            if feld[i]:
                continue
            frei = _ALLE & ~(zeilen[_ZEILE[i]] | spalten[_SPALTE[i]] | bloecke[_BLOCK[i]])
            n = bin(frei).count("1")
            if n < anzahl:
                bestes, beste_frei, anzahl = i, frei, n
                if n <= 1:
                    break
        if bestes < 0:
            gefunden.append(list(feld))
            return len(gefunden) >= hoechstens
        if anzahl == 0:
            return False
        werte = [v for v in range(1, 10) if beste_frei & (1 << v)]
        if zufall is not None:
            zufall.shuffle(werte)
        z, s, b = _ZEILE[bestes], _SPALTE[bestes], _BLOCK[bestes]
        for v in werte:
            bit = 1 << v
            feld[bestes] = v
            zeilen[z] |= bit
            spalten[s] |= bit
            bloecke[b] |= bit
            if suche():
                return True
            zeilen[z] &= ~bit
            spalten[s] &= ~bit
            bloecke[b] &= ~bit
        feld[bestes] = 0
        return False

    suche()
    return gefunden


def raetsel(zufall: random.Random, ziel: int = VORGABEN_ZIEL) -> tuple[list[int], list[int]]:
    voll = loesungen([0] * 81, 1, zufall)[0]
    gitter = list(voll)
    reihenfolge = list(range(81))
    zufall.shuffle(reihenfolge)
    for i in reihenfolge:
        if sum(1 for v in gitter if v) <= ziel:
            break
        alt = gitter[i]
        gitter[i] = 0
        if len(loesungen(gitter, 2)) != 1:
            gitter[i] = alt
    return gitter, voll


class SudokuZustand(BaseModel):
    vorgabe: list[int]
    loesung: list[int]
    eintraege: list[int]
    #: Wer zuletzt in das Feld geschrieben hat: 1, 2 oder 0.
    von: list[int]
    notizen: list[list[int]]
    markiert: list[int] = Field(default_factory=list)
    pruefungen: int = 0
    aufgedeckt: bool = False


class Eintragen(BaseModel):
    art: Literal["eintragen", "notiz"]
    feld: int = Field(ge=0, lt=81)
    zahl: int = Field(ge=0, le=9)


class Pruefen(BaseModel):
    art: Literal["pruefen"]


_ZUG: TypeAdapter[Eintragen | Pruefen] = TypeAdapter(Eintragen | Pruefen)


class SudokuSicht(BaseModel):
    spiel: Literal["sudoku"] = "sudoku"
    vorgabe: list[int]
    eintraege: list[int]
    von: list[int]
    notizen: list[list[int]]
    #: Felder, deren Zahl in Zeile, Spalte oder Block doppelt vorkommt.
    konflikte: list[int]
    markiert: list[int]
    pruefungen: int
    offen: int
    #: Erst am Ende.
    loesung: list[int] | None


def _wert(z: SudokuZustand, i: int) -> int:
    return z.vorgabe[i] or z.eintraege[i]


def _geloest(z: SudokuZustand) -> bool:
    return all(_wert(z, i) == z.loesung[i] for i in range(81))


class Sudoku(Spiel[SudokuZustand]):
    kennung: ClassVar[str] = "sudoku"
    titel: ClassVar[str] = "Sudoku zu zweit"
    familie = "raten"
    beschreibung: ClassVar[str] = "Ein Rätsel, zwei Handys, jeder trägt ein."
    ziel: ClassVar[str] = "Gemeinsam das Rätsel lösen."
    ablauf: ClassVar[tuple[str, ...]] = (
        (
            "In jede Zeile, jede Spalte und jedes der neun Kästchen gehören die Zahlen 1 "
            "bis 9 - jede genau einmal."
        ),
        "Beide tragen gleichzeitig ein. Mit Notiz merkst du dir kleine Kandidaten.",
        (
            "Doppelte Zahlen werden sofort markiert. Fehler zeigen deckt auf, was nicht "
            "zur Lösung passt."
        ),
    )
    zustand_typ: ClassVar[type[BaseModel]] = SudokuZustand
    modus = "gemeinsam"
    stufen = STUFEN_TEXT

    def neu(self, beginner: int, zufall: random.Random) -> SudokuZustand:
        return self.neu_auf("mittel", beginner, zufall)

    def neu_auf(self, stufe: Stufe, beginner: int, zufall: random.Random) -> SudokuZustand:
        vorgabe, loesung = raetsel(zufall, VORGABEN[stufe])
        return SudokuZustand(
            vorgabe=vorgabe,
            loesung=loesung,
            eintraege=[0] * 81,
            von=[0] * 81,
            notizen=[[] for _ in range(81)],
        )

    def ergebnis(self, zustand: SudokuZustand) -> Ergebnis | None:
        if _geloest(zustand):
            return Ergebnis(gewinner=None, grund="Sudoku gelöst", gemeinsam=True, geschafft=True)
        if zustand.aufgedeckt:
            return Ergebnis(gewinner=None, grund="Aufgelöst", gemeinsam=True)
        return None

    def am_zug(self, zustand: SudokuZustand) -> frozenset[int]:
        return frozenset() if self.ergebnis(zustand) else frozenset({1, 2})

    def aufloesen(self, zustand: SudokuZustand) -> SudokuZustand:
        return zustand.model_copy(update={"aufgedeckt": True})

    def ziehen(
        self, zustand: SudokuZustand, sitz: int, zug: Mapping[str, Any], zufall: random.Random
    ) -> SudokuZustand:
        z_ = lies_zug(_ZUG, zug)
        if self.ergebnis(zustand) is not None:
            raise Regelverstoss("Die Partie ist vorbei.")
        z = zustand.model_copy(deep=True)
        if isinstance(z_, Pruefen):
            z.markiert = [i for i in range(81) if z.eintraege[i] and z.eintraege[i] != z.loesung[i]]
            z.pruefungen += 1
            return z
        if z.vorgabe[z_.feld]:
            raise Regelverstoss("Das ist eine Vorgabe - die bleibt stehen.")
        if z_.art == "notiz":
            if z_.zahl == 0:
                z.notizen[z_.feld] = []
            elif z_.zahl in z.notizen[z_.feld]:
                z.notizen[z_.feld].remove(z_.zahl)
            else:
                z.notizen[z_.feld] = sorted([*z.notizen[z_.feld], z_.zahl])
            return z
        z.eintraege[z_.feld] = z_.zahl
        z.von[z_.feld] = sitz if z_.zahl else 0
        if z_.feld in z.markiert:
            z.markiert.remove(z_.feld)
        if z_.zahl:
            # Eine eingetragene Zahl raeumt sie aus den Notizen der Nachbarn.
            for j in _NACHBARN[z_.feld]:
                if z_.zahl in z.notizen[j]:
                    z.notizen[j].remove(z_.zahl)
        return z

    def sicht(self, zustand: SudokuZustand, sitz: int | None) -> SudokuSicht:
        konflikte = sorted(
            i
            for i in range(81)
            if _wert(zustand, i)
            and any(_wert(zustand, j) == _wert(zustand, i) for j in _NACHBARN[i])
        )
        vorbei = self.ergebnis(zustand) is not None
        return SudokuSicht(
            vorgabe=zustand.vorgabe,
            eintraege=zustand.eintraege,
            von=zustand.von,
            notizen=zustand.notizen,
            konflikte=konflikte,
            markiert=zustand.markiert,
            pruefungen=zustand.pruefungen,
            offen=sum(1 for i in range(81) if not _wert(zustand, i)),
            loesung=zustand.loesung if vorbei else None,
        )


SUDOKU = Sudoku()
