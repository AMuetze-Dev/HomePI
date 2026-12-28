"""Mäxchen - das Bluff-Würfelspiel mit zwei Würfeln und einem Becher.

Gelesen wird der höhere Würfel als Zehner: 3 und 1 ist 31, das kleinste.
Darüber 32 ... 65, dann die Pasche 11 ... 66, ganz oben 21 - das Mäxchen.

Wer dran ist, würfelt verdeckt (das Handy ist der Becher) und sagt einen
Wurf an, der höher sein muss als der vorige - ehrlich oder geflunkert. Der
andere glaubt und würfelt selbst, um noch höher anzusagen, oder deckt auf:
Lag mindestens das Angesagte unter dem Becher, verliert der Aufdecker ein
Leben, sonst der Ansager. Wer ein echtes Mäxchen aufdeckt, verliert zwei;
ein angesagtes Mäxchen glauben kostet eins.
"""

from __future__ import annotations

import random
from collections.abc import Mapping
from typing import Annotated, Any, ClassVar, Literal

from pydantic import BaseModel, Field, TypeAdapter

from . import Ergebnis, Regelverstoss, Spiel, gegner, lies_zug, pruefe_dran

LEBEN = 5
MAEXCHEN = 21
#: Alle Würfe, aufsteigend.
REIHE: tuple[int, ...] = (
    *sorted(10 * h + n for h in range(3, 7) for n in range(1, h)),
    *(11 * a for a in range(1, 7)),
    MAEXCHEN,
)
_RANG = {w: i for i, w in enumerate(REIHE)}


def wert(a: int, b: int) -> int:
    hoch, tief = max(a, b), min(a, b)
    return 10 * hoch + tief if (hoch, tief) != (2, 1) else MAEXCHEN


def name(w: int) -> str:
    if w == MAEXCHEN:
        return "Mäxchen"
    if w % 11 == 0:
        return f"Pasch {w // 11}"
    return str(w)


class Aufgedeckt(BaseModel):
    ansager: int
    ansage: int
    #: Was unter dem Becher lag - ``None``, wenn keiner nachgeschaut hat.
    wurf: list[int] | None
    verlierer: int
    leben: int
    grund: str


class MaexZustand(BaseModel):
    leben: list[int] = [LEBEN, LEBEN]
    dran: int
    wurf: list[int]
    phase: Literal["ansagen", "entscheiden"] = "ansagen"
    ansage: int | None = None
    #: Wer angesagt hat - unter seinem Becher liegt ``wurf``.
    ansager: int | None = None
    letzte: Aufgedeckt | None = None


class AnsagenZug(BaseModel):
    art: Literal["ansagen"]
    wert: int


class GlaubenZug(BaseModel):
    art: Literal["glauben"]


class AufdeckenZug(BaseModel):
    art: Literal["aufdecken"]


_ZUG: TypeAdapter[AnsagenZug | GlaubenZug | AufdeckenZug] = TypeAdapter(
    Annotated[AnsagenZug | GlaubenZug | AufdeckenZug, Field(discriminator="art")]
)


class MaexSicht(BaseModel):
    spiel: Literal["maexchen"] = "maexchen"
    leben: list[int]
    dran: int | None
    phase: Literal["ansagen", "entscheiden"]
    ansage: int | None
    ansager: int | None
    #: Nur wer gerade ansagt, sieht unter seinen Becher.
    mein_wurf: list[int] | None
    #: Was man jetzt ansagen darf, aufsteigend.
    moeglich: list[int]
    letzte: Aufgedeckt | None
    am_zug: list[int]


def _wuerfeln(zufall: random.Random) -> list[int]:
    return [zufall.randint(1, 6), zufall.randint(1, 6)]


class Maexchen(Spiel[MaexZustand]):
    kennung: ClassVar[str] = "maexchen"
    titel: ClassVar[str] = "Mäxchen"
    familie = "karten"
    beschreibung: ClassVar[str] = (
        "Verdeckt würfeln, höher ansagen - glaubst du's oder deckst du auf?"
    )
    ziel: ClassVar[str] = "Als Letzter noch Leben haben."
    ablauf: ClassVar[tuple[str, ...]] = (
        "Du würfelst verdeckt mit zwei Würfeln. Der höhere zählt als Zehner: 5 und 3 ist 53.",
        "Von klein nach groß: 31 bis 65, dann die Pasche, ganz oben 21 - das Mäxchen.",
        "Sag einen Wurf an, der höher ist als der vorige. Flunkern ist erlaubt.",
        "Der andere glaubt dir und würfelt selbst - oder er deckt auf.",
        "Lag mindestens das Angesagte im Becher, verliert der Aufdecker ein Leben.",
        "Lag weniger darin, verliert der Ansager.",
        "Ein echtes Mäxchen aufdecken kostet zwei Leben, eins zu glauben kostet eins.",
    )
    zustand_typ: ClassVar[type[BaseModel]] = MaexZustand

    def neu(self, beginner: int, zufall: random.Random) -> MaexZustand:
        return MaexZustand(dran=beginner, wurf=_wuerfeln(zufall))

    def ergebnis(self, zustand: MaexZustand) -> Ergebnis | None:
        for sitz in (1, 2):
            if zustand.leben[sitz - 1] <= 0:
                return Ergebnis(gewinner=gegner(sitz), grund="Keine Leben mehr")
        return None

    def am_zug(self, zustand: MaexZustand) -> frozenset[int]:
        if self.ergebnis(zustand) is not None:
            return frozenset()
        return frozenset({zustand.dran})

    def ziehen(
        self, zustand: MaexZustand, sitz: int, zug: Mapping[str, Any], zufall: random.Random
    ) -> MaexZustand:
        befehl = lies_zug(_ZUG, zug)
        pruefe_dran(self, zustand, sitz)
        z = zustand.model_copy(deep=True)
        match befehl:
            case AnsagenZug(wert=w):
                if z.phase != "ansagen":
                    raise Regelverstoss("Erst glauben oder aufdecken.")
                if w not in _RANG:
                    raise Regelverstoss("Diesen Wurf gibt es nicht.")
                if z.ansage is not None and _RANG[w] <= _RANG[z.ansage]:
                    raise Regelverstoss(f"Du musst mehr als {name(z.ansage)} ansagen.")
                z.ansage, z.ansager = w, sitz
                z.dran, z.phase = gegner(sitz), "entscheiden"
            case GlaubenZug():
                self._pruefe_entscheiden(z)
                if z.ansage == MAEXCHEN:
                    self._verliert(z, sitz, 1, "glaubt das Mäxchen", zufall, zeigen=False)
                else:
                    z.wurf, z.phase = _wuerfeln(zufall), "ansagen"
            case AufdeckenZug():
                self._pruefe_entscheiden(z)
                assert z.ansage is not None and z.ansager is not None
                echt = wert(*z.wurf)
                if _RANG[echt] >= _RANG[z.ansage]:
                    strafe = 2 if echt == MAEXCHEN else 1
                    grund = f"deckt auf, aber es lag wirklich {name(echt)}"
                    self._verliert(z, sitz, strafe, grund, zufall)
                else:
                    grund = f"hat geflunkert - es lag nur {name(echt)}"
                    self._verliert(z, z.ansager, 1, grund, zufall)
        return z

    def _pruefe_entscheiden(self, z: MaexZustand) -> None:
        if z.phase != "entscheiden":
            raise Regelverstoss("Erst einen Wurf ansagen.")

    def _verliert(
        self,
        z: MaexZustand,
        wer: int,
        leben: int,
        grund: str,
        zufall: random.Random,
        *,
        zeigen: bool = True,
    ) -> None:
        assert z.ansage is not None and z.ansager is not None
        z.leben[wer - 1] = max(0, z.leben[wer - 1] - leben)
        z.letzte = Aufgedeckt(
            ansager=z.ansager,
            ansage=z.ansage,
            wurf=sorted(z.wurf, reverse=True) if zeigen else None,
            verlierer=wer,
            leben=leben,
            grund=grund,
        )
        # Wer verloren hat, fängt die nächste Runde an.
        z.dran, z.phase, z.ansage, z.ansager = wer, "ansagen", None, None
        z.wurf = _wuerfeln(zufall)

    def sicht(self, zustand: MaexZustand, sitz: int | None) -> MaexSicht:
        vorbei = self.ergebnis(zustand) is not None
        ansagt = not vorbei and zustand.phase == "ansagen" and sitz == zustand.dran
        unten = -1 if zustand.ansage is None else _RANG[zustand.ansage]
        return MaexSicht(
            leben=list(zustand.leben),
            dran=None if vorbei else zustand.dran,
            phase=zustand.phase,
            ansage=zustand.ansage,
            ansager=zustand.ansager,
            mein_wurf=sorted(zustand.wurf, reverse=True) if ansagt else None,
            moeglich=[w for w in REIHE if _RANG[w] > unten] if ansagt else [],
            letzte=zustand.letzte,
            am_zug=sorted(self.am_zug(zustand)),
        )


MAEXCHEN_SPIEL = Maexchen()
