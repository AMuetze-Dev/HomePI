"""Stichauftrag - ein Stichspiel, gemeinsam gegen die Aufträge.

40 Karten: rot, gelb, grün, blau je 1 bis 9 und vier **Raketen** (Trumpf,
1 bis 4). Jeder bekommt 13, der Rest bleibt verdeckt im Kasten.

1. **Stufe:** Einer von beiden wählt, wie viele Aufträge es werden (1-6).
2. **Aufträge:** Aus den Karten auf den Händen werden so viele aufgedeckt.
   Reihum nimmt jeder einen - der mit der höchsten Rakete zuerst.
3. **Spiel:** Ausspielen, Farbe bedienen (wer nicht kann, darf alles, auch
   eine Rakete). Die höchste Rakete gewinnt den Stich, sonst die höchste
   Karte der ausgespielten Farbe. Wer gewinnt, spielt aus.

Ein Auftrag ist erfüllt, wenn sein Besitzer den Stich mit dieser Karte
gewinnt. Gewinnt ihn der andere, ist die Partie verloren. Über die Karten
reden ist verboten - einmal pro Partie darf jeder eine Karte **melden**:
seine höchste, niedrigste oder einzige einer Farbe.
"""

from __future__ import annotations

import random
from collections.abc import Mapping
from typing import Any, ClassVar, Literal

from pydantic import BaseModel, Field, TypeAdapter

from . import Ergebnis, Regelverstoss, Spiel, gegner, lies_zug

FARBEN = ("rot", "gelb", "gruen", "blau")
TRUMPF = "rakete"
FARBNAME = {"rot": "Rot", "gelb": "Gelb", "gruen": "Grün", "blau": "Blau", "rakete": "Rakete"}
HAND = 13
AUFTRAEGE_HOECHSTENS = 6


def farbe(karte: str) -> str:
    return karte.split("-")[0]


def zahl(karte: str) -> int:
    return int(karte.split("-")[1])


def name(karte: str) -> str:
    return f"{FARBNAME.get(farbe(karte), farbe(karte))} {zahl(karte)}"


def sortiert(hand: list[str]) -> list[str]:
    reihe = (*FARBEN, TRUMPF)
    return sorted(hand, key=lambda k: (reihe.index(farbe(k)), zahl(k)))


def gewinner_des_stichs(stich: list[tuple[int, str]]) -> int:
    trumpf = [(zahl(k), s) for s, k in stich if farbe(k) == TRUMPF]
    if trumpf:
        return max(trumpf)[1]
    angespielt = farbe(stich[0][1])
    return max((zahl(k), s) for s, k in stich if farbe(k) == angespielt)[1]


class Auftrag(BaseModel):
    karte: str
    sitz: int
    erledigt: bool = False


class Meldung(BaseModel):
    karte: str
    art: Literal["hoechste", "niedrigste", "einzige"]


class StichZustand(BaseModel):
    haende: list[list[str]]
    phase: Literal["stufe", "auftraege", "spiel"] = "stufe"
    angebot: list[str] = []
    auftraege: list[Auftrag] = []
    stich: list[tuple[int, str]] = []
    letzter_stich: list[tuple[int, str]] = []
    stiche: list[int] = [0, 0]
    meldungen: list[Meldung | None] = [None, None]
    kommandant: int
    ausspieler: int
    dran: int
    beginner: int
    verfehlt: str | None = None
    aufgeloest: bool = False
    letztes: tuple[int, str] | None = None


class StufeZug(BaseModel):
    art: Literal["stufe"]
    anzahl: int = Field(ge=1, le=AUFTRAEGE_HOECHSTENS)


class NehmenZug(BaseModel):
    art: Literal["nehmen"]
    karte: str


class LegenZug(BaseModel):
    art: Literal["legen"]
    karte: str


class MeldenZug(BaseModel):
    art: Literal["melden"]
    karte: str


_StichZug = StufeZug | NehmenZug | LegenZug | MeldenZug
_ZUG: TypeAdapter[_StichZug] = TypeAdapter(_StichZug)


class StichSicht(BaseModel):
    spiel: Literal["stichauftrag"] = "stichauftrag"
    hand: list[str] | None
    spielbar: list[str]
    karten: list[int]
    phase: str
    angebot: list[str]
    auftraege: list[Auftrag]
    stich: list[tuple[int, str]]
    letzter_stich: list[tuple[int, str]]
    stiche: list[int]
    meldungen: list[Meldung | None]
    kommandant: int
    dran: int | None
    letztes: tuple[int, str] | None


def _bedienen(hand: list[str], stich: list[tuple[int, str]]) -> list[str]:
    """Was gelegt werden darf."""
    if not stich:
        return list(hand)
    angespielt = farbe(stich[0][1])
    passend = [k for k in hand if farbe(k) == angespielt]
    return passend or list(hand)


class Stichauftrag(Spiel[StichZustand]):
    kennung: ClassVar[str] = "stichauftrag"
    titel: ClassVar[str] = "Stichauftrag"
    familie = "karten"
    modus = "gemeinsam"
    beschreibung: ClassVar[str] = "Stiche spielen, Aufträge erfüllen - ohne über Karten zu reden."
    ziel: ClassVar[str] = "Jeder gewinnt genau die Stiche, in denen seine Auftragskarten liegen."
    ablauf: ClassVar[tuple[str, ...]] = (
        "Wählt, wie viele Aufträge ihr euch zutraut. Jeder nimmt reihum einen.",
        "Ausspielen, Farbe bedienen. Wer nicht bedienen kann, legt, was er will.",
        "Raketen sind Trumpf. Sonst gewinnt die höchste Karte der ausgespielten Farbe.",
        "Gewinnst du den Stich mit deiner Auftragskarte, ist der Auftrag erfüllt.",
        "Über Karten reden ist verboten. Einmal darf jeder eine Karte melden.",
    )
    zustand_typ: ClassVar[type[BaseModel]] = StichZustand

    def neu(self, beginner: int, zufall: random.Random) -> StichZustand:
        karten = [f"{f}-{n}" for f in FARBEN for n in range(1, 10)]
        karten += [f"{TRUMPF}-{n}" for n in range(1, 5)]
        zufall.shuffle(karten)
        haende = [karten[:HAND], karten[HAND : 2 * HAND]]
        raketen = [(zahl(k), s) for s in (1, 2) for k in haende[s - 1] if farbe(k) == TRUMPF]
        kommandant = max(raketen)[1] if raketen else beginner
        return StichZustand(
            haende=haende,
            kommandant=kommandant,
            ausspieler=kommandant,
            dran=kommandant,
            beginner=beginner,
        )

    def ergebnis(self, zustand: StichZustand) -> Ergebnis | None:
        if zustand.aufgeloest:
            return Ergebnis(gewinner=None, grund="Aufgegeben", gemeinsam=True)
        if zustand.verfehlt:
            return Ergebnis(
                gewinner=None,
                grund=f"Auftrag {name(zustand.verfehlt)} verfehlt",
                gemeinsam=True,
                geschafft=False,
            )
        if zustand.phase == "spiel" and all(a.erledigt for a in zustand.auftraege):
            n = len(zustand.auftraege)
            satz = "Der Auftrag ist erfüllt" if n == 1 else f"Alle {n} Aufträge erfüllt"
            return Ergebnis(gewinner=None, grund=satz, gemeinsam=True, geschafft=True)
        if zustand.phase == "spiel" and not any(zustand.haende):
            return Ergebnis(gewinner=None, grund="Keine Karten mehr", gemeinsam=True)
        return None

    def am_zug(self, zustand: StichZustand) -> frozenset[int]:
        if self.ergebnis(zustand):
            return frozenset()
        if zustand.phase == "stufe":
            return frozenset({1, 2})
        return frozenset({zustand.dran})

    def aufloesen(self, zustand: StichZustand) -> StichZustand:
        return zustand.model_copy(update={"aufgeloest": True})

    def ziehen(
        self, zustand: StichZustand, sitz: int, zug: Mapping[str, Any], zufall: random.Random
    ) -> StichZustand:
        gelesen = lies_zug(_ZUG, zug)
        if self.ergebnis(zustand) is not None:
            raise Regelverstoss("Die Partie ist vorbei.")
        z = zustand.model_copy(deep=True)
        if isinstance(gelesen, MeldenZug):
            return self._melden(z, sitz, gelesen.karte)
        if isinstance(gelesen, StufeZug):
            if z.phase != "stufe":
                raise Regelverstoss("Die Aufträge stehen schon fest.")
            farbig = [k for h in z.haende for k in h if farbe(k) != TRUMPF]
            z.angebot = zufall.sample(farbig, gelesen.anzahl)
            z.phase = "auftraege"
            z.dran = z.kommandant
            z.letztes = (sitz, f"wählt {gelesen.anzahl} Aufträge")
            return z
        if z.phase == "stufe":
            raise Regelverstoss("Erst wählen, wie viele Aufträge es werden.")
        if sitz != z.dran:
            raise Regelverstoss("Du bist nicht dran.")
        if isinstance(gelesen, NehmenZug):
            if z.phase != "auftraege":
                raise Regelverstoss("Die Aufträge sind schon verteilt.")
            if gelesen.karte not in z.angebot:
                raise Regelverstoss("Dieser Auftrag liegt nicht im Angebot.")
            z.angebot.remove(gelesen.karte)
            z.auftraege.append(Auftrag(karte=gelesen.karte, sitz=sitz))
            z.letztes = (sitz, f"nimmt den Auftrag {name(gelesen.karte)}")
            if z.angebot:
                z.dran = gegner(sitz)
            else:
                z.phase = "spiel"
                z.dran = z.ausspieler = z.kommandant
            return z
        if z.phase != "spiel":
            raise Regelverstoss("Erst die Aufträge verteilen.")
        return self._legen(z, sitz, gelesen.karte)

    def _melden(self, z: StichZustand, sitz: int, karte: str) -> StichZustand:
        if z.phase != "spiel":
            raise Regelverstoss("Gemeldet wird erst, wenn die Aufträge verteilt sind.")
        if z.stich:
            raise Regelverstoss("Mitten im Stich wird nicht gemeldet.")
        if z.meldungen[sitz - 1] is not None:
            raise Regelverstoss("Du hast schon gemeldet - einmal pro Partie.")
        hand = z.haende[sitz - 1]
        if karte not in hand:
            raise Regelverstoss("Diese Karte ist nicht in deiner Hand.")
        if farbe(karte) == TRUMPF:
            raise Regelverstoss("Eine Rakete wird nicht gemeldet.")
        gleiche = sorted(zahl(k) for k in hand if farbe(k) == farbe(karte))
        art: Literal["hoechste", "niedrigste", "einzige"]
        if len(gleiche) == 1:
            art = "einzige"
        elif zahl(karte) == gleiche[-1]:
            art = "hoechste"
        elif zahl(karte) == gleiche[0]:
            art = "niedrigste"
        else:
            raise Regelverstoss(
                "Melden geht nur mit deiner höchsten, niedrigsten oder einzigen Karte einer Farbe."
            )
        z.meldungen[sitz - 1] = Meldung(karte=karte, art=art)
        z.letztes = (sitz, f"meldet {name(karte)}")
        return z

    def _legen(self, z: StichZustand, sitz: int, karte: str) -> StichZustand:
        hand = z.haende[sitz - 1]
        if karte not in hand:
            raise Regelverstoss("Diese Karte ist nicht in deiner Hand.")
        if karte not in _bedienen(hand, z.stich):
            raise Regelverstoss("Du musst Farbe bedienen.")
        hand.remove(karte)
        z.stich.append((sitz, karte))
        z.letztes = (sitz, f"legt {name(karte)}")
        if len(z.stich) < 2:
            z.dran = gegner(sitz)
            return z
        sieger = gewinner_des_stichs(z.stich)
        z.stiche[sieger - 1] += 1
        for auftrag in z.auftraege:
            if any(k == auftrag.karte for _, k in z.stich):
                if sieger == auftrag.sitz:
                    auftrag.erledigt = True
                else:
                    z.verfehlt = auftrag.karte
        z.letzter_stich = z.stich
        z.stich = []
        z.dran = z.ausspieler = sieger
        return z

    def sicht(self, zustand: StichZustand, sitz: int | None) -> StichSicht:
        vorbei = self.ergebnis(zustand) is not None
        hand = sortiert(zustand.haende[sitz - 1]) if sitz else None
        spielbar = (
            sortiert(_bedienen(zustand.haende[sitz - 1], zustand.stich))
            if sitz and zustand.phase == "spiel" and zustand.dran == sitz and not vorbei
            else []
        )
        dran = None if vorbei or zustand.phase == "stufe" else zustand.dran
        return StichSicht(
            hand=hand,
            spielbar=spielbar,
            karten=[len(h) for h in zustand.haende],
            phase=zustand.phase,
            angebot=list(zustand.angebot),
            auftraege=list(zustand.auftraege),
            stich=list(zustand.stich),
            letzter_stich=list(zustand.letzter_stich),
            stiche=list(zustand.stiche),
            meldungen=list(zustand.meldungen),
            kommandant=zustand.kommandant,
            dran=dran,
            letztes=zustand.letztes,
        )


STICH = Stichauftrag()
