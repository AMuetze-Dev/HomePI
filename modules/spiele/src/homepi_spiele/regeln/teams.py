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
from .schiffe import SCHIFFE, SchiffeSicht, SchiffeZustand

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

__all__ = ["TEAMSCHIFFE", "TeamSchiffeZustand", "gegner", "mitglieder", "team"]
