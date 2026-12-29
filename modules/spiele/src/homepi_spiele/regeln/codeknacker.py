"""Codeknacker.

Jeder versteckt einen Code aus vier Farben (sechs zur Wahl, doppelt
erlaubt) und versucht dann, den des anderen zu knacken. Zu jedem Versuch
sagt das Spiel, wie viele Farben am richtigen Platz stehen (schwarz) und wie
viele sonst noch vorkommen (weiss).

Geraten wird gleichzeitig, jeder in seinem Tempo. Wer zuerst knackt, setzt
die Grenze: Der andere hat noch so viele Versuche, wie er selbst gebraucht
hat. Weniger Versuche gewinnen, gleich viele sind unentschieden. Nach zehn
Versuchen ist Schluss.

Was verdeckt ist: der Code des anderen, bis die Partie vorbei ist. Die
Versuche selbst sieht jeder - auch die Tafel.
"""

from __future__ import annotations

import random
from collections import Counter
from collections.abc import Mapping
from typing import Any, ClassVar, Literal

from pydantic import BaseModel, Field, TypeAdapter

from . import Ergebnis, Regelverstoss, Spiel, Stufe, gegner, lies_zug

FARBEN = 6
LAENGE = 4
VERSUCHE = 10
#: Je Stufe: aus wie vielen Farben, wie viele Stellen.
GROESSEN: dict[Stufe, tuple[int, int]] = {
    "leicht": (4, 4),
    "mittel": (FARBEN, LAENGE),
    "schwer": (FARBEN, 5),
}

Code = list[int]


class Versuch(BaseModel):
    code: Code
    schwarz: int
    weiss: int


class CodeZustand(BaseModel):
    codes: list[Code | None]
    #: ``versuche[p]``: was Platz p+1 geraten hat - auf den Code des anderen.
    versuche: list[list[Versuch]]
    beginner: int
    farben: int = FARBEN
    laenge: int = LAENGE


class CodeZug(BaseModel):
    art: Literal["verstecken", "raten"]
    code: list[int] = Field(min_length=1, max_length=8)


_ZUG: TypeAdapter[CodeZug] = TypeAdapter(CodeZug)


class CodeSicht(BaseModel):
    spiel: Literal["code"] = "code"
    farben: int = FARBEN
    laenge: int = LAENGE
    phase: Literal["verstecken", "raten", "ende"]
    #: Der eigene Code, sobald er versteckt ist.
    eigener_code: Code | None
    #: Je Platz der Code - nur der eigene, und am Ende beide.
    codes: list[Code | None]
    versteckt: list[bool]
    versuche: list[list[Versuch]]
    #: So viele Versuche hat dieser Platz insgesamt.
    grenze: int
    am_zug: list[int]


def bewerte(geheim: Code, versuch: Code) -> tuple[int, int]:
    schwarz = sum(1 for a, b in zip(geheim, versuch, strict=True) if a == b)
    gemeinsam = sum((Counter(geheim) & Counter(versuch)).values())
    return schwarz, gemeinsam - schwarz


def _geknackt(versuche: list[Versuch], laenge: int) -> int | None:
    for i, v in enumerate(versuche, start=1):
        if v.schwarz == laenge:
            return i
    return None


def _grenze(z: CodeZustand, sitz: int) -> int:
    anderer = _geknackt(z.versuche[gegner(sitz) - 1], z.laenge)
    return min(VERSUCHE, anderer) if anderer is not None else VERSUCHE


def _raet_noch(z: CodeZustand, sitz: int) -> bool:
    eigene = z.versuche[sitz - 1]
    return _geknackt(eigene, z.laenge) is None and len(eigene) < _grenze(z, sitz)


def _phase(z: CodeZustand) -> Literal["verstecken", "raten", "ende"]:
    if None in z.codes:
        return "verstecken"
    if _raet_noch(z, 1) or _raet_noch(z, 2):
        return "raten"
    return "ende"


class Codeknacker(Spiel[CodeZustand]):
    kennung: ClassVar[str] = "code"
    titel: ClassVar[str] = "Codeknacker"
    familie = "raten"
    beschreibung: ClassVar[str] = "Farben verstecken, den Code des anderen schneller knacken."
    ziel: ClassVar[str] = "Den Code des anderen mit weniger Versuchen knacken."
    ablauf: ClassVar[tuple[str, ...]] = (
        (
            "Jeder versteckt einen Code aus Farben in fester Reihenfolge - wie viele "
            "Stellen und Farben, sagt die Schwierigkeit. Doppelt ist erlaubt."
        ),
        (
            "Dann rät jeder in seinem Tempo. Schwarz heißt: richtige Farbe am richtigen "
            "Platz. Weiß: Die Farbe kommt vor, steht aber woanders."
        ),
        (
            "Wer zuerst knackt, setzt die Grenze - der andere hat noch so viele Versuche,"
            " wie er gebraucht hat."
        ),
        "Nach zehn Versuchen ist Schluss.",
    )
    zustand_typ: ClassVar[type[BaseModel]] = CodeZustand
    stufen: ClassVar[Mapping[Stufe, str]] = {
        "leicht": "Vier Farben zur Wahl, vier Stellen.",
        "mittel": "Sechs Farben, vier Stellen - der Klassiker.",
        "schwer": "Sechs Farben, fünf Stellen.",
    }

    def neu(self, beginner: int, zufall: random.Random) -> CodeZustand:
        return self.neu_auf("mittel", beginner, zufall)

    def neu_auf(self, stufe: Stufe, beginner: int, zufall: random.Random) -> CodeZustand:
        farben, laenge = GROESSEN[stufe]
        return CodeZustand(
            codes=[None, None], versuche=[[], []], beginner=beginner, farben=farben, laenge=laenge
        )

    def ergebnis(self, zustand: CodeZustand) -> Ergebnis | None:
        if _phase(zustand) != "ende":
            return None
        a = _geknackt(zustand.versuche[0], zustand.laenge)
        b = _geknackt(zustand.versuche[1], zustand.laenge)
        if a is None and b is None:
            return Ergebnis(gewinner=None, grund="Keiner hat geknackt")
        if a == b:
            return Ergebnis(gewinner=None, grund=f"Beide in {a} Versuchen")
        if b is None or (a is not None and a < b):
            return Ergebnis(gewinner=1, grund=f"Geknackt in {a} Versuchen")
        return Ergebnis(gewinner=2, grund=f"Geknackt in {b} Versuchen")

    def am_zug(self, zustand: CodeZustand) -> frozenset[int]:
        phase = _phase(zustand)
        if phase == "verstecken":
            return frozenset(p for p in (1, 2) if zustand.codes[p - 1] is None)
        if phase == "raten":
            return frozenset(p for p in (1, 2) if _raet_noch(zustand, p))
        return frozenset()

    def ziehen(
        self, zustand: CodeZustand, sitz: int, zug: Mapping[str, Any], zufall: random.Random
    ) -> CodeZustand:
        z_ = lies_zug(_ZUG, zug)
        if len(z_.code) != zustand.laenge:
            raise Regelverstoss(f"Ein Code hat hier {zustand.laenge} Stellen.")
        if any(not 0 <= farbe < zustand.farben for farbe in z_.code):
            raise Regelverstoss("Diese Farbe gibt es nicht.")
        phase = _phase(zustand)
        if phase == "ende":
            raise Regelverstoss("Die Partie ist vorbei.")
        z = zustand.model_copy(deep=True)
        if z_.art == "verstecken":
            if z.codes[sitz - 1] is not None:
                raise Regelverstoss("Du hast deinen Code schon versteckt.")
            z.codes[sitz - 1] = z_.code
            return z
        if phase == "verstecken":
            raise Regelverstoss("Erst verstecken beide ihren Code.")
        if not _raet_noch(z, sitz):
            raise Regelverstoss("Du hast keine Versuche mehr.")
        geheim = z.codes[gegner(sitz) - 1]
        assert geheim is not None
        schwarz, weiss = bewerte(geheim, z_.code)
        z.versuche[sitz - 1].append(Versuch(code=z_.code, schwarz=schwarz, weiss=weiss))
        return z

    def sicht(self, zustand: CodeZustand, sitz: int | None) -> CodeSicht:
        phase = _phase(zustand)
        return CodeSicht(
            farben=zustand.farben,
            laenge=zustand.laenge,
            phase=phase,
            eigener_code=zustand.codes[sitz - 1] if sitz is not None else None,
            codes=[
                c if phase == "ende" or p == sitz else None
                for p, c in enumerate(zustand.codes, start=1)
            ],
            versteckt=[c is not None for c in zustand.codes],
            versuche=zustand.versuche,
            grenze=_grenze(zustand, sitz) if sitz is not None else VERSUCHE,
            am_zug=sorted(self.am_zug(zustand)),
        )


CODE = Codeknacker()
