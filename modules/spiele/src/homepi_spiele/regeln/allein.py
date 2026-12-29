"""Allein-Fassungen: ein Rätsel, das es schon gibt, für ein einzelnes Handy.

Die Regeln bleiben die des Spiels dahinter. Es spielt immer als Platz 1 - wer
am Tisch auch sitzt, und egal wie viele zuschauen. So muss kein Spiel für
dritte oder vierte Plätze umgebaut werden, und die Oberfläche zeigt einfach
seine Ansicht für Platz 1.

Was zu zweit geteilt wird, bekommt allein der eine: alle Kreuzwort-Hinweise;
den Code im Codeknacker hat das Spiel schon versteckt. Das Ende entscheidet
die Fassung - zu zweit wartet ein Wettlauf auf den anderen, allein nicht.
"""

from __future__ import annotations

import random
from collections.abc import Mapping
from typing import Any, ClassVar, Literal

from pydantic import BaseModel

from . import Ergebnis, Regelverstoss, Spiel, Stufe
from .codeknacker import CODE, CodeZustand, _geknackt
from .codeknacker import VERSUCHE as CODE_VERSUCHE
from .kreuzwort import KREUZWORT, KreuzZustand
from .sudoku import SUDOKU
from .tatort import TATORT
from .wettlauf import WORTRENNEN, WortRennZustand
from .wortduell import VERSUCHE as WORT_VERSUCHE

#: So spielt die Fassung im Spiel dahinter.
INNEN = 1


class AlleinZustand(BaseModel):
    spieler: int
    #: Der Zustand des Spiels dahinter, so wie er dort gespeichert würde.
    innen: dict[str, Any]
    aufgegeben: bool = False


class AlleinSicht(BaseModel):
    spiel: Literal["allein"] = "allein"
    #: Die Sicht des Spiels dahinter, für Platz 1.
    innen: dict[str, Any]


class _Allein(Spiel[AlleinZustand]):
    modus = "einzel"
    zustand_typ: ClassVar[type[BaseModel]] = AlleinZustand
    innen: ClassVar[Spiel[Any]]

    # -------------------------------------------- was jede Fassung anpasst

    def vorbereiten(self, innen: Any, zufall: random.Random) -> Any:
        """Der Zustand des Spiels dahinter, bevor es losgeht."""
        return innen

    def fertig(self, innen: Any) -> Ergebnis | None:
        """Allein fertig? Für gemeinsame Rätsel sagt es das Spiel selbst."""
        return self.innen.ergebnis(innen)

    def nachbessern(self, sicht: dict[str, Any], innen: Any, vorbei: bool) -> dict[str, Any]:
        """Was die Sicht des Spiels dahinter am Ende noch zeigen soll."""
        return sicht

    # ------------------------------------------------------------- Rahmen

    def _innen(self, zustand: AlleinZustand) -> Any:
        return self.innen.laden(zustand.innen)

    def neu(self, beginner: int, zufall: random.Random) -> AlleinZustand:
        return self.neu_auf("mittel", beginner, zufall)

    def neu_auf(self, stufe: Stufe, beginner: int, zufall: random.Random) -> AlleinZustand:
        # Die Stufe ist die des Spiels dahinter - ohne eigene bleibt es dessen ``neu``.
        innen = self.vorbereiten(self.innen.neu_auf(stufe, INNEN, zufall), zufall)
        return AlleinZustand(spieler=beginner, innen=innen.model_dump(mode="json"))

    def ergebnis(self, zustand: AlleinZustand) -> Ergebnis | None:
        eigenes = self.fertig(self._innen(zustand))
        if eigenes is not None:
            return Ergebnis(
                gewinner=None, grund=eigenes.grund, gemeinsam=True, geschafft=eigenes.geschafft
            )
        if zustand.aufgegeben:
            return Ergebnis(gewinner=None, grund="Aufgelöst", gemeinsam=True)
        return None

    def am_zug(self, zustand: AlleinZustand) -> frozenset[int]:
        return frozenset() if self.ergebnis(zustand) else frozenset({zustand.spieler})

    def aufloesen(self, zustand: AlleinZustand) -> AlleinZustand:
        innen = self.innen.aufloesen(self._innen(zustand))
        return zustand.model_copy(
            update={"aufgegeben": True, "innen": innen.model_dump(mode="json")}
        )

    def ziehen(
        self, zustand: AlleinZustand, sitz: int, zug: Mapping[str, Any], zufall: random.Random
    ) -> AlleinZustand:
        if sitz != zustand.spieler:
            raise Regelverstoss("Das ist nicht dein Spiel - du schaust zu.")
        if self.ergebnis(zustand) is not None:
            raise Regelverstoss("Die Partie ist vorbei.")
        innen = self.innen.ziehen(self._innen(zustand), INNEN, zug, zufall)
        return zustand.model_copy(update={"innen": innen.model_dump(mode="json")})

    def sicht(self, zustand: AlleinZustand, sitz: int | None) -> AlleinSicht:
        innen = self._innen(zustand)
        vorbei = self.ergebnis(zustand) is not None
        roh = self.innen.sicht(innen, INNEN).model_dump(mode="json")
        return AlleinSicht(innen=self.nachbessern(roh, innen, vorbei))


# ------------------------------------------------------------ die Fassungen


class SudokuAllein(_Allein):
    kennung: ClassVar[str] = "sudokuallein"
    titel: ClassVar[str] = "Sudoku allein"
    familie = "raten"
    innen = SUDOKU
    stufen = SUDOKU.stufen
    beschreibung: ClassVar[str] = "Das Zahlenrätsel für dich allein - in Ruhe, ohne Uhr."
    ziel: ClassVar[str] = SUDOKU.ziel
    ablauf: ClassVar[tuple[str, ...]] = SUDOKU.ablauf


class KreuzwortAllein(_Allein):
    kennung: ClassVar[str] = "kreuzwortallein"
    titel: ClassVar[str] = "Kreuzwort allein"
    familie = "raten"
    innen = KREUZWORT
    beschreibung: ClassVar[str] = "Ein Kreuzworträtsel mit allen Hinweisen für dich."
    ziel: ClassVar[str] = "Jedes Wort ins Gitter bringen."
    ablauf: ClassVar[tuple[str, ...]] = (
        "Tipp ein Feld oder einen Hinweis an und tipp los - die Buchstaben stehen sofort da.",
        "Ein zweiter Tipp aufs selbe Feld wechselt zwischen waagrecht und senkrecht.",
        "Ä, Ö und Ü werden zu AE, OE und UE. Die Rücktaste radiert.",
        "Ein richtiges Wort wird grün und bleibt stehen.",
    )

    def vorbereiten(self, innen: Any, zufall: random.Random) -> Any:
        z: KreuzZustand = innen
        for w in z.woerter:
            w.sitz = INNEN
        return z


class TatortAllein(_Allein):
    kennung: ClassVar[str] = "tatortallein"
    titel: ClassVar[str] = "Tatort allein"
    familie = "raten"
    innen = TATORT
    beschreibung: ClassVar[str] = "Den Fall allein lösen: Wer war wo - und wer war es?"
    ziel: ClassVar[str] = TATORT.ziel
    ablauf: ClassVar[tuple[str, ...]] = TATORT.ablauf


class WortAllein(_Allein):
    kennung: ClassVar[str] = "wortallein"
    titel: ClassVar[str] = "Tageswort allein"
    familie = "raten"
    innen = WORTRENNEN
    tagesgebunden: ClassVar[bool] = True
    beschreibung: ClassVar[str] = "Jeden Tag ein Wort aus fünf Buchstaben - sechs Versuche."
    ziel: ClassVar[str] = "Das Wort des Tages in höchstens sechs Versuchen erraten."
    ablauf: ClassVar[tuple[str, ...]] = (
        "Gesucht ist ein Wort aus fünf Buchstaben. Du hast sechs Versuche.",
        "Grün: richtig an dieser Stelle. Gelb: kommt vor, steht woanders. Grau: kommt nicht vor.",
        "Morgen gibt es ein neues Wort.",
    )

    def fertig(self, innen: Any) -> Ergebnis | None:
        z: WortRennZustand = innen
        eigene = z.versuche[INNEN - 1]
        if INNEN in z.erraten:
            n = len(eigene)
            return Ergebnis(
                gewinner=None,
                grund=f"Erraten in {n} {'Versuch' if n == 1 else 'Versuchen'}",
                gemeinsam=True,
                geschafft=True,
            )
        if len(eigene) >= WORT_VERSUCHE:
            return Ergebnis(gewinner=None, grund=f"Das Wort war {z.wort}", gemeinsam=True)
        return None

    def nachbessern(self, sicht: dict[str, Any], innen: Any, vorbei: bool) -> dict[str, Any]:
        z: WortRennZustand = innen
        return {**sicht, "wort": z.wort if vorbei else None}


class CodeAllein(_Allein):
    kennung: ClassVar[str] = "codeallein"
    titel: ClassVar[str] = "Codeknacker allein"
    familie = "raten"
    innen = CODE
    stufen = CODE.stufen
    beschreibung: ClassVar[str] = "Ein Farbcode ist versteckt - knack ihn in zehn Versuchen."
    ziel: ClassVar[str] = "Den versteckten Code mit möglichst wenigen Versuchen knacken."
    ablauf: ClassVar[tuple[str, ...]] = (
        (
            "Das Spiel hat einen Code aus Farben in fester Reihenfolge versteckt - "
            "doppelt ist erlaubt."
        ),
        (
            "Schwarz heißt: richtige Farbe am richtigen Platz. Weiß: Die Farbe kommt vor, "
            "steht aber woanders."
        ),
        "Nach zehn Versuchen ist Schluss.",
    )

    def vorbereiten(self, innen: Any, zufall: random.Random) -> Any:
        z: CodeZustand = innen
        z.codes = [[zufall.randrange(z.farben) for _ in range(z.laenge)] for _ in (1, 2)]
        return z

    def fertig(self, innen: Any) -> Ergebnis | None:
        z: CodeZustand = innen
        eigene = z.versuche[INNEN - 1]
        n = _geknackt(eigene, z.laenge)
        if n is not None:
            return Ergebnis(
                gewinner=None,
                grund=f"Geknackt in {n} {'Versuch' if n == 1 else 'Versuchen'}",
                gemeinsam=True,
                geschafft=True,
            )
        if len(eigene) >= CODE_VERSUCHE:
            return Ergebnis(gewinner=None, grund="Nicht geknackt", gemeinsam=True)
        return None

    def nachbessern(self, sicht: dict[str, Any], innen: Any, vorbei: bool) -> dict[str, Any]:
        z: CodeZustand = innen
        if not vorbei:
            return {**sicht, "am_zug": [INNEN]}
        return {**sicht, "phase": "ende", "codes": z.codes, "am_zug": []}


SUDOKU_ALLEIN = SudokuAllein()
KREUZWORT_ALLEIN = KreuzwortAllein()
TATORT_ALLEIN = TatortAllein()
WORT_ALLEIN = WortAllein()
CODE_ALLEIN = CodeAllein()

__all__ = [
    "CODE_ALLEIN",
    "KREUZWORT_ALLEIN",
    "SUDOKU_ALLEIN",
    "TATORT_ALLEIN",
    "WORT_ALLEIN",
    "AlleinSicht",
    "AlleinZustand",
]
