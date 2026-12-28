"""Spiele des Tages: dasselbe Rätsel für beide, jeder spielt, wann er will.

Ein Tagesduell legt ein Rätsel, das es allein schon gibt, zweimal hin - für
jeden Platz eine eigene Kopie desselben Rätsels (der Dienst mischt mit dem
Datum, ``tagesgebunden``). Wer morgens im Zug spielt, tritt gegen die an,
die abends auf dem Sofa spielt.

Vor dem „Los" sieht man nichts vom Rätsel; ab da läuft die eigene Uhr
(die Zeit kommt vom Server, ``zeitgebunden``). Je nach Spiel gewinnt die
kürzere Zeit oder die geringere Zahl an Zügen. Wer es nicht schafft,
verliert gegen jeden, der es schafft. Vom anderen sieht man, ob er schon
gespielt hat und mit welchem Ergebnis - sein Brett erst nie.
"""

from __future__ import annotations

import datetime as dt
import random
from collections.abc import Mapping
from typing import Any, ClassVar, Literal

from pydantic import BaseModel

from . import Ergebnis, Modus, Regelverstoss, Spiel
from .allein import CODE_ALLEIN, KREUZWORT_ALLEIN, SUDOKU_ALLEIN
from .memory import _ABLAUF as MEMORY_ABLAUF
from .memory import _Memory
from .raetsel import NONOGRAMM, SCHIEBEPUZZLE

#: So spielt jeder im Rätsel dahinter.
INNEN = 1

Wertung = Literal["zeit", "zuege"]


class TagesZustand(BaseModel):
    #: Je Platz der Zustand des Rätsels dahinter.
    innen: list[dict[str, Any]]
    start: list[dt.datetime | None] = [None, None]
    ende: list[dt.datetime | None] = [None, None]
    zuege: list[int] = [0, 0]


class TagesTeil(BaseModel):
    """Was ein Platz gespielt hat - aufgehoben unter seinem Namen."""

    innen: dict[str, Any]
    start: dt.datetime | None
    ende: dt.datetime | None
    zuege: int


class TagesSicht(BaseModel):
    spiel: Literal["tagesduell"] = "tagesduell"
    kennung: str
    wertung: Wertung
    #: Die eigene Sicht des Rätsels - erst nach dem Los, nie die des anderen.
    innen: dict[str, Any] | None
    #: Wann die eigene Uhr lief; für den anderen bleibt es verborgen.
    start: dt.datetime | None
    gestartet: list[bool]
    fertig: list[bool]
    geschafft: list[bool | None]
    #: Sekunden ab Los, sobald einer fertig ist.
    dauer: list[float | None]
    zuege: list[int | None]


def dauer(sekunden: float) -> str:
    ganz = round(sekunden)
    return f"{ganz // 60}:{ganz % 60:02d}"


class _Tagesduell(Spiel[TagesZustand]):
    modus: ClassVar[Modus] = "duell"
    tagesgebunden: ClassVar[bool] = True
    zeitgebunden: ClassVar[bool] = True
    zustand_typ: ClassVar[type[BaseModel]] = TagesZustand
    innen: ClassVar[Spiel[Any]]
    wertung: ClassVar[Wertung] = "zeit"

    def _innen(self, z: TagesZustand, sitz: int) -> Any:
        return self.innen.laden(z.innen[sitz - 1])

    def _eigenes(self, z: TagesZustand, sitz: int) -> Ergebnis | None:
        return self.innen.ergebnis(self._innen(z, sitz))

    def _wert(self, z: TagesZustand, sitz: int) -> float:
        if self.wertung == "zuege":
            return z.zuege[sitz - 1]
        start, ende = z.start[sitz - 1], z.ende[sitz - 1]
        return (ende - start).total_seconds() if start and ende else 0.0

    def _text(self, wert: float) -> str:
        return dauer(wert) if self.wertung == "zeit" else str(int(wert))

    def neu(self, beginner: int, zufall: random.Random) -> TagesZustand:
        raetsel = self.innen.neu(INNEN, zufall).model_dump(mode="json")
        return TagesZustand(innen=[raetsel, dict(raetsel)])

    def ergebnis(self, zustand: TagesZustand) -> Ergebnis | None:
        eigene = [self._eigenes(zustand, s) for s in (1, 2)]
        if any(e is None for e in eigene):
            return None
        geschafft = [bool(e and e.geschafft) for e in eigene]
        if not any(geschafft):
            return Ergebnis(gewinner=None, grund="Keiner hat es geschafft")
        if geschafft[0] != geschafft[1]:
            sieger = 1 if geschafft[0] else 2
            return Ergebnis(gewinner=sieger, grund="Nur einer hat es geschafft")
        a, b = self._wert(zustand, 1), self._wert(zustand, 2)
        einheit = "" if self.wertung == "zeit" else " Züge"
        if self._text(a) == self._text(b):
            return Ergebnis(gewinner=None, grund=f"Beide {self._text(a)}{einheit}")
        sieger = 1 if a < b else 2
        schnell, langsam = sorted((a, b))
        return Ergebnis(
            gewinner=sieger, grund=f"{self._text(schnell)} gegen {self._text(langsam)}{einheit}"
        )

    def am_zug(self, zustand: TagesZustand) -> frozenset[int]:
        return frozenset(s for s in (1, 2) if self._eigenes(zustand, s) is None)

    def ziehen(
        self, zustand: TagesZustand, sitz: int, zug: Mapping[str, Any], zufall: random.Random
    ) -> TagesZustand:
        if sitz not in (1, 2):
            raise Regelverstoss("Du spielst bei dieser Partie nicht mit.")
        roh = zug.get("jetzt")
        if not isinstance(roh, str):
            raise Regelverstoss("Ohne Uhr geht es nicht.")
        jetzt = dt.datetime.fromisoformat(roh)
        if self._eigenes(zustand, sitz) is not None:
            raise Regelverstoss("Du bist schon fertig - jetzt ist der andere dran.")
        z = zustand.model_copy(deep=True)
        if zug.get("art") == "los":
            if z.start[sitz - 1] is not None:
                raise Regelverstoss("Deine Uhr läuft schon.")
            z.start[sitz - 1] = jetzt
            return z
        if z.start[sitz - 1] is None:
            raise Regelverstoss("Erst auf Los tippen - dann läuft deine Uhr.")
        innen_zug = {k: v for k, v in zug.items() if k != "jetzt"}
        neu = self.innen.ziehen(self._innen(z, sitz), INNEN, innen_zug, zufall)
        z.innen[sitz - 1] = neu.model_dump(mode="json")
        z.zuege[sitz - 1] += 1
        if self.innen.ergebnis(neu) is not None:
            z.ende[sitz - 1] = jetzt
        return z

    def aufloesen(self, zustand: TagesZustand) -> TagesZustand:
        return zustand

    def tagesteil(self, zustand: TagesZustand, sitz: int) -> dict[str, Any] | None:
        i = sitz - 1
        if zustand.start[i] is None:
            return None
        return TagesTeil(
            innen=zustand.innen[i],
            start=zustand.start[i],
            ende=zustand.ende[i],
            zuege=zustand.zuege[i],
        ).model_dump(mode="json")

    def mit_tagesteil(
        self, zustand: TagesZustand, sitz: int, teil: Mapping[str, Any]
    ) -> TagesZustand:
        t = TagesTeil.model_validate(teil)
        z = zustand.model_copy(deep=True)
        i = sitz - 1
        z.innen[i], z.start[i], z.ende[i], z.zuege[i] = t.innen, t.start, t.ende, t.zuege
        return z

    def sicht(self, zustand: TagesZustand, sitz: int | None) -> TagesSicht:
        eigene = [self._eigenes(zustand, s) for s in (1, 2)]
        fertig = [e is not None for e in eigene]
        innen = None
        if sitz in (1, 2) and zustand.start[sitz - 1] is not None:
            innen = self.innen.sicht(self._innen(zustand, sitz), INNEN).model_dump(mode="json")
        return TagesSicht(
            kennung=self.kennung,
            wertung=self.wertung,
            innen=innen,
            start=zustand.start[sitz - 1] if sitz in (1, 2) else None,
            gestartet=[s is not None for s in zustand.start],
            fertig=fertig,
            geschafft=[e.geschafft if e else None for e in eigene],
            dauer=[
                (e - s).total_seconds() if s and e else None
                for s, e in zip(zustand.start, zustand.ende, strict=True)
            ],
            zuege=[zustand.zuege[i] if fertig[i] else None for i in (0, 1)],
        )


class _MemoryTagInnen(_Memory):
    """Kleiner als Memory allein - ein Spiel des Tages soll in Minuten gehen."""

    # Kein eigenes Spiel in der Auswahl - nur das Rätsel hinter Memory des Tages.
    kennung = "memorytaginnen"
    titel: ClassVar[str] = "Memory"
    modus: ClassVar[Modus] = "einzel"
    paare: ClassVar[int] = 12
    spalten: ClassVar[int] = 4
    beschreibung: ClassVar[str] = ""
    ziel: ClassVar[str] = ""
    ablauf: ClassVar[tuple[str, ...]] = ()


_HEUTE = (
    "Heute bekommt ihr beide dasselbe Rätsel. Spiel, wann du willst - auch allein. "
    "Abends wählt ihr es am gemeinsamen Tisch und seht, wer besser war."
)
_UHR = "Erst wenn du auf Los tippst, siehst du es, und deine Uhr läuft. Die kürzere Zeit gewinnt."
_ZUEGE = "Erst wenn du auf Los tippst, siehst du es. Wer weniger Züge braucht, gewinnt."


class MemoryTag(_Tagesduell):
    kennung: ClassVar[str] = "memorytag"
    titel: ClassVar[str] = "Memory des Tages"
    familie = "raten"
    innen = _MemoryTagInnen()
    beschreibung: ClassVar[str] = "Zwölf Paare, dieselben für beide - wer findet sie schneller?"
    ziel: ClassVar[str] = "Alle zwölf Paare schneller finden als der andere."
    ablauf: ClassVar[tuple[str, ...]] = (_HEUTE, _UHR, *MEMORY_ABLAUF[:1], MEMORY_ABLAUF[2])


class SudokuTag(_Tagesduell):
    kennung: ClassVar[str] = "sudokutag"
    titel: ClassVar[str] = "Sudoku des Tages"
    familie = "raten"
    innen = SUDOKU_ALLEIN
    beschreibung: ClassVar[str] = "Dasselbe Sudoku für beide - wer ist schneller fertig?"
    ziel: ClassVar[str] = "Das Sudoku des Tages schneller lösen als der andere."
    ablauf: ClassVar[tuple[str, ...]] = (_HEUTE, _UHR, *SUDOKU_ALLEIN.ablauf)


class NonogrammTag(_Tagesduell):
    kennung: ClassVar[str] = "nonogrammtag"
    titel: ClassVar[str] = "Nonogramm des Tages"
    familie = "raten"
    innen = NONOGRAMM
    beschreibung: ClassVar[str] = "Dasselbe Bild für beide - wer deckt es schneller auf?"
    ziel: ClassVar[str] = "Das Nonogramm des Tages schneller lösen als der andere."
    ablauf: ClassVar[tuple[str, ...]] = (_HEUTE, _UHR, *NONOGRAMM.ablauf)


class KreuzwortTag(_Tagesduell):
    kennung: ClassVar[str] = "kreuzworttag"
    titel: ClassVar[str] = "Kreuzwort des Tages"
    familie = "raten"
    innen = KREUZWORT_ALLEIN
    beschreibung: ClassVar[str] = "Dasselbe Kreuzworträtsel für beide - wer füllt es schneller?"
    ziel: ClassVar[str] = "Das Kreuzworträtsel des Tages schneller lösen als der andere."
    ablauf: ClassVar[tuple[str, ...]] = (_HEUTE, _UHR, *KREUZWORT_ALLEIN.ablauf)


class CodeTag(_Tagesduell):
    kennung: ClassVar[str] = "codetag"
    titel: ClassVar[str] = "Codeknacker des Tages"
    familie = "raten"
    innen = CODE_ALLEIN
    wertung: ClassVar[Wertung] = "zuege"
    beschreibung: ClassVar[str] = "Derselbe Code für beide - wer knackt ihn mit weniger Versuchen?"
    ziel: ClassVar[str] = "Den Code des Tages mit weniger Versuchen knacken als der andere."
    ablauf: ClassVar[tuple[str, ...]] = (_HEUTE, _ZUEGE, *CODE_ALLEIN.ablauf)


class SchiebeTag(_Tagesduell):
    kennung: ClassVar[str] = "schiebetag"
    titel: ClassVar[str] = "Schiebepuzzle des Tages"
    familie = "raten"
    innen = SCHIEBEPUZZLE
    wertung: ClassVar[Wertung] = "zuege"
    beschreibung: ClassVar[str] = "Dasselbe Durcheinander für beide - wer ordnet mit weniger Zügen?"
    ziel: ClassVar[str] = "Die Zahlen mit weniger Zügen ordnen als der andere."
    ablauf: ClassVar[tuple[str, ...]] = (_HEUTE, _ZUEGE, *SCHIEBEPUZZLE.ablauf)


MEMORY_TAG = MemoryTag()
SUDOKU_TAG = SudokuTag()
NONOGRAMM_TAG = NonogrammTag()
KREUZWORT_TAG = KreuzwortTag()
CODE_TAG = CodeTag()
SCHIEBE_TAG = SchiebeTag()

TAGESDUELLE: tuple[Spiel[Any], ...] = (
    MEMORY_TAG,
    SUDOKU_TAG,
    NONOGRAMM_TAG,
    KREUZWORT_TAG,
    CODE_TAG,
    SCHIEBE_TAG,
)
