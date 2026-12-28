"""Ludo - das klassische Würfel-Laufspiel, zu zweit oder 2 gegen 2.

Ein Ring aus vierzig Feldern, vier Farben, je vier Figuren. Jede Farbe
startet auf ihrem Startfeld und läuft einmal herum in ihre vier Zielfelder.

- Nur mit einer 6 kommt eine Figur aus dem Haus aufs Startfeld.
- Nach einer 6 würfelt man noch einmal.
- Wer auf einer fremden Figur landet, schickt sie ins Haus zurück.
- Eigene Figuren (und die des Partners) kann man nicht schlagen - auf ihr
  Feld darf man nicht.
- Ins Ziel geht es nur mit genauer Zahl, und im Ziel wird nicht übersprungen.
- Mit einer 6 muss eine Figur raus, wenn eine im Haus ist und das Startfeld
  frei. Steht eine eigene Figur auf dem Startfeld, muss sie zuerst weg.
- Ist keine Figur auf dem Ring, hat man drei Versuche für die 6.

Zu zweit spielen die gegenüberliegenden Farben. Zu viert spielen Platz 1 und
3 gegen 2 und 4; wer fertig ist, würfelt für seinen Partner weiter.
"""

from __future__ import annotations

import random
from collections.abc import Mapping
from typing import Annotated, Any, ClassVar, Literal

from pydantic import BaseModel, Field, TypeAdapter

from . import Ergebnis, Regelverstoss, Spiel, lies_zug, pruefe_dran

RING = 40
ZIEL = 4
FIGUREN = 4
HAUS = -1
VERSUCHE = 3


def absolut(farbe: int, schritt: int) -> int:
    """Wo auf dem Ring eine Figur dieser Farbe nach ``schritt`` Feldern steht."""
    return (10 * farbe + schritt) % RING


class LudoZustand(BaseModel):
    #: Je Farbe die vier Figuren: -1 im Haus, 0-39 auf dem Ring (von der
    #: eigenen Startposition gezählt), 40-43 im Ziel.
    figuren: list[list[int]]
    dran: int
    wurf: int | None = None
    phase: Literal["wuerfeln", "ziehen"] = "wuerfeln"
    #: Wie oft der, der dran ist, ohne Figur auf dem Ring schon gewürfelt hat.
    versuche: int = 0
    letztes: tuple[int, str] | None = None


class WuerfelnZug(BaseModel):
    art: Literal["wuerfeln"]


class ZiehenZug(BaseModel):
    art: Literal["ziehen"]
    figur: int = Field(ge=0, lt=FIGUREN)


_ZUG: TypeAdapter[WuerfelnZug | ZiehenZug] = TypeAdapter(
    Annotated[WuerfelnZug | ZiehenZug, Field(discriminator="art")]
)


class LudoSicht(BaseModel):
    spiel: Literal["ludo"] = "ludo"
    plaetze: int
    #: Welche Farbe zu welchem Platz gehört.
    farben: list[int]
    #: Je Farbe (0-3) die Figuren wie im Zustand; unbenutzte Farben fehlen.
    figuren: list[list[int] | None]
    dran: int | None
    #: Die Farbe, mit der gerade gezogen wird - im Team auch die des Partners.
    farbe: int | None
    wurf: int | None
    phase: Literal["wuerfeln", "ziehen"]
    #: Für den, der dran ist: welche Figur wohin dürfte.
    ziele: dict[int, int]
    versuche: int
    letztes: tuple[int, str] | None
    am_zug: list[int]


class Ludo(Spiel[LudoZustand]):
    kennung: ClassVar[str] = "ludo"
    titel: ClassVar[str] = "Ludo"
    familie = "brett"
    plaetze: ClassVar[int] = 2
    beschreibung: ClassVar[str] = "Würfeln, laufen, rauswerfen - wer zuerst alle vier heimbringt."
    ziel: ClassVar[str] = "Als Erster alle vier Figuren ins Ziel bringen."
    ablauf: ClassVar[tuple[str, ...]] = (
        "Würfle. Mit einer 6 kommt eine Figur aus dem Haus aufs Startfeld.",
        "Nach einer 6 würfelst du noch einmal.",
        "Landest du auf einer fremden Figur, muss sie zurück ins Haus.",
        "Ist keine Figur draußen, hast du drei Versuche für die 6.",
        "Einmal herum, dann in die vier Zielfelder - nur mit genauer Zahl.",
    )
    zustand_typ: ClassVar[type[BaseModel]] = LudoZustand

    def farbe_von(self, sitz: int) -> int:
        return 0 if sitz == 1 else 2 if self.plaetze == 2 else sitz - 1

    def _partner(self, sitz: int) -> int | None:
        return None if self.plaetze == 2 else (sitz + 1) % 4 + 1

    def _team(self, sitz: int) -> int:
        return sitz if self.plaetze == 2 else (1 if sitz % 2 else 2)

    def _farben(self) -> list[int]:
        return [self.farbe_von(s) for s in range(1, self.plaetze + 1)]

    def _zugfarbe(self, z: LudoZustand, sitz: int) -> int:
        """Wer fertig ist, zieht im Team die Farbe seines Partners."""
        eigene = self.farbe_von(sitz)
        partner = self._partner(sitz)
        if partner is not None and all(p >= RING for p in z.figuren[eigene]):
            return self.farbe_von(partner)
        return eigene

    def _verbuendet(self, farbe: int, andere: int) -> bool:
        if farbe == andere:
            return True
        if self.plaetze == 2:
            return False
        return farbe % 2 == andere % 2

    def neu(self, beginner: int, zufall: random.Random) -> LudoZustand:
        figuren = [[HAUS] * FIGUREN for _ in range(4)]
        return LudoZustand(figuren=figuren, dran=beginner)

    def ergebnis(self, zustand: LudoZustand) -> Ergebnis | None:
        for team in (1, 2):
            sitze = [s for s in range(1, self.plaetze + 1) if self._team(s) == team]
            if all(p >= RING for s in sitze for p in zustand.figuren[self.farbe_von(s)]):
                grund = "Alle Figuren im Ziel" if self.plaetze == 2 else "Alle acht Figuren im Ziel"
                return Ergebnis(gewinner=team, grund=grund)
        return None

    def am_zug(self, zustand: LudoZustand) -> frozenset[int]:
        if self.ergebnis(zustand) is not None:
            return frozenset()
        return frozenset({zustand.dran})

    def ziele(self, z: LudoZustand, farbe: int, wurf: int) -> dict[int, int]:
        """Welche Figur mit diesem Wurf wohin darf - mit Raus- und Räumpflicht."""
        eigene = z.figuren[farbe]
        start = absolut(farbe, 0)
        besetzt = {absolut(f, p): f for f in range(4) for p in z.figuren[f] if 0 <= p < RING}

        def frei_fuer_mich(feld: int) -> bool:
            wer = besetzt.get(feld)
            return wer is None or not self._verbuendet(farbe, wer)

        moeglich: dict[int, int] = {}
        for i, p in enumerate(eigene):
            if p == HAUS:
                if wurf == 6 and frei_fuer_mich(start):
                    moeglich[i] = 0
                continue
            neu = p + wurf
            if neu >= RING + ZIEL:
                continue
            if neu >= RING:
                zwischen = range(max(p + 1, RING), neu + 1)
                if any(q in zwischen for q in eigene):
                    continue
                moeglich[i] = neu
            elif frei_fuer_mich(absolut(farbe, neu)):
                moeglich[i] = neu
        im_haus = HAUS in eigene
        raus = {i: n for i, n in moeglich.items() if eigene[i] == HAUS}
        if wurf == 6 and im_haus and raus:
            return raus
        auf_start = [i for i, p in enumerate(eigene) if p == 0]
        if im_haus and auf_start and auf_start[0] in moeglich:
            return {auf_start[0]: moeglich[auf_start[0]]}
        return moeglich

    def ziehen(
        self, zustand: LudoZustand, sitz: int, zug: Mapping[str, Any], zufall: random.Random
    ) -> LudoZustand:
        befehl = lies_zug(_ZUG, zug)
        pruefe_dran(self, zustand, sitz)
        z = zustand.model_copy(deep=True)
        farbe = self._zugfarbe(z, sitz)
        match befehl:
            case WuerfelnZug():
                if z.phase != "wuerfeln":
                    raise Regelverstoss("Erst ziehen - der Wurf liegt schon.")
                wurf = zufall.randint(1, 6)
                z.wurf = wurf
                if self.ziele(z, farbe, wurf):
                    z.phase = "ziehen"
                    z.letztes = (sitz, f"würfelt eine {wurf}")
                    return z
                draussen = any(0 <= p < RING for p in z.figuren[farbe])
                z.versuche += 1
                if wurf == 6 or (not draussen and z.versuche < VERSUCHE):
                    z.letztes = (sitz, f"würfelt eine {wurf} - noch einmal")
                else:
                    z.letztes = (sitz, f"würfelt eine {wurf} - kein Zug möglich")
                    self._weiter(z)
            case ZiehenZug(figur=i):
                if z.phase != "ziehen" or z.wurf is None:
                    raise Regelverstoss("Erst würfeln.")
                moeglich = self.ziele(z, farbe, z.wurf)
                if i not in moeglich:
                    raise Regelverstoss("Diese Figur kann so nicht ziehen.")
                neu = moeglich[i]
                z.figuren[farbe][i] = neu
                satz = "kommt raus" if neu == 0 else "zieht ins Ziel" if neu >= RING else "zieht"
                if neu < RING:
                    feld = absolut(farbe, neu)
                    for f in range(4):
                        if f == farbe:
                            continue
                        for k, q in enumerate(z.figuren[f]):
                            if 0 <= q < RING and absolut(f, q) == feld:
                                z.figuren[f][k] = HAUS
                                satz += " und wirft raus"
                z.letztes = (sitz, satz)
                if z.wurf == 6 and self.ergebnis(z) is None:
                    z.phase, z.wurf, z.versuche = "wuerfeln", None, 0
                else:
                    self._weiter(z)
        return z

    def _weiter(self, z: LudoZustand) -> None:
        z.dran = z.dran % self.plaetze + 1
        z.phase, z.wurf, z.versuche = "wuerfeln", None, 0

    def sicht(self, zustand: LudoZustand, sitz: int | None) -> LudoSicht:
        vorbei = self.ergebnis(zustand) is not None
        farben = self._farben()
        farbe = None if vorbei else self._zugfarbe(zustand, zustand.dran)
        ziele: dict[int, int] = {}
        if (
            not vorbei
            and sitz == zustand.dran
            and zustand.phase == "ziehen"
            and zustand.wurf is not None
            and farbe is not None
        ):
            ziele = self.ziele(zustand, farbe, zustand.wurf)
        return LudoSicht(
            plaetze=self.plaetze,
            farben=farben,
            figuren=[list(f) if i in farben else None for i, f in enumerate(zustand.figuren)],
            dran=None if vorbei else zustand.dran,
            farbe=farbe,
            wurf=zustand.wurf,
            phase=zustand.phase,
            ziele=ziele,
            versuche=zustand.versuche,
            letztes=zustand.letztes,
            am_zug=sorted(self.am_zug(zustand)),
        )


class TeamLudo(Ludo):
    kennung: ClassVar[str] = "teamludo"
    titel: ClassVar[str] = "Ludo im Team"
    modus = "teams"
    plaetze: ClassVar[int] = 4
    beschreibung: ClassVar[str] = "Zu viert, 2 gegen 2 - wer fertig ist, würfelt für den Partner."
    ziel: ClassVar[str] = "Mit deinem Team als Erste alle acht Figuren ins Ziel bringen."
    ablauf: ClassVar[tuple[str, ...]] = (
        "Platz 1 und 3 spielen gegen 2 und 4, reihum 1, 2, 3, 4.",
        *Ludo.ablauf,
        "Die Figuren deines Partners kannst du nicht schlagen.",
        "Bist du fertig, würfelst du für deinen Partner weiter.",
    )


LUDO = Ludo()
TEAMLUDO = TeamLudo()
