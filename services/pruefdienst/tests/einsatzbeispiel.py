"""Nachgebaute DFBnet-Antworten für die Einsatzübersicht.

Die Zahlen sind erfunden, die Form ist die echte (abgelesen am 06.12.2026).
Gebraucht von den Tests der Rechnung, des Blattes und des Drucks.
"""

from __future__ import annotations

import datetime as dt
from typing import Any

from homepi_pruefdienst.einsatzbild import Spielangabe, Uebersicht, uebersicht_aus

W1, W2, W3, UE35 = "t-w1", "t-w2", "t-w3", "t-ue35"
NAME = {W1: "SG Weixdorf", W2: "SG Weixdorf 2", W3: "SG Weixdorf 3", UE35: "SG Weixdorf"}
KLASSE = {W1: "Sachsenklasse Ost", W2: "Stadtliga A", W3: "Stadtliga C", UE35: "Stadtliga Ü35"}

SPIEL = Spielangabe(
    heim="SV Dresden-Neustadt",
    gast="SG Weixdorf 3",
    datum=dt.date(2026, 11, 29),
    anstoss="11:00",
    spieltag="12",
    spielnummer="633203082",
    ergebnis="1 : 5",
    staffel="Brandible Stadtliga C",
    saison="26/27",
    spieltage=26,
)


def einsatz(
    team: str,
    tag: str,
    minuten: int,
    *,
    art: str = "Meisterschaft",
    gegner: str = "FV Gegner",
    klasse: str | None = None,
) -> dict[str, Any]:
    return {
        "matchId": f"{team}-{tag}",
        "teamId": team,
        "kickoff": f"2026-{tag}T14:00:00.000+02:00",
        "homeTeamId": team,
        "homeTeamName": NAME[team],
        "awayTeamId": "t-gegner",
        "awayTeamName": gegner,
        "divisionName": KLASSE[team] if klasse is None else klasse,
        "competitionTypeName": art,
        "playedMinutesNormalized": minuten,
    }


def dieses(minuten: int) -> dict[str, Any]:
    """Das Spiel selbst: Weixdorf 3 ist Gast."""
    return {
        **einsatz(W3, "11-29", minuten),
        "kickoff": "2026-11-29T11:00:00.000+01:00",
        "homeTeamId": "t-neustadt",
        "homeTeamName": "SV Dresden-Neustadt",
        "awayTeamId": W3,
        "awayTeamName": "SG Weixdorf 3",
    }


def person(kennung: str, name: str, nummer: int, geboren: str) -> dict[str, Any]:
    vor, nach = name.split(" ")
    return {
        "playerId": kennung,
        "firstName": vor,
        "lastName": nach,
        "jerseyNumber": nummer,
        "dateOfBirth": geboren,
    }


def aufstellung(*start: dict[str, Any], bank: tuple[dict[str, Any], ...] = ()) -> dict[str, Any]:
    return {"lineUpPlayers": list(start), "reservePlayers": list(bank)}


OLE = person("p-ole", "Ole Lossin", 9, "2006-08-25")
TINO = person("p-tino", "Tino Schipp", 18, "2003-06-03")


def bild(
    lineup: dict[str, Any],
    statistik: dict[str, list[dict[str, Any]] | None],
    hoehere: tuple[str, ...] = ("SG Weixdorf", "SG Weixdorf 2"),
    spiel: Spielangabe = SPIEL,
) -> Uebersicht:
    return uebersicht_aus(
        spiel,
        "SG Weixdorf 3",
        hoehere,
        lineup,
        {k: None if v is None else {"appearances": v} for k, v in statistik.items()},
    )
