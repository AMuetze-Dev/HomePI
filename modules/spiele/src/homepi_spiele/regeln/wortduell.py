"""Wortduell.

Jeder versteckt ein Wort aus fünf Buchstaben und rät dann das des anderen.
Zu jedem Versuch sagt das Spiel je Buchstabe: richtig an dieser Stelle,
kommt anderswo vor, oder gar nicht. Doppelte Buchstaben zählen nur so oft,
wie sie im gesuchten Wort stehen.

Geraten wird gleichzeitig, jeder in seinem Tempo. Wer zuerst errät, setzt
die Grenze: Der andere hat noch so viele Versuche, wie er gebraucht hat.
Weniger Versuche gewinnen; nach sechs ist Schluss.

Eine Wortliste gibt es hier nicht - erlaubt ist jedes Wort aus fünf
Buchstaben, Umlaute eingeschlossen. Die Oberfläche warnt nur, wenn sie ein
verstecktes Wort nicht kennt.
"""

from __future__ import annotations

import random
import re
from collections import Counter
from collections.abc import Mapping
from typing import Any, ClassVar, Literal

from pydantic import BaseModel, TypeAdapter

from . import Ergebnis, Regelverstoss, Spiel, gegner, lies_zug

LAENGE = 5
VERSUCHE = 6
_BUCHSTABEN = re.compile(r"^[A-ZÄÖÜ]+$")

Wertung = Literal["richtig", "anderswo", "nicht"]


def bewerte(geheim: str, versuch: str) -> list[Wertung]:
    wertung: list[Wertung] = ["nicht"] * LAENGE
    rest: Counter[str] = Counter()
    for i, (g, v) in enumerate(zip(geheim, versuch, strict=True)):
        if g == v:
            wertung[i] = "richtig"
        else:
            rest[g] += 1
    for i, v in enumerate(versuch):
        if wertung[i] == "nicht" and rest[v] > 0:
            wertung[i] = "anderswo"
            rest[v] -= 1
    return wertung


def _normal(wort: str) -> str:
    sauber = wort.strip().upper()
    if len(sauber) != LAENGE:
        raise Regelverstoss("Das Wort braucht genau fünf Buchstaben.")
    if not _BUCHSTABEN.match(sauber):
        raise Regelverstoss("Nur Buchstaben, bitte - Umlaute gehen, ß nicht.")
    return sauber


class Versuch(BaseModel):
    wort: str
    wertung: list[Wertung]


class WortZustand(BaseModel):
    woerter: list[str | None]
    versuche: list[list[Versuch]]
    beginner: int


class WortZug(BaseModel):
    art: Literal["verstecken", "raten"]
    wort: str


_ZUG: TypeAdapter[WortZug] = TypeAdapter(WortZug)


class WortSicht(BaseModel):
    spiel: Literal["wortduell"] = "wortduell"
    laenge: int = LAENGE
    phase: Literal["verstecken", "raten", "ende"]
    #: Je Platz das versteckte Wort - nur das eigene, am Ende beide.
    woerter: list[str | None]
    versteckt: list[bool]
    versuche: list[list[Versuch]]
    grenze: int
    am_zug: list[int]


def _erraten(versuche: list[Versuch]) -> int | None:
    for i, v in enumerate(versuche, start=1):
        if all(w == "richtig" for w in v.wertung):
            return i
    return None


def _grenze(z: WortZustand, sitz: int) -> int:
    anderer = _erraten(z.versuche[gegner(sitz) - 1])
    return min(VERSUCHE, anderer) if anderer is not None else VERSUCHE


def _raet_noch(z: WortZustand, sitz: int) -> bool:
    eigene = z.versuche[sitz - 1]
    return _erraten(eigene) is None and len(eigene) < _grenze(z, sitz)


def _phase(z: WortZustand) -> Literal["verstecken", "raten", "ende"]:
    if None in z.woerter:
        return "verstecken"
    if _raet_noch(z, 1) or _raet_noch(z, 2):
        return "raten"
    return "ende"


class Wortduell(Spiel[WortZustand]):
    kennung: ClassVar[str] = "wortduell"
    titel: ClassVar[str] = "Wortduell"
    familie = "raten"
    beschreibung: ClassVar[str] = "Ein Wort aus fünf Buchstaben verstecken, das andere erraten."
    ziel: ClassVar[str] = "Das Wort des anderen mit weniger Versuchen erraten."
    ablauf: ClassVar[tuple[str, ...]] = (
        "Jeder versteckt ein Wort aus fünf Buchstaben. Umlaute gehen, ß nicht.",
        (
            "Dann rät jeder in seinem Tempo. Grün: richtiger Buchstabe an der richtigen"
            " Stelle. Gelb: kommt vor, steht aber woanders. Grau: kommt nicht vor."
        ),
        (
            "Wer zuerst errät, setzt die Grenze - der andere hat noch so viele Versuche,"
            " wie er gebraucht hat. Nach sechs ist Schluss."
        ),
    )
    zustand_typ: ClassVar[type[BaseModel]] = WortZustand

    def neu(self, beginner: int, zufall: random.Random) -> WortZustand:
        return WortZustand(woerter=[None, None], versuche=[[], []], beginner=beginner)

    def ergebnis(self, zustand: WortZustand) -> Ergebnis | None:
        if _phase(zustand) != "ende":
            return None
        a = _erraten(zustand.versuche[0])
        b = _erraten(zustand.versuche[1])
        if a is None and b is None:
            return Ergebnis(gewinner=None, grund="Keiner hat es erraten")
        if a == b:
            return Ergebnis(gewinner=None, grund=f"Beide in {a} Versuchen")
        if b is None or (a is not None and a < b):
            return Ergebnis(gewinner=1, grund=f"Erraten in {a} Versuchen")
        return Ergebnis(gewinner=2, grund=f"Erraten in {b} Versuchen")

    def am_zug(self, zustand: WortZustand) -> frozenset[int]:
        match _phase(zustand):
            case "verstecken":
                return frozenset(s for s in (1, 2) if zustand.woerter[s - 1] is None)
            case "raten":
                return frozenset(s for s in (1, 2) if _raet_noch(zustand, s))
            case _:
                return frozenset()

    def ziehen(
        self, zustand: WortZustand, sitz: int, zug: Mapping[str, Any], zufall: random.Random
    ) -> WortZustand:
        gelesen = lies_zug(_ZUG, zug)
        if self.ergebnis(zustand) is not None:
            raise Regelverstoss("Die Partie ist vorbei.")
        wort = _normal(gelesen.wort)
        z = zustand.model_copy(deep=True)
        if gelesen.art == "verstecken":
            if z.woerter[sitz - 1] is not None:
                raise Regelverstoss("Dein Wort ist schon versteckt.")
            z.woerter[sitz - 1] = wort
            return z
        if _phase(z) == "verstecken":
            raise Regelverstoss("Erst müssen beide ein Wort verstecken.")
        if not _raet_noch(z, sitz):
            raise Regelverstoss("Du hast keine Versuche mehr.")
        geheim = z.woerter[gegner(sitz) - 1] or ""
        z.versuche[sitz - 1].append(Versuch(wort=wort, wertung=bewerte(geheim, wort)))
        return z

    def sicht(self, zustand: WortZustand, sitz: int | None) -> WortSicht:
        phase = _phase(zustand)
        woerter = [
            w if phase == "ende" or s == sitz else None for s, w in enumerate(zustand.woerter, 1)
        ]
        return WortSicht(
            phase=phase,
            woerter=woerter,
            versteckt=[w is not None for w in zustand.woerter],
            versuche=zustand.versuche,
            grenze=_grenze(zustand, sitz) if sitz else VERSUCHE,
            am_zug=sorted(self.am_zug(zustand)),
        )


WORTDUELL = Wortduell()
