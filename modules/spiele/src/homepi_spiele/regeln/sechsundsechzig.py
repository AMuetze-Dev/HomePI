"""Sechsundsechzig.

24 Karten: Ass (11 Augen), Zehn (10), König (4), Dame (3), Bube (2), Neun
(0). Jeder bekommt sechs; die nächste Karte liegt offen und bestimmt die
Trumpffarbe, der Rest ist der Talon.

Wer ausspielt, legt eine beliebige Karte; der andere legt eine dazu. Die
höhere Karte der ausgespielten Farbe sticht, Trumpf sticht jede andere
Farbe. Wer sticht, bekommt die Augen beider Karten, zieht zuerst nach und
spielt aus. Die offene Trumpfkarte wird als Letztes gezogen.

- Solange der Talon da ist, muss man nicht bedienen.
- Danach gilt **Farbzwang** und **Stichzwang**: bedienen und, wenn es geht,
  überstechen; wer nicht bedienen kann, muss trumpfen.
- **Melden:** Wer König oder Dame ausspielt und die andere Karte derselben
  Farbe hält, meldet 20, in Trumpf 40. Das geschieht hier von selbst, zählt
  aber erst, wenn man einen Stich hat.
- Wer die Trumpf-Neun hält und ausspielt, darf sie gegen die offene
  Trumpfkarte tauschen, solange noch mindestens zwei Karten im Talon sind.

Wer zuerst 66 Augen hat, gewinnt die Runde - das merkt das Spiel selbst.
Hat keiner 66, gewinnt der letzte Stich. Der Sieger bekommt Spielpunkte: 3,
wenn der andere keinen Stich hat, 2, wenn er unter 33 Augen blieb, sonst 1.
Wer zuerst 7 Spielpunkte hat, gewinnt die Partie.
"""

from __future__ import annotations

import random
from collections.abc import Mapping
from typing import Any, ClassVar, Literal

from pydantic import BaseModel, TypeAdapter

from . import Ergebnis, Regelverstoss, Spiel, gegner, lies_zug, pruefe_dran
from .karten import FARBNAME, blatt, farbe, rang, sortiert

RAENGE = ("9", "B", "D", "K", "10", "A")
AUGEN = {"9": 0, "B": 2, "D": 3, "K": 4, "10": 10, "A": 11}
ZIEL = 66
SPIELPUNKTE = 7
HAND = 6


class SechsZustand(BaseModel):
    talon: list[str]
    trumpfkarte: str | None
    trumpf: str
    haende: list[list[str]]
    dran: int
    beginner: int
    rundenbeginner: int
    ausspieler: int
    runde: int = 1
    #: Die Karten im laufenden Stich: [Platz, Karte].
    stich: list[tuple[int, str]] = []
    letzter_stich: list[tuple[int, str]] | None = None
    stichsieger: int | None = None
    #: Augen je Platz, mit den Meldungen, die schon zählen.
    punkte: list[int] = [0, 0]
    #: Gemeldet, aber noch ohne Stich - zählt mit dem ersten.
    gemeldet: list[int] = [0, 0]
    stiche: list[int] = [0, 0]
    meldungen: list[tuple[int, str, int]] = []
    spielpunkte: list[int] = [0, 0]
    phase: Literal["spiel", "auswertung"] = "spiel"
    rundensieger: int | None = None
    gewinn: int = 0
    grund: str | None = None


class LegenZug(BaseModel):
    art: Literal["legen"]
    karte: str


class EinfachZug(BaseModel):
    art: Literal["tauschen", "weiter"]


_ZUG: TypeAdapter[LegenZug | EinfachZug] = TypeAdapter(LegenZug | EinfachZug)


class SechsSicht(BaseModel):
    spiel: Literal["sechsundsechzig"] = "sechsundsechzig"
    hand: list[str] | None
    spielbar: list[str]
    darf_tauschen: bool
    karten: list[int]
    talon: int
    trumpfkarte: str | None
    trumpf: str
    stich: list[tuple[int, str]]
    letzter_stich: list[tuple[int, str]] | None
    stichsieger: int | None
    punkte: list[int]
    stiche: list[int]
    meldungen: list[tuple[int, str, int]]
    spielpunkte: list[int]
    dran: int | None
    phase: Literal["spiel", "auswertung"]
    runde: int
    rundensieger: int | None
    gewinn: int
    grund: str | None


def _sticht(z: SechsZustand, erste: str, zweite: str) -> bool:
    """Schlägt die zweite Karte die ausgespielte erste?"""
    if farbe(zweite) == farbe(erste):
        return RAENGE.index(rang(zweite)) > RAENGE.index(rang(erste))
    return farbe(zweite) == z.trumpf


def _zu(z: SechsZustand) -> bool:
    return not z.talon and z.trumpfkarte is None


def _erlaubt(z: SechsZustand, sitz: int) -> list[str]:
    hand = z.haende[sitz - 1]
    if not z.stich or not _zu(z):
        return list(hand)
    erste = z.stich[0][1]
    gleiche = [k for k in hand if farbe(k) == farbe(erste)]
    if gleiche:
        hoeher = [k for k in gleiche if _sticht(z, erste, k)]
        return hoeher or gleiche
    trumpf = [k for k in hand if farbe(k) == z.trumpf]
    return trumpf or list(hand)


def _darf_tauschen(z: SechsZustand, sitz: int) -> bool:
    return (
        z.phase == "spiel"
        and z.dran == sitz
        and not z.stich
        and z.trumpfkarte is not None
        and len(z.talon) >= 2
        and f"{z.trumpf}-9" in z.haende[sitz - 1]
    )


def _nachziehen(z: SechsZustand, sitz: int) -> None:
    if z.talon:
        z.haende[sitz - 1].append(z.talon.pop())
    elif z.trumpfkarte is not None:
        z.haende[sitz - 1].append(z.trumpfkarte)
        z.trumpfkarte = None


def _runde_aus(z: SechsZustand, sieger: int, grund: str) -> None:
    verlierer = gegner(sieger)
    if z.stiche[verlierer - 1] == 0:
        gewinn, art = 3, "schwarz"
    elif z.punkte[verlierer - 1] < 33:
        gewinn, art = 2, "Schneider"
    else:
        gewinn, art = 1, None
    z.phase = "auswertung"
    z.rundensieger = sieger
    z.gewinn = gewinn
    z.grund = f"{grund} - {art}" if art else grund
    z.spielpunkte[sieger - 1] += gewinn
    z.dran = sieger


def _austeilen(z: SechsZustand, zufall: random.Random) -> None:
    karten = blatt(RAENGE, zufall)
    z.haende = [karten[:HAND], karten[HAND : 2 * HAND]]
    z.trumpfkarte = karten[2 * HAND]
    z.trumpf = farbe(z.trumpfkarte)
    z.talon = karten[2 * HAND + 1 :]
    z.dran = z.ausspieler = z.rundenbeginner
    z.stich = []
    z.letzter_stich = None
    z.stichsieger = None
    z.punkte = [0, 0]
    z.gemeldet = [0, 0]
    z.stiche = [0, 0]
    z.meldungen = []
    z.phase = "spiel"
    z.rundensieger = None
    z.gewinn = 0
    z.grund = None


class Sechsundsechzig(Spiel[SechsZustand]):
    kennung: ClassVar[str] = "sechsundsechzig"
    titel: ClassVar[str] = "Sechsundsechzig"
    familie = "karten"
    beschreibung: ClassVar[str] = "Stiche sammeln, König und Dame melden, als Erster 66."
    ziel: ClassVar[str] = "Als Erster 66 Augen in einer Runde - und zuerst 7 Spielpunkte."
    ablauf: ClassVar[tuple[str, ...]] = (
        (
            "Augen: Ass 11, Zehn 10, König 4, Dame 3, Bube 2, Neun 0. Die offene Karte"
            " unter dem Talon bestimmt Trumpf."
        ),
        (
            "Einer spielt aus, der andere legt dazu. Die höhere Karte der Farbe sticht,"
            " Trumpf sticht alles andere. Wer sticht, zieht zuerst nach und spielt aus."
        ),
        (
            "Solange der Talon da ist, musst du nicht bedienen. Danach musst du bedienen"
            " und überstechen, sonst trumpfen."
        ),
        (
            "Spielst du König oder Dame aus und hast die andere derselben Farbe, meldest"
            " du 20 - in Trumpf 40. Das zählt, sobald du einen Stich hast."
        ),
        "Mit der Trumpf-Neun darfst du die offene Trumpfkarte eintauschen.",
        (
            "Wer 66 Augen hat, gewinnt die Runde: 3 Spielpunkte, wenn der andere keinen"
            " Stich hat, 2 unter 33 Augen, sonst 1."
        ),
    )
    zustand_typ: ClassVar[type[BaseModel]] = SechsZustand

    def neu(self, beginner: int, zufall: random.Random) -> SechsZustand:
        z = SechsZustand(
            talon=[],
            trumpfkarte=None,
            trumpf="herz",
            haende=[[], []],
            dran=beginner,
            beginner=beginner,
            rundenbeginner=beginner,
            ausspieler=beginner,
        )
        _austeilen(z, zufall)
        return z

    def ergebnis(self, zustand: SechsZustand) -> Ergebnis | None:
        a, b = zustand.spielpunkte
        if max(a, b) < SPIELPUNKTE:
            return None
        return Ergebnis(gewinner=1 if a > b else 2, grund=f"{max(a, b)} zu {min(a, b)} Spielpunkte")

    def am_zug(self, zustand: SechsZustand) -> frozenset[int]:
        if self.ergebnis(zustand):
            return frozenset()
        if zustand.phase == "auswertung":
            return frozenset({1, 2})
        return frozenset({zustand.dran})

    def ziehen(
        self, zustand: SechsZustand, sitz: int, zug: Mapping[str, Any], zufall: random.Random
    ) -> SechsZustand:
        gelesen = lies_zug(_ZUG, zug)
        pruefe_dran(self, zustand, sitz)
        z = zustand.model_copy(deep=True)
        if z.phase == "auswertung":
            if gelesen.art != "weiter":
                raise Regelverstoss("Die Runde ist aus - weiter mit der nächsten.")
            z.runde += 1
            z.rundenbeginner = gegner(z.rundenbeginner)
            _austeilen(z, zufall)
            return z
        if isinstance(gelesen, EinfachZug):
            if gelesen.art != "tauschen" or not _darf_tauschen(z, sitz):
                raise Regelverstoss("Tauschen geht nur mit der Trumpf-Neun, vor dem Ausspielen.")
            hand = z.haende[sitz - 1]
            neun = f"{z.trumpf}-9"
            hand[hand.index(neun)] = z.trumpfkarte or neun
            z.trumpfkarte = neun
            return z
        karte = gelesen.karte
        hand = z.haende[sitz - 1]
        if karte not in hand:
            raise Regelverstoss("Diese Karte hast du nicht auf der Hand.")
        if karte not in _erlaubt(z, sitz):
            erste = z.stich[0][1]
            if any(farbe(k) == farbe(erste) for k in hand):
                if farbe(karte) == farbe(erste):
                    raise Regelverstoss("Du musst stechen, wenn du kannst.")
                raise Regelverstoss(f"Du musst {FARBNAME[farbe(erste)]} bedienen.")
            raise Regelverstoss("Du kannst nicht bedienen - also musst du trumpfen.")
        hand.remove(karte)
        if not z.stich:
            if self._melde(z, sitz, karte):
                return z
            z.stich = [(sitz, karte)]
            z.dran = gegner(sitz)
            return z
        z.stich.append((sitz, karte))
        erster, erste = z.stich[0]
        sieger = sitz if _sticht(z, erste, karte) else erster
        s = sieger - 1
        z.punkte[s] += AUGEN[rang(erste)] + AUGEN[rang(karte)]
        z.stiche[s] += 1
        z.punkte[s] += z.gemeldet[s]
        z.gemeldet[s] = 0
        z.letzter_stich = z.stich
        z.stichsieger = sieger
        z.stich = []
        if z.punkte[s] >= ZIEL:
            _runde_aus(z, sieger, f"{z.punkte[s]} Augen")
            return z
        _nachziehen(z, sieger)
        _nachziehen(z, gegner(sieger))
        if not z.haende[0] and not z.haende[1]:
            _runde_aus(z, sieger, "Letzter Stich")
            return z
        z.dran = z.ausspieler = sieger
        return z

    @staticmethod
    def _melde(z: SechsZustand, sitz: int, karte: str) -> bool:
        """Meldet König und Dame, wenn es geht. Wahr, wenn damit die Runde aus ist."""
        partner = {"K": "D", "D": "K"}.get(rang(karte))
        if partner is None or f"{farbe(karte)}-{partner}" not in z.haende[sitz - 1]:
            return False
        if any(m[0] == sitz and m[1] == farbe(karte) for m in z.meldungen):
            return False
        wert = 40 if farbe(karte) == z.trumpf else 20
        z.meldungen.append((sitz, farbe(karte), wert))
        if z.stiche[sitz - 1]:
            z.punkte[sitz - 1] += wert
            if z.punkte[sitz - 1] >= ZIEL:
                z.haende[sitz - 1].append(karte)
                _runde_aus(z, sitz, f"{z.punkte[sitz - 1]} Augen mit Meldung")
                return True
        else:
            z.gemeldet[sitz - 1] += wert
        return False

    def sicht(self, zustand: SechsZustand, sitz: int | None) -> SechsSicht:
        spielt = zustand.phase == "spiel" and not self.ergebnis(zustand)
        hand = sortiert(zustand.haende[sitz - 1], RAENGE) if sitz else None
        spielbar = (
            sortiert(_erlaubt(zustand, sitz), RAENGE)
            if sitz and spielt and zustand.dran == sitz
            else []
        )
        return SechsSicht(
            hand=hand,
            spielbar=spielbar,
            darf_tauschen=bool(sitz) and spielt and _darf_tauschen(zustand, sitz or 0),
            karten=[len(h) for h in zustand.haende],
            talon=len(zustand.talon),
            trumpfkarte=zustand.trumpfkarte,
            trumpf=zustand.trumpf,
            stich=zustand.stich,
            letzter_stich=zustand.letzter_stich,
            stichsieger=zustand.stichsieger,
            punkte=zustand.punkte,
            stiche=zustand.stiche,
            meldungen=zustand.meldungen,
            spielpunkte=zustand.spielpunkte,
            dran=zustand.dran if spielt else None,
            phase=zustand.phase,
            runde=zustand.runde,
            rundensieger=zustand.rundensieger,
            gewinn=zustand.gewinn,
            grund=zustand.grund,
        )


SECHSUNDSECHZIG = Sechsundsechzig()
