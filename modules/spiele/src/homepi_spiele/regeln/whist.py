"""Whist - das alte Stichspiel zu viert.

Platz 1 und 3 gegen 2 und 4, 52 Karten, jeder dreizehn. Die letzte Karte
des Gebers zeigt die Trumpffarbe. Farbe muss bedient werden; wer nicht
kann, darf trumpfen oder abwerfen. Den Stich nimmt der höchste Trumpf,
sonst die höchste Karte der ausgespielten Farbe.

Nach dreizehn Stichen bekommt das Team mit mehr als sechs Stichen je
Stich darüber einen Punkt. Wer zuerst fünf Punkte hat, gewinnt.
"""

from __future__ import annotations

import random
from collections.abc import Mapping
from typing import Any, ClassVar, Literal

from pydantic import BaseModel, TypeAdapter

from . import Ergebnis, Modus, Regelverstoss, Spiel, lies_zug
from .karten import ALLE_RAENGE, FARBNAME, blatt, farbe, rang, sortiert

ZIEL = 5
HAND = 13


def _team(sitz: int) -> int:
    return 1 if sitz % 2 else 2


def _naechster(sitz: int) -> int:
    return sitz % 4 + 1


class WhistZustand(BaseModel):
    haende: list[list[str]]
    trumpf: str
    trumpfkarte: str
    #: Der laufende Stich: [Platz, Karte] in der Reihenfolge des Legens.
    stich: list[tuple[int, str]] = []
    letzter_stich: list[tuple[int, str]] | None = None
    letzter_sieger: int | None = None
    #: Stiche dieser Runde je Team.
    stiche: list[int] = [0, 0]
    punkte: list[int] = [0, 0]
    dran: int
    #: Wer in dieser Runde zuerst ausspielt.
    vorhand: int
    phase: Literal["spiel", "auswertung"] = "spiel"
    runde: int = 1
    beginner: int


class LegenZug(BaseModel):
    art: Literal["legen"]
    karte: str


class WeiterZug(BaseModel):
    art: Literal["weiter"]


_ZUG: TypeAdapter[LegenZug | WeiterZug] = TypeAdapter(LegenZug | WeiterZug)


class WhistSicht(BaseModel):
    spiel: Literal["whist"] = "whist"
    hand: list[str] | None
    spielbar: list[str]
    karten: list[int]
    stich: list[tuple[int, str]]
    letzter_stich: list[tuple[int, str]] | None
    letzter_sieger: int | None
    trumpf: str
    trumpfkarte: str
    stiche: list[int]
    punkte: list[int]
    ziel: int = ZIEL
    dran: int | None
    vorhand: int
    phase: Literal["spiel", "auswertung"]
    runde: int
    team: int | None


def _wert(karte: str) -> int:
    return ALLE_RAENGE.index(rang(karte))


def _sieger(stich: list[tuple[int, str]], trumpf: str) -> int:
    ausgespielt = farbe(stich[0][1])

    def staerke(eintrag: tuple[int, str]) -> tuple[int, int]:
        karte = eintrag[1]
        if farbe(karte) == trumpf:
            return (2, _wert(karte))
        if farbe(karte) == ausgespielt:
            return (1, _wert(karte))
        return (0, 0)

    return max(stich, key=staerke)[0]


def _erlaubt(z: WhistZustand, sitz: int) -> list[str]:
    hand = z.haende[sitz - 1]
    if not z.stich:
        return list(hand)
    ausgespielt = farbe(z.stich[0][1])
    passend = [k for k in hand if farbe(k) == ausgespielt]
    return passend or list(hand)


def _austeilen(vorhand: int, zufall: random.Random) -> dict[str, Any]:
    karten = blatt(ALLE_RAENGE, zufall)
    haende: list[list[str]] = [[], [], [], []]
    sitz = vorhand
    for karte in karten:
        haende[sitz - 1].append(karte)
        sitz = _naechster(sitz)
    # Die letzte Karte bekommt der Geber - der Platz vor der Vorhand.
    letzte = karten[-1]
    return {
        "haende": haende,
        "trumpf": farbe(letzte),
        "trumpfkarte": letzte,
        "vorhand": vorhand,
        "dran": vorhand,
    }


class Whist(Spiel[WhistZustand]):
    kennung: ClassVar[str] = "whist"
    titel: ClassVar[str] = "Whist"
    familie = "karten"
    modus: ClassVar[Modus] = "teams"
    beschreibung: ClassVar[str] = "Stiche sammeln zu viert - mit Trumpf, ohne Reden."
    ziel: ClassVar[str] = "Mit deinem Team zuerst fünf Punkte."
    ablauf: ClassVar[tuple[str, ...]] = (
        "Platz 1 und 3 spielen gegen 2 und 4. Jeder bekommt dreizehn Karten.",
        "Die letzte Karte des Gebers zeigt die Trumpffarbe.",
        "Wer ausspielt, legt eine beliebige Karte. Die anderen müssen die Farbe bedienen.",
        "Wer nicht bedienen kann, darf trumpfen oder irgendeine Karte abwerfen.",
        "Den Stich nimmt der höchste Trumpf, sonst die höchste Karte der Farbe. Er spielt aus.",
        "Jeder Stich über sechs ist ein Punkt fürs Team. Wer zuerst fünf hat, gewinnt.",
    )
    zustand_typ: ClassVar[type[BaseModel]] = WhistZustand

    def neu(self, beginner: int, zufall: random.Random) -> WhistZustand:
        return WhistZustand(beginner=beginner, **_austeilen(beginner, zufall))

    def ergebnis(self, zustand: WhistZustand) -> Ergebnis | None:
        a, b = zustand.punkte
        if max(a, b) < ZIEL:
            return None
        return Ergebnis(gewinner=1 if a > b else 2, grund=f"{max(a, b)} zu {min(a, b)} Punkte")

    def am_zug(self, zustand: WhistZustand) -> frozenset[int]:
        if self.ergebnis(zustand):
            return frozenset()
        if zustand.phase == "auswertung":
            return frozenset({1, 2, 3, 4})
        return frozenset({zustand.dran})

    def ziehen(
        self, zustand: WhistZustand, sitz: int, zug: Mapping[str, Any], zufall: random.Random
    ) -> WhistZustand:
        gelesen = lies_zug(_ZUG, zug)
        if self.ergebnis(zustand) is not None:
            raise Regelverstoss("Die Partie ist vorbei.")
        if sitz not in (1, 2, 3, 4):
            raise Regelverstoss("Du spielst bei dieser Partie nicht mit.")
        z = zustand.model_copy(deep=True)
        if isinstance(gelesen, WeiterZug):
            if z.phase != "auswertung":
                raise Regelverstoss("Die Runde läuft noch.")
            vorhand = _naechster(z.vorhand)
            for schluessel, wert in _austeilen(vorhand, zufall).items():
                setattr(z, schluessel, wert)
            z.stich, z.letzter_stich, z.letzter_sieger = [], None, None
            z.stiche = [0, 0]
            z.phase = "spiel"
            z.runde += 1
            return z
        if z.phase != "spiel":
            raise Regelverstoss("Die Runde ist vorbei - weiter geht es mit der nächsten.")
        if sitz != z.dran:
            raise Regelverstoss("Du bist nicht dran.")
        hand = z.haende[sitz - 1]
        if gelesen.karte not in hand:
            raise Regelverstoss("Diese Karte hast du nicht auf der Hand.")
        if gelesen.karte not in _erlaubt(z, sitz):
            gefragt = FARBNAME[farbe(z.stich[0][1])]
            raise Regelverstoss(f"Du musst {gefragt} bedienen.")
        hand.remove(gelesen.karte)
        z.stich.append((sitz, gelesen.karte))
        if len(z.stich) < 4:
            z.dran = _naechster(sitz)
            return z
        sieger = _sieger(z.stich, z.trumpf)
        z.stiche[_team(sieger) - 1] += 1
        z.letzter_stich, z.letzter_sieger = z.stich, sieger
        z.stich = []
        z.dran = sieger
        if not any(z.haende):
            for t in (0, 1):
                z.punkte[t] += max(0, z.stiche[t] - 6)
            z.phase = "auswertung"
        return z

    def sicht(self, zustand: WhistZustand, sitz: int | None) -> WhistSicht:
        laeuft = self.ergebnis(zustand) is None and zustand.phase == "spiel"
        hand = sortiert(zustand.haende[sitz - 1]) if sitz else None
        return WhistSicht(
            hand=hand,
            spielbar=_erlaubt(zustand, sitz) if sitz and laeuft and sitz == zustand.dran else [],
            karten=[len(h) for h in zustand.haende],
            stich=zustand.stich,
            letzter_stich=zustand.letzter_stich,
            letzter_sieger=zustand.letzter_sieger,
            trumpf=zustand.trumpf,
            trumpfkarte=zustand.trumpfkarte,
            stiche=zustand.stiche,
            punkte=zustand.punkte,
            dran=zustand.dran if laeuft else None,
            vorhand=zustand.vorhand,
            phase=zustand.phase,
            runde=zustand.runde,
            team=_team(sitz) if sitz else None,
        )


WHIST = Whist()
