"""Tandemschach - Schach zu viert auf zwei Brettern.

Platz 1 und 3 spielen gegen 2 und 4. Auf Brett A spielt 1 Weiß gegen 2,
auf Brett B 4 Weiß gegen 3 - Partner haben also verschiedene Farben. Beide
Bretter laufen gleichzeitig.

Was man schlägt, wandert zum Partner: Er darf es statt eines Zuges auf ein
leeres Feld seines Brettes setzen, in seiner Farbe. Bauern nicht auf die
erste oder letzte Reihe. Eine umgewandelte Figur geht als Bauer weiter.

Matt auf einem Brett beendet die Partie - gewonnen hat das Team dessen, der
mattgesetzt hat. Matt ist es erst, wenn auch Einsetzen nicht mehr hilft.
Patt beendet die Partie unentschieden. Eine Uhr gibt es nicht, und damit
weder Wiederholung noch 50-Züge-Regel: Figuren kommen ständig dazu.
"""

from __future__ import annotations

import random
from collections.abc import Mapping
from typing import Annotated, Any, ClassVar, Literal

from pydantic import BaseModel, Field, TypeAdapter

from . import Ergebnis, Regelverstoss, Spiel, lies_zug
from .schach import (
    START_FEN,
    UMWANDLUNG,
    ZURUECK,
    Stellung,
    ZugDaten,
    _code,
    _koenig,
    angegriffen,
    aus_fen,
    feldname,
    feldnummer,
    im_schach,
    mache,
    zuege,
)

#: Wer an welchem Brett mit welcher Farbe sitzt.
BRETT = {1: 0, 2: 0, 3: 1, 4: 1}
WEISS = {1: True, 2: False, 3: False, 4: True}
PARTNER = {1: 3, 3: 1, 2: 4, 4: 2}
#: Einsetzbar, in der Reihenfolge, in der die Reserve gezeigt wird.
ARTEN = "QRBNP"
#: Wie die Figuren auf einem deutschen Brett heißen - B ist der Bauer.
DEUTSCH = {"D": "Q", "T": "R", "L": "B", "S": "N", "B": "P"}
KURZ = {v: k for k, v in DEUTSCH.items()} | {"K": "K"}


def _platz(brett: int, weiss: bool) -> int:
    return next(p for p, b in BRETT.items() if b == brett and WEISS[p] == weiss)


def _team(sitz: int) -> int:
    return 1 if sitz % 2 else 2


class TandemBrett(BaseModel):
    brett: str
    weiss_am_zug: bool
    rochade: str
    ep: int | None = None
    letzter: list[int] | None = None
    notation: list[str] = Field(default_factory=list)
    #: Felder, auf denen eine umgewandelte Figur steht.
    umgewandelt: list[int] = Field(default_factory=list)


def brett_aus(fen: str) -> TandemBrett:
    z = aus_fen(fen)
    return TandemBrett(brett=z.brett, weiss_am_zug=z.weiss_am_zug, rochade=z.rochade, ep=z.ep)


def _stellung(b: TandemBrett) -> Stellung:
    return Stellung(brett=b.brett, weiss=b.weiss_am_zug, rochade=b.rochade, ep=b.ep)


def _setzen(s: Stellung, art: str, feld: int) -> Stellung:
    brett = list(s.brett)
    brett[feld] = art if s.weiss else art.lower()
    return Stellung(brett="".join(brett), weiss=not s.weiss, rochade=s.rochade, ep=None)


def _setzfehler(s: Stellung, art: str, feld: int) -> str | None:
    if s.brett[feld] != ".":
        return "Das Feld ist besetzt."
    if art == "P" and feld // 8 in (0, 7):
        return "Bauern setzt man nicht auf die Grundreihe."
    neu = _setzen(s, art, feld)
    if angegriffen(neu.brett, _koenig(neu.brett, s.weiss), not s.weiss):
        return "Dein König stünde dann im Schach."
    return None


def setzbar(s: Stellung, reserve: list[str]) -> dict[str, list[int]]:
    """Je Figur der Reserve: wohin sie sich setzen lässt."""
    return {
        art: [f for f in range(64) if _setzfehler(s, art, f) is None]
        for art in ARTEN
        if art in reserve
    }


class TandemZustand(BaseModel):
    bretter: list[TandemBrett]
    #: Je Platz die Figuren zum Einsetzen, als Großbuchstaben (Q, R, B, N, P).
    reserve: list[list[str]] = [[], [], [], []]
    beginner: int = 1


class Ziehen(BaseModel):
    art: Literal["zug"]
    von: str
    nach: str
    umwandlung: Literal["D", "T", "L", "S"] | None = None


class Setzen(BaseModel):
    art: Literal["setzen"]
    figur: Literal["D", "T", "L", "S", "B"]
    nach: str


_ZUG: TypeAdapter[Ziehen | Setzen] = TypeAdapter(
    Annotated[Ziehen | Setzen, Field(discriminator="art")]
)


class TandemBrettSicht(BaseModel):
    #: 64 Felder, a1 zuerst: "wK", "bP" oder leer.
    felder: list[str]
    schach: bool
    letzter: list[str] | None
    notation: list[str]
    #: Wer hier Weiß und wer Schwarz spielt.
    weiss: int
    schwarz: int


class TandemSicht(BaseModel):
    spiel: Literal["tandem"] = "tandem"
    bretter: list[TandemBrettSicht]
    #: Das Brett, an dem dieser Platz spielt (0 oder 1) - die Tafel hat keins.
    eigenes: int | None
    weiss: bool | None
    #: Wer gerade zieht - auf jedem Brett einer.
    dran: list[int]
    #: Je Platz die Reserve als Figurcodes ("bN").
    reserven: list[list[str]]
    #: Die eigene Reserve, deutsch abgekürzt.
    reserve: list[str]
    #: Nur für den Platz am Zug: von welchem Feld wohin es geht ...
    zuege: dict[str, list[str]]
    #: ... und welche Figur sich wohin setzen lässt.
    setzbar: dict[str, list[str]]


class Tandemschach(Spiel[TandemZustand]):
    kennung: ClassVar[str] = "tandem"
    titel: ClassVar[str] = "Tandemschach"
    familie = "brett"
    modus = "teams"
    beschreibung: ClassVar[str] = "Zwei Bretter, zwei Teams - Geschlagenes setzt der Partner ein."
    ziel: ClassVar[str] = "Auf einem der beiden Bretter mattsetzen."
    ablauf: ClassVar[tuple[str, ...]] = (
        "Platz 1 und 3 gegen 2 und 4.",
        "Auf Brett A spielt 1 Weiß gegen 2, auf Brett B 4 Weiß gegen 3.",
        "Beide Bretter laufen gleichzeitig. Gezogen wird wie im Schach.",
        "Was du schlägst, bekommt dein Partner.",
        "Statt zu ziehen, darfst du eine Figur aus deiner Reserve auf ein leeres Feld setzen.",
        "Bauern setzt man nicht auf die erste oder letzte Reihe.",
        "Matt auf einem Brett gewinnt fürs ganze Team. Einsetzen kann ein Schach noch abwehren.",
    )
    zustand_typ: ClassVar[type[BaseModel]] = TandemZustand

    def neu(self, beginner: int, zufall: random.Random) -> TandemZustand:
        return TandemZustand(
            bretter=[brett_aus(START_FEN), brett_aus(START_FEN)], beginner=beginner
        )

    def _am_zug(self, z: TandemZustand, brett: int) -> int:
        return _platz(brett, z.bretter[brett].weiss_am_zug)

    def ergebnis(self, zustand: TandemZustand) -> Ergebnis | None:
        for nummer, b in enumerate(zustand.bretter):
            s = _stellung(b)
            sitz = self._am_zug(zustand, nummer)
            if zuege(s) or any(setzbar(s, zustand.reserve[sitz - 1]).values()):
                continue
            name = "A" if nummer == 0 else "B"
            if im_schach(s):
                # Verloren hat das Team dessen, der matt ist.
                grund = f"Schachmatt auf Brett {name}"
                return Ergebnis(gewinner=3 - _team(sitz), grund=grund)
            return Ergebnis(gewinner=None, grund=f"Patt auf Brett {name}")
        return None

    def am_zug(self, zustand: TandemZustand) -> frozenset[int]:
        if self.ergebnis(zustand) is not None:
            return frozenset()
        return frozenset(self._am_zug(zustand, b) for b in (0, 1))

    def ziehen(
        self, zustand: TandemZustand, sitz: int, zug: Mapping[str, Any], zufall: random.Random
    ) -> TandemZustand:
        gelesen = lies_zug(_ZUG, zug)
        if sitz not in BRETT:
            raise Regelverstoss("Du spielst bei dieser Partie nicht mit.")
        if self.ergebnis(zustand) is not None:
            raise Regelverstoss("Die Partie ist vorbei.")
        nummer = BRETT[sitz]
        if self._am_zug(zustand, nummer) != sitz:
            raise Regelverstoss("Du bist nicht dran.")
        z = zustand.model_copy(deep=True)
        b = z.bretter[nummer]
        s = _stellung(b)
        nach = feldnummer(gelesen.nach)

        if isinstance(gelesen, Setzen):
            art = DEUTSCH[gelesen.figur]
            reserve = z.reserve[sitz - 1]
            if art not in reserve:
                raise Regelverstoss("Diese Figur ist nicht in deiner Reserve.")
            grund = _setzfehler(s, art, nach)
            if grund:
                raise Regelverstoss(grund)
            reserve.remove(art)
            neu = _setzen(s, art, nach)
            text = f"{KURZ[art]}@{feldname(nach)}"
            b.letzter = [nach]
        else:
            von = feldnummer(gelesen.von)
            moeglich = [m for m in zuege(s) if m.von == von and m.nach == nach]
            if not moeglich:
                raise Regelverstoss("Dieser Zug ist nicht erlaubt.")
            umwandlung = UMWANDLUNG[gelesen.umwandlung] if gelesen.umwandlung else None
            if moeglich[0].umwandlung is not None:
                if umwandlung is None:
                    raise Regelverstoss("Worin soll sich der Bauer umwandeln?")
                gewaehlt = ZugDaten(von, nach, umwandlung)
            else:
                gewaehlt = moeglich[0]
            figur = s.brett[von]
            en_passant = figur.upper() == "P" and nach == s.ep
            ziel = s.brett[nach]
            geschlagen = "P" if en_passant else (ziel.upper() if ziel != "." else None)
            if geschlagen and nach in b.umgewandelt:
                geschlagen = "P"
            b.umgewandelt = [f for f in b.umgewandelt if f != nach]
            if von in b.umgewandelt:
                b.umgewandelt = [nach if f == von else f for f in b.umgewandelt]
            if gewaehlt.umwandlung:
                b.umgewandelt.append(nach)
            if geschlagen:
                z.reserve[PARTNER[sitz] - 1].append(geschlagen)
            neu = mache(s, gewaehlt)
            if figur.upper() == "K" and abs(nach - von) == 2:
                text = "0-0" if nach > von else "0-0-0"
            else:
                vor = "" if figur.upper() == "P" else KURZ[figur.upper()]
                text = f"{vor}{feldname(von)}{'x' if geschlagen else '-'}{feldname(nach)}"
                if gewaehlt.umwandlung:
                    text += ZURUECK[gewaehlt.umwandlung]
            b.letzter = [von, nach]
        if im_schach(neu):
            text += "+"
        b.brett, b.weiss_am_zug, b.rochade, b.ep = neu.brett, neu.weiss, neu.rochade, neu.ep
        b.notation.append(text)
        return z

    def sicht(self, zustand: TandemZustand, sitz: int | None) -> TandemSicht:
        vorbei = self.ergebnis(zustand) is not None
        dran = sorted(self.am_zug(zustand))
        moegliche: dict[str, list[str]] = {}
        setzen: dict[str, list[str]] = {}
        if sitz is not None and sitz in dran:
            s = _stellung(zustand.bretter[BRETT[sitz]])
            for m in zuege(s):
                ziele = moegliche.setdefault(feldname(m.von), [])
                if feldname(m.nach) not in ziele:
                    ziele.append(feldname(m.nach))
            setzen = {
                KURZ[art]: [feldname(f) for f in felder]
                for art, felder in setzbar(s, zustand.reserve[sitz - 1]).items()
                if felder
            }
        return TandemSicht(
            bretter=[
                TandemBrettSicht(
                    felder=["" if f == "." else _code(f) for f in b.brett],
                    schach=not vorbei and im_schach(_stellung(b)),
                    letzter=[feldname(i) for i in b.letzter] if b.letzter else None,
                    notation=b.notation,
                    weiss=_platz(n, True),
                    schwarz=_platz(n, False),
                )
                for n, b in enumerate(zustand.bretter)
            ],
            eigenes=BRETT[sitz] if sitz else None,
            weiss=WEISS[sitz] if sitz else None,
            dran=dran,
            reserven=[
                [("w" if WEISS[p] else "b") + a for a in sorted(r, key=ARTEN.index)]
                for p, r in enumerate(zustand.reserve, 1)
            ],
            reserve=[KURZ[a] for a in sorted(zustand.reserve[sitz - 1], key=ARTEN.index)]
            if sitz
            else [],
            zuege=moegliche,
            setzbar=setzen,
        )


TANDEM = Tandemschach()
