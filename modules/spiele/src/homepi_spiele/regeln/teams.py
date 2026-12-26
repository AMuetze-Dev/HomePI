"""2 gegen 2 - zwei Teams, vier Handys.

Plätze 1 und 3 sind Team 1, Plätze 2 und 4 Team 2. ``Ergebnis.gewinner``
nennt das Team. Ein Teamspiel baut meist auf einem Duell auf: Das Team ist
dort ein Spieler, und hier steht nur, wer im Team gerade dran ist.

**Schiffe im Team:** Jedes Team hat eine Flotte, beide Mitglieder stellen
sie zusammen auf und sehen sie. Geschossen wird reihum 1, 2, 3, 4 - wer
trifft, schießt noch einmal.
"""

from __future__ import annotations

import random
from collections.abc import Mapping
from typing import Any, ClassVar, Literal

from pydantic import BaseModel

from . import Ergebnis, Regelverstoss, Spiel, gegner
from .fuenf import FUENF
from .go import GO
from .hex import HEX
from .reversi import REVERSI
from .schiffe import SCHIFFE, SchiffeSicht, SchiffeZustand
from .viergewinnt import VIER

PLAETZE = (1, 2, 3, 4)


def team(sitz: int) -> int:
    """Platz 1 und 3 sind Team 1, Platz 2 und 4 Team 2."""
    return 1 if sitz % 2 else 2


def mitglieder(nummer: int) -> tuple[int, int]:
    return (1, 3) if nummer == 1 else (2, 4)


class TeamSchiffeZustand(BaseModel):
    schiffe: SchiffeZustand
    #: Je Team: welches Mitglied als Nächstes schießt (0 oder 1).
    naechster: list[int] = [0, 0]
    beginner: int


class TeamSchiffeSicht(BaseModel):
    spiel: Literal["teamschiffe"] = "teamschiffe"
    #: Die Sicht des Teams - wie im Duell, mit dem Team als Spieler.
    schiffe: SchiffeSicht
    #: Das eigene Team; die Tafel hat keins.
    team: int | None
    #: Wer gerade schießt - ein Platz, kein Team.
    schuetze: int | None


def _schuetze(z: TeamSchiffeZustand) -> int:
    dran = z.schiffe.dran
    return mitglieder(dran)[z.naechster[dran - 1]]


class TeamSchiffe(Spiel[TeamSchiffeZustand]):
    kennung: ClassVar[str] = "teamschiffe"
    titel: ClassVar[str] = "Schiffe im Team"
    familie = "brett"
    modus = "teams"
    beschreibung: ClassVar[str] = (
        "Zwei Teams, zwei Flotten - reihum schießen, gemeinsam aufstellen."
    )
    ziel: ClassVar[str] = "Mit deinem Team die Flotte des anderen Teams versenken."
    ablauf: ClassVar[tuple[str, ...]] = (
        "Ihr seid zwei Teams: Platz 1 und 3 gegen Platz 2 und 4.",
        "Jedes Team stellt eine Flotte auf - beide im Team sehen und bewegen sie.",
        "Geschossen wird reihum: erst einer aus jedem Team, dann der andere.",
        "Wer trifft, darf noch einmal.",
    )
    zustand_typ: ClassVar[type[BaseModel]] = TeamSchiffeZustand

    def neu(self, beginner: int, zufall: random.Random) -> TeamSchiffeZustand:
        start = team(beginner)
        return TeamSchiffeZustand(schiffe=SCHIFFE.neu(start, zufall), beginner=beginner)

    def ergebnis(self, zustand: TeamSchiffeZustand) -> Ergebnis | None:
        return SCHIFFE.ergebnis(zustand.schiffe)

    def am_zug(self, zustand: TeamSchiffeZustand) -> frozenset[int]:
        if self.ergebnis(zustand):
            return frozenset()
        teams = SCHIFFE.am_zug(zustand.schiffe)
        if SCHIFFE._phase(zustand.schiffe) == "aufstellen":
            return frozenset(p for p in PLAETZE if team(p) in teams)
        return frozenset({_schuetze(zustand)})

    def ziehen(
        self, zustand: TeamSchiffeZustand, sitz: int, zug: Mapping[str, Any], zufall: random.Random
    ) -> TeamSchiffeZustand:
        if sitz not in PLAETZE:
            raise Regelverstoss("Du spielst bei dieser Partie nicht mit.")
        eigenes = team(sitz)
        z = zustand.model_copy(deep=True)
        schiesst = zug.get("art") == "schuss" and SCHIFFE._phase(z.schiffe) == "gefecht"
        if schiesst and sitz != _schuetze(z):
            partner = mitglieder(eigenes)
            raise Regelverstoss(
                "Dein Teampartner ist dran."
                if eigenes == z.schiffe.dran and sitz in partner
                else "Du bist nicht dran."
            )
        vorher = z.schiffe.dran
        z.schiffe = SCHIFFE.ziehen(z.schiffe, eigenes, zug, zufall)
        if zug.get("art") == "schuss" and z.schiffe.dran != vorher:
            # Daneben: Im eigenen Team ist beim nächsten Mal der andere dran.
            z.naechster[vorher - 1] = 1 - z.naechster[vorher - 1]
        return z

    def sicht(self, zustand: TeamSchiffeZustand, sitz: int | None) -> TeamSchiffeSicht:
        eigenes = team(sitz) if sitz else None
        vorbei = self.ergebnis(zustand) is not None
        gefecht = SCHIFFE._phase(zustand.schiffe) == "gefecht"
        return TeamSchiffeSicht(
            schiffe=SCHIFFE.sicht(zustand.schiffe, eigenes),
            team=eigenes,
            schuetze=_schuetze(zustand) if gefecht and not vorbei else None,
        )


TEAMSCHIFFE = TeamSchiffe()


# ------------------------------------------------- Brettspiele im Team


class TeamBrettZustand(BaseModel):
    #: Der Zustand des Duells dahinter - dort ist jedes Team ein Spieler.
    innen: dict[str, Any]
    #: Je Team: welches Mitglied als Nächstes zieht (0 oder 1).
    naechster: list[int] = [0, 0]
    beginner: int


class TeamBrettSicht(BaseModel):
    spiel: Literal["teambrett"] = "teambrett"
    #: Die Sicht des Duells - mit dem eigenen Team als Spieler.
    innen: dict[str, Any]
    team: int | None
    #: Wer gerade zieht - ein Platz, kein Team.
    zieher: int | None


class _TeamBrett(Spiel[TeamBrettZustand]):
    """Ein Duell zu viert: Jedes Team ist dort ein Spieler, und im Team wird
    abwechselnd gezogen - erst der eine, beim nächsten Zug des Teams der
    andere. Absprechen ist erlaubt, nur ziehen darf, wer dran ist."""

    familie = "brett"
    modus = "teams"
    zustand_typ: ClassVar[type[BaseModel]] = TeamBrettZustand
    innen: ClassVar[Spiel[Any]]

    def _innen(self, zustand: TeamBrettZustand) -> Any:
        return self.innen.laden(zustand.innen)

    def neu(self, beginner: int, zufall: random.Random) -> TeamBrettZustand:
        innen = self.innen.neu(team(beginner), zufall)
        naechster = [0, 0]
        # Wer beginnt, beginnt auch in seinem Team.
        naechster[team(beginner) - 1] = mitglieder(team(beginner)).index(beginner)
        return TeamBrettZustand(
            innen=innen.model_dump(mode="json"), naechster=naechster, beginner=beginner
        )

    def ergebnis(self, zustand: TeamBrettZustand) -> Ergebnis | None:
        return self.innen.ergebnis(self._innen(zustand))

    def _zieher(self, zustand: TeamBrettZustand) -> frozenset[int]:
        teams = self.innen.am_zug(self._innen(zustand))
        return frozenset(mitglieder(t)[zustand.naechster[t - 1]] for t in teams)

    def am_zug(self, zustand: TeamBrettZustand) -> frozenset[int]:
        return frozenset() if self.ergebnis(zustand) else self._zieher(zustand)

    def ziehen(
        self, zustand: TeamBrettZustand, sitz: int, zug: Mapping[str, Any], zufall: random.Random
    ) -> TeamBrettZustand:
        if sitz not in PLAETZE:
            raise Regelverstoss("Du spielst bei dieser Partie nicht mit.")
        if self.ergebnis(zustand) is not None:
            raise Regelverstoss("Die Partie ist vorbei.")
        eigenes = team(sitz)
        innen = self._innen(zustand)
        if sitz not in self._zieher(zustand):
            raise Regelverstoss(
                "Dein Teampartner ist dran."
                if eigenes in self.innen.am_zug(innen)
                else "Du bist nicht dran."
            )
        z = zustand.model_copy(deep=True)
        z.innen = self.innen.ziehen(innen, eigenes, zug, zufall).model_dump(mode="json")
        z.naechster[eigenes - 1] = 1 - z.naechster[eigenes - 1]
        return z

    def sicht(self, zustand: TeamBrettZustand, sitz: int | None) -> TeamBrettSicht:
        eigenes = team(sitz) if sitz else None
        zieher = sorted(self.am_zug(zustand))
        return TeamBrettSicht(
            innen=self.innen.sicht(self._innen(zustand), eigenes).model_dump(mode="json"),
            team=eigenes,
            zieher=zieher[0] if zieher else None,
        )


_IM_TEAM = (
    "Ihr seid zwei Teams: Platz 1 und 3 gegen Platz 2 und 4.",
    "Im Team zieht ihr abwechselnd - erst der eine, beim nächsten Zug der andere.",
    "Absprechen ist erlaubt. Ziehen darf nur, wer dran ist.",
)


class TeamVier(_TeamBrett):
    kennung: ClassVar[str] = "teamvier"
    titel: ClassVar[str] = "Vier gewinnt im Team"
    innen = VIER
    beschreibung: ClassVar[str] = "Zu viert einwerfen - im Team abwechselnd."
    ziel: ClassVar[str] = "Mit deinem Team vier Steine in eine Reihe bringen."
    ablauf: ClassVar[tuple[str, ...]] = (*_IM_TEAM, *VIER.ablauf)


class TeamReversi(_TeamBrett):
    kennung: ClassVar[str] = "teamreversi"
    titel: ClassVar[str] = "Reversi im Team"
    innen = REVERSI
    beschreibung: ClassVar[str] = "Einschließen und umdrehen - zwei gegen zwei."
    ziel: ClassVar[str] = "Am Ende mehr Steine in der Farbe deines Teams."
    ablauf: ClassVar[tuple[str, ...]] = (*_IM_TEAM, *REVERSI.ablauf)


class TeamHex(_TeamBrett):
    kennung: ClassVar[str] = "teamhex"
    titel: ClassVar[str] = "Hex im Team"
    innen = HEX
    beschreibung: ClassVar[str] = "Die eigenen Ränder verbinden - zu viert."
    ziel: ClassVar[str] = "Mit deinem Team die beiden eigenen Ränder verbinden."
    ablauf: ClassVar[tuple[str, ...]] = (*_IM_TEAM, *HEX.ablauf)


class TeamGo(_TeamBrett):
    kennung: ClassVar[str] = "teamgo"
    titel: ClassVar[str] = "Go im Team"
    innen = GO
    beschreibung: ClassVar[str] = "Gebiet umschließen, zwei gegen zwei."
    ziel: ClassVar[str] = "Mit deinem Team mehr Gebiet umschließen."
    ablauf: ClassVar[tuple[str, ...]] = (*_IM_TEAM, *GO.ablauf)


class TeamFuenf(_TeamBrett):
    kennung: ClassVar[str] = "teamfuenf"
    titel: ClassVar[str] = "Fünf in einer Reihe im Team"
    innen = FUENF
    beschreibung: ClassVar[str] = "Großes Brett, vier Köpfe - fünf am Stück gewinnen."
    ziel: ClassVar[str] = "Mit deinem Team fünf Steine am Stück legen."
    ablauf: ClassVar[tuple[str, ...]] = (*_IM_TEAM, *FUENF.ablauf)


TEAMVIER = TeamVier()
TEAMREVERSI = TeamReversi()
TEAMHEX = TeamHex()
TEAMGO = TeamGo()
TEAMFUENF = TeamFuenf()
TEAMBRETTER = (TEAMVIER, TEAMREVERSI, TEAMHEX, TEAMGO, TEAMFUENF)

__all__ = [
    "TEAMBRETTER",
    "TEAMFUENF",
    "TEAMGO",
    "TEAMHEX",
    "TEAMREVERSI",
    "TEAMSCHIFFE",
    "TEAMVIER",
    "TeamBrettZustand",
    "TeamSchiffeZustand",
    "gegner",
    "mitglieder",
    "team",
]
