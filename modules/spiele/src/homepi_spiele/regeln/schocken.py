"""Schocken - das Kneipen-Würfelspiel mit drei Würfeln und dreizehn Deckeln.

In der Mitte liegen dreizehn Deckel. Jede Runde würfeln beide, wer anfängt
(die **Vorlage**) bis zu dreimal - und legt damit fest, wie oft der andere
darf. Zwischen den Würfen darf man Würfel liegen lassen.

Von hoch nach tief:

- **Schock aus** (1-1-1): Der andere hat sofort verloren.
- **Schock** (1-1-X): X Deckel, also 2 bis 6.
- **General** (drei gleiche): 3 Deckel.
- **Straße** (drei in Folge): 2 Deckel.
- Sonst zählt die Zahl, der höchste Würfel vorn (6-4-2 ist 642): 1 Deckel.

Der Verlierer der Runde bekommt so viele Deckel, wie der Wurf des Gewinners
wert ist - erst aus der Mitte, ist sie leer, vom Gewinner. Wer am Ende alle
dreizehn hat, hat verloren. Gleich hoch: Wer weniger Würfe gebraucht hat,
gewinnt, sonst die Vorlage. Wer verliert, fängt die nächste Runde an.
"""

from __future__ import annotations

import random
from collections import Counter
from collections.abc import Mapping
from typing import Annotated, Any, ClassVar, Literal

from pydantic import BaseModel, Field, TypeAdapter

from . import Ergebnis, Regelverstoss, Spiel, gegner, lies_zug, pruefe_dran

DECKEL = 13
WUERFE = 3


def bewerte(wuerfel: list[int]) -> tuple[tuple[int, int], str, int]:
    """(Rang zum Vergleichen, Name, Deckel)."""
    w = sorted(wuerfel, reverse=True)
    zahl = Counter(w)
    if w == [1, 1, 1]:
        return (5, 0), "Schock aus", DECKEL
    if zahl[1] == 2:
        x = w[0]
        return (4, x), f"Schock {x}", x
    if len(zahl) == 1:
        return (3, w[0]), f"General {w[0]}", 3
    if w[0] - w[1] == 1 and w[1] - w[2] == 1:
        return (2, w[0]), "Straße " + "-".join(map(str, reversed(w))), 2
    return (1, 100 * w[0] + 10 * w[1] + w[2]), "".join(map(str, w)), 1


class Hand(BaseModel):
    wuerfel: list[int]
    wuerfe: int


class Runde(BaseModel):
    """Die letzte gewertete Runde - für den Satz auf der Tafel."""

    haende: list[Hand]
    namen: list[str]
    gewinner: int
    deckel: int


class SchockZustand(BaseModel):
    mitte: int = DECKEL
    deckel: list[int] = [0, 0]
    vorlage: int
    dran: int
    wuerfel: list[int] = [0, 0, 0]
    #: Wie oft der, der dran ist, schon gewürfelt hat.
    wuerfe: int = 0
    #: So oft darf der Zweite - die Vorlage legt es fest.
    grenze: int = WUERFE
    #: Die fertige Hand der Vorlage, solange der Zweite würfelt.
    erste: Hand | None = None
    letzte: Runde | None = None
    #: Schock aus beendet alles auf einen Schlag.
    schock_aus: int | None = None


class WuerfelnZug(BaseModel):
    art: Literal["wuerfeln"]
    #: Welche Würfel liegen bleiben (0 bis 2). Beim ersten Wurf keine.
    halten: list[int] = []


class FertigZug(BaseModel):
    art: Literal["fertig"]


_ZUG: TypeAdapter[WuerfelnZug | FertigZug] = TypeAdapter(
    Annotated[WuerfelnZug | FertigZug, Field(discriminator="art")]
)


class SchockSicht(BaseModel):
    spiel: Literal["schocken"] = "schocken"
    mitte: int
    deckel: list[int]
    vorlage: int
    dran: int | None
    wuerfel: list[int]
    wuerfe: int
    grenze: int
    #: Was der aktuelle Wurf wert wäre.
    name: str | None
    erste: Hand | None
    erste_name: str | None
    letzte: Runde | None
    am_zug: list[int]


class Schocken(Spiel[SchockZustand]):
    kennung: ClassVar[str] = "schocken"
    titel: ClassVar[str] = "Schocken"
    familie = "karten"
    beschreibung: ClassVar[str] = "Drei Würfel, dreizehn Deckel - wer zuletzt alle hat, verliert."
    ziel: ClassVar[str] = "Nicht alle dreizehn Deckel bekommen."
    ablauf: ClassVar[tuple[str, ...]] = (
        "Wer anfängt, würfelt bis zu dreimal - so oft darf danach auch der andere.",
        "Zwischen den Würfen darfst du Würfel liegen lassen.",
        "Am besten: Schock aus (1-1-1), dann Schock (1-1-X), General (drei gleiche), Straße.",
        "Sonst zählt die Zahl, der höchste Würfel vorn: 6-4-2 ist 642.",
        "Der Verlierer bekommt Deckel: Schock X bringt X, General 3, Straße 2, sonst 1.",
        "Erst aus der Mitte, dann vom Gewinner. Wer alle dreizehn hat, verliert. "
        "Schock aus beendet die Partie sofort.",
    )
    zustand_typ: ClassVar[type[BaseModel]] = SchockZustand

    def neu(self, beginner: int, zufall: random.Random) -> SchockZustand:
        return SchockZustand(vorlage=beginner, dran=beginner)

    def ergebnis(self, zustand: SchockZustand) -> Ergebnis | None:
        if zustand.schock_aus is not None:
            return Ergebnis(gewinner=zustand.schock_aus, grund="Schock aus!")
        for sitz in (1, 2):
            if zustand.mitte == 0 and zustand.deckel[sitz - 1] == DECKEL:
                return Ergebnis(gewinner=gegner(sitz), grund="Alle dreizehn Deckel beim anderen")
        return None

    def am_zug(self, zustand: SchockZustand) -> frozenset[int]:
        if self.ergebnis(zustand) is not None:
            return frozenset()
        return frozenset({zustand.dran})

    def ziehen(
        self, zustand: SchockZustand, sitz: int, zug: Mapping[str, Any], zufall: random.Random
    ) -> SchockZustand:
        befehl = lies_zug(_ZUG, zug)
        pruefe_dran(self, zustand, sitz)
        z = zustand.model_copy(deep=True)
        match befehl:
            case WuerfelnZug(halten=halten):
                if z.wuerfe >= z.grenze:
                    raise Regelverstoss("Mehr Würfe hast du nicht.")
                if z.wuerfe == 0 and halten:
                    raise Regelverstoss("Beim ersten Wurf rollen alle drei.")
                if len(set(halten)) != len(halten) or any(not 0 <= i < 3 for i in halten):
                    raise Regelverstoss("Diese Würfel gibt es nicht.")
                if len(halten) == 3:
                    raise Regelverstoss("Einen Würfel musst du schon werfen - sonst „Fertig“.")
                z.wuerfel = [
                    w if i in halten else zufall.randint(1, 6) for i, w in enumerate(z.wuerfel)
                ]
                z.wuerfe += 1
                if z.wuerfe >= z.grenze:
                    self._fertig(z)
            case FertigZug():
                if z.wuerfe == 0:
                    raise Regelverstoss("Erst einmal würfeln.")
                self._fertig(z)
        return z

    def _fertig(self, z: SchockZustand) -> None:
        hand = Hand(wuerfel=sorted(z.wuerfel, reverse=True), wuerfe=z.wuerfe)
        if z.erste is None:
            z.erste, z.grenze = hand, z.wuerfe
            z.dran, z.wuerfe, z.wuerfel = gegner(z.vorlage), 0, [0, 0, 0]
            return
        haende = [z.erste, hand] if z.vorlage == 1 else [hand, z.erste]
        self._werte(z, haende)

    def _werte(self, z: SchockZustand, haende: list[Hand]) -> None:
        bewertet = [bewerte(h.wuerfel) for h in haende]
        # Höher gewinnt, dann weniger Würfe, dann die Vorlage.
        schluessel = [
            (b[0], -h.wuerfe, int(sitz == z.vorlage))
            for sitz, (h, b) in enumerate(zip(haende, bewertet, strict=True), start=1)
        ]
        gewinner = 1 if schluessel[0] > schluessel[1] else 2
        verlierer = gegner(gewinner)
        anzahl = bewertet[gewinner - 1][2]
        z.letzte = Runde(
            haende=haende, namen=[b[1] for b in bewertet], gewinner=gewinner, deckel=anzahl
        )
        if bewertet[gewinner - 1][1] == "Schock aus":
            z.schock_aus = gewinner
            return
        aus_der_mitte = min(anzahl, z.mitte)
        z.mitte -= aus_der_mitte
        z.deckel[verlierer - 1] += aus_der_mitte
        rest = anzahl - aus_der_mitte
        if rest and z.mitte == 0:
            vom_gewinner = min(rest, z.deckel[gewinner - 1])
            z.deckel[gewinner - 1] -= vom_gewinner
            z.deckel[verlierer - 1] += vom_gewinner
        z.vorlage = z.dran = verlierer
        z.erste, z.grenze, z.wuerfe, z.wuerfel = None, WUERFE, 0, [0, 0, 0]

    def sicht(self, zustand: SchockZustand, sitz: int | None) -> SchockSicht:
        vorbei = self.ergebnis(zustand) is not None
        return SchockSicht(
            mitte=zustand.mitte,
            deckel=list(zustand.deckel),
            vorlage=zustand.vorlage,
            dran=None if vorbei else zustand.dran,
            wuerfel=list(zustand.wuerfel),
            wuerfe=zustand.wuerfe,
            grenze=zustand.grenze,
            name=bewerte(zustand.wuerfel)[1] if zustand.wuerfe else None,
            erste=zustand.erste,
            erste_name=bewerte(zustand.erste.wuerfel)[1] if zustand.erste else None,
            letzte=zustand.letzte,
            am_zug=sorted(self.am_zug(zustand)),
        )


SCHOCKEN = Schocken()
