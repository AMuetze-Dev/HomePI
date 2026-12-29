"""Memory - Paare aufdecken, ganz ohne Lesen.

Die Karten zeigen Bilder; welches Bild zu welcher Nummer gehört, weiß nur
die Oberfläche. Wer zwei gleiche aufdeckt, behält sie und ist noch einmal
dran. Passen sie nicht, bleiben beide offen liegen, bis der Nächste tippt -
so sieht jeder in Ruhe, was da lag, und niemand muss auf eine Uhr warten.

- **Memory:** 16, 36 oder 48 Karten, gegeneinander. Wer mehr Paare hat, gewinnt.
- **Kleines Memory:** 16 Karten - für Kinder und für zwischendurch.
- **Memory allein:** ebenso groß, gezählt werden die Züge.
"""

from __future__ import annotations

import random
from collections.abc import Mapping
from typing import Any, ClassVar, Literal

from pydantic import BaseModel, Field, TypeAdapter

from . import Ergebnis, Regelverstoss, Spiel, Stufe, gegner, lies_zug

#: So viele Bilder kennt die Oberfläche - mehr Paare gibt es nicht.
MOTIVE = 24

#: Je Stufe: Paare und Spalten.
GROESSEN: dict[Stufe, tuple[int, int]] = {"leicht": (8, 4), "mittel": (18, 6), "schwer": (24, 6)}
STUFEN_TEXT: dict[Stufe, str] = {
    "leicht": "16 Karten - schnell gespielt.",
    "mittel": "36 Karten.",
    "schwer": "48 Karten - alle Bilder, die es gibt.",
}


class MemoryZustand(BaseModel):
    spalten: int
    #: Je Feld die Nummer des Bildes.
    karten: list[int]
    #: Je Feld, wer das Paar gefunden hat; 0 heißt: liegt noch.
    besitzer: list[int]
    #: Gerade aufgedeckt - eine Karte, oder zwei, die nicht zusammenpassen.
    offen: list[int] = Field(default_factory=list)
    dran: int
    #: Je zwei aufgedeckte Karten ein Zug.
    zuege: int = 0
    allein: bool = False
    aufgegeben: bool = False


class Aufdecken(BaseModel):
    art: Literal["aufdecken"]
    feld: int = Field(ge=0)


_ZUG: TypeAdapter[Aufdecken] = TypeAdapter(Aufdecken)


class MemorySicht(BaseModel):
    spiel: Literal["memory"] = "memory"
    spalten: int
    #: Das Bild, wo es zu sehen ist - gefunden oder gerade aufgedeckt.
    karten: list[int | None]
    besitzer: list[int]
    offen: list[int]
    dran: int | None
    #: Gefundene Paare von Platz 1 und 2.
    paare: list[int]
    zuege: int
    allein: bool


class _Memory(Spiel[MemoryZustand]):
    familie = "raten"
    zustand_typ: ClassVar[type[BaseModel]] = MemoryZustand
    paare: ClassVar[int]
    spalten: ClassVar[int]

    def neu(self, beginner: int, zufall: random.Random) -> MemoryZustand:
        return self._legen(self.paare, self.spalten, beginner, zufall)

    def neu_auf(self, stufe: Stufe, beginner: int, zufall: random.Random) -> MemoryZustand:
        if not self.stufen:
            return self.neu(beginner, zufall)
        return self._legen(*GROESSEN[stufe], beginner, zufall)

    def _legen(
        self, paare: int, spalten: int, beginner: int, zufall: random.Random
    ) -> MemoryZustand:
        motive = zufall.sample(range(MOTIVE), paare)
        karten = motive * 2
        zufall.shuffle(karten)
        return MemoryZustand(
            spalten=spalten,
            karten=karten,
            besitzer=[0] * len(karten),
            dran=beginner,
            allein=self.modus == "einzel",
        )

    def ergebnis(self, zustand: MemoryZustand) -> Ergebnis | None:
        if zustand.allein:
            if zustand.aufgegeben:
                return Ergebnis(gewinner=None, grund="Aufgegeben", gemeinsam=True)
            if all(zustand.besitzer):
                return Ergebnis(
                    gewinner=None,
                    grund=f"Alle Paare in {zustand.zuege} Zügen",
                    gemeinsam=True,
                    geschafft=True,
                )
            return None
        if not all(zustand.besitzer):
            return None
        eins, zwei = (zustand.besitzer.count(p) // 2 for p in (1, 2))
        if eins == zwei:
            return Ergebnis(gewinner=None, grund=f"{eins} zu {zwei} Paare")
        return Ergebnis(
            gewinner=1 if eins > zwei else 2, grund=f"{max(eins, zwei)} zu {min(eins, zwei)} Paare"
        )

    def am_zug(self, zustand: MemoryZustand) -> frozenset[int]:
        return frozenset() if self.ergebnis(zustand) else frozenset({zustand.dran})

    def aufloesen(self, zustand: MemoryZustand) -> MemoryZustand:
        return zustand.model_copy(update={"aufgegeben": True})

    def ziehen(
        self, zustand: MemoryZustand, sitz: int, zug: Mapping[str, Any], zufall: random.Random
    ) -> MemoryZustand:
        feld = lies_zug(_ZUG, zug).feld
        if self.ergebnis(zustand) is not None:
            raise Regelverstoss("Die Partie ist vorbei.")
        if sitz != zustand.dran:
            raise Regelverstoss(
                "Das ist nicht dein Spiel - du schaust zu."
                if zustand.allein
                else "Du bist nicht dran."
            )
        if feld >= len(zustand.karten):
            raise Regelverstoss("Diese Karte gibt es nicht.")
        z = zustand.model_copy(deep=True)
        if len(z.offen) == 2:
            # Das letzte Paar passte nicht: Es wird umgedreht, bevor es weitergeht.
            z.offen = []
        if z.besitzer[feld]:
            raise Regelverstoss("Dieses Paar ist schon gefunden.")
        if feld in z.offen:
            raise Regelverstoss("Die Karte ist schon offen.")
        z.offen.append(feld)
        if len(z.offen) < 2:
            return z
        z.zuege += 1
        erste, zweite = z.offen
        if z.karten[erste] == z.karten[zweite]:
            z.besitzer[erste] = z.besitzer[zweite] = sitz
            z.offen = []
        elif not z.allein:
            z.dran = gegner(sitz)
        return z

    def sicht(self, zustand: MemoryZustand, sitz: int | None) -> MemorySicht:
        sichtbar = set(zustand.offen)
        vorbei = self.ergebnis(zustand) is not None
        return MemorySicht(
            spalten=zustand.spalten,
            karten=[
                k if zustand.besitzer[i] or i in sichtbar or zustand.aufgegeben else None
                for i, k in enumerate(zustand.karten)
            ],
            besitzer=zustand.besitzer,
            offen=zustand.offen,
            dran=None if vorbei else zustand.dran,
            paare=[zustand.besitzer.count(p) // 2 for p in (1, 2)],
            zuege=zustand.zuege,
            allein=zustand.allein,
        )


_ABLAUF = (
    "Alle Karten liegen verdeckt. Tipp zwei an - sie drehen sich um.",
    "Zwei gleiche Bilder: Das Paar gehört dir, und du bist noch einmal dran.",
    "Zwei verschiedene: Sie bleiben kurz offen - merk sie dir gut.",
)


class Memory(_Memory):
    kennung: ClassVar[str] = "memory"
    titel: ClassVar[str] = "Memory"
    modus = "duell"
    paare: ClassVar[int] = 18
    spalten: ClassVar[int] = 6
    stufen = STUFEN_TEXT
    beschreibung: ClassVar[str] = "Paare aufdecken und merken, wo was lag. Ganz ohne Lesen."
    ziel: ClassVar[str] = "Mehr Paare finden als der andere."
    ablauf: ClassVar[tuple[str, ...]] = (
        *_ABLAUF,
        "Dann ist der andere dran. Sind alle Paare weg, gewinnt, wer mehr hat.",
    )


class KleinesMemory(_Memory):
    kennung: ClassVar[str] = "memoryklein"
    titel: ClassVar[str] = "Kleines Memory"
    modus = "duell"
    paare: ClassVar[int] = 8
    spalten: ClassVar[int] = 4
    beschreibung: ClassVar[str] = "16 große Karten - genau richtig für Kinder."
    ziel: ClassVar[str] = "Mehr Paare finden als der andere."
    ablauf: ClassVar[tuple[str, ...]] = (
        *_ABLAUF,
        "Dann ist der andere dran. Sind alle Paare weg, gewinnt, wer mehr hat.",
    )


class MemoryAllein(_Memory):
    kennung: ClassVar[str] = "memoryallein"
    titel: ClassVar[str] = "Memory allein"
    modus = "einzel"
    paare: ClassVar[int] = 18
    spalten: ClassVar[int] = 6
    stufen = STUFEN_TEXT
    beschreibung: ClassVar[str] = "Alle Paare finden - in möglichst wenigen Zügen."
    ziel: ClassVar[str] = "Alle Paare mit möglichst wenigen Zügen finden."
    ablauf: ClassVar[tuple[str, ...]] = (
        *_ABLAUF,
        "Gezählt wird jedes Mal, wenn du zwei Karten aufdeckst.",
    )


MEMORY = Memory()
MEMORY_KLEIN = KleinesMemory()
MEMORY_ALLEIN = MemoryAllein()

__all__ = ["MEMORY", "MEMORY_ALLEIN", "MEMORY_KLEIN", "MOTIVE", "MemorySicht", "MemoryZustand"]
