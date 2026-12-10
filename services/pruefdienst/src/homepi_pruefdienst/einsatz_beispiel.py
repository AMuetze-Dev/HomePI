"""Ein erfundener Kader für die Einsatzübersicht — ohne DFBnet.

Damit sich der Weg vom Rechtsklick bis zum PDF lokal ansehen lässt. **Die
Namen sagen, dass es Beispiele sind:** ein Blatt mit plausiblen Namen sähe aus
wie eine echte Auskunft.
"""

from __future__ import annotations

import datetime as dt
from typing import Any

from .einsatzbild import Kader
from .regelwerk.mannschaftsnamen import club_name_and_suffix

_VORNAMEN = [
    "Anton",
    "Berta",
    "Cäsar",
    "Dora",
    "Emil",
    "Friedrich",
    "Gustav",
    "Heinrich",
    "Ida",
    "Julius",
    "Konrad",
    "Ludwig",
    "Martha",
    "Nordpol",
    "Otto",
    "Paula",
]

#: So viele Wochen reicht die erfundene Saison zurück.
_WOCHEN = 12


def _eintrag(team: str, name: str, tag: dt.date, minuten: int, klasse: str) -> dict[str, Any]:
    return {
        "matchId": f"{team}-{tag}",
        "teamId": team,
        "kickoff": f"{tag.isoformat()}T{'11' if team == 'eigene' else '14'}:00:00.000+02:00",
        "homeTeamId": team,
        "homeTeamName": name,
        "awayTeamId": "gegner",
        "awayTeamName": "Beispielgegner",
        "divisionName": klasse,
        "competitionTypeName": "Pokal" if tag.day <= 7 and tag.weekday() == 5 else "Meisterschaft",
        "playedMinutesNormalized": minuten,
    }


def kader(mannschaft: str, heute: dt.date) -> Kader:
    """Elf auf dem Feld, fünf auf der Bank; drei davon spielen auch oben."""
    verein, _ = club_name_and_suffix(mannschaft)
    sonntag = heute - dt.timedelta(days=(heute.weekday() + 1) % 7)
    wochen = [sonntag - dt.timedelta(days=7 * n) for n in range(_WOCHEN)]

    personen: list[dict[str, Any]] = []
    statistik: dict[str, dict[str, Any] | None] = {}
    for i, vorname in enumerate(_VORNAMEN):
        kennung = f"beispiel-{i}"
        personen.append(
            {
                "playerId": kennung,
                "firstName": vorname,
                "lastName": "Beispiel",
                "jerseyNumber": i + 1,
                "dateOfBirth": dt.date(1988 + i, 1 + i % 12, 10).isoformat(),
            }
        )
        eintraege = [
            _eintrag("eigene", mannschaft, tag, 90 if (n + i) % 4 else 0, "Beispielklasse")
            for n, tag in enumerate(wochen)
        ]
        if verein != mannschaft:
            # Jeder fünfte spielt regelmäßig oben, die anderen stehen nur im
            # Kader: ihre Spiele zählen als Spiele der Mannschaft.
            eintraege += [
                _eintrag(
                    "hoehere",
                    verein,
                    tag - dt.timedelta(days=1),
                    (90 if n % 2 else 25) if i % 5 == 2 and n % (1 + i // 5) == 0 else 0,
                    "Beispielliga",
                )
                for n, tag in enumerate(wochen)
            ]
        statistik[kennung] = {"appearances": eintraege}

    return Kader({"lineUpPlayers": personen[:11], "reservePlayers": personen[11:]}, statistik)
