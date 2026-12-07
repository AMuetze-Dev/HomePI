"""Die Spielrechtspruefung fuer Trainer: eine Aufstellung **vor** dem Spiel.

Rein: kein Browser, kein Netz. Hier wird aus dem, was DFBnet ueber eine
Mannschaft liefert, ein Spielbericht gebaut, wie ihn die Regeln kennen - und
dann laufen **dieselben Regeldateien wie beim StaffelPilot** darueber. Ein
Trainer sieht vor dem Spiel, was der Staffelleiter danach sieht; eine zweite
Fassung der Spielordnung wuerde auseinanderlaufen.

Drei Dinge sind vor dem Spiel anders als danach:

* **Nur die eigene Mannschaft.** Die Aufstellung des Gegners geht den Trainer
  nichts an, und DFBnet zeigt sie ihm vor dem Anpfiff ohnehin nicht.
* **Die Bank zaehlt mit.** Nach dem Spiel ist ein Ersatzspieler, der nicht
  kam, nicht eingesetzt (§ 68 spricht vom Einsatz). Vorher weiss das niemand -
  also wird jeder auf dem Bogen so geprueft, als kaeme er.
* **Befunde ohne Bezug zur eigenen Mannschaft fallen weg.** Was die Regeln
  ueber Ergebnis, Karten oder den Gegner sagen, ist vor dem Spiel Rauschen.
"""

from __future__ import annotations

import datetime as dt
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from . import aufstellung, katalog
from .bericht import MatchMeta, MatchReport, MatchReportExtractor, TeamSquad
from .regeln import Severity, Violation
from .regelwerk import uebersetzen


class TrainerFehler(RuntimeError):
    """Ein Grund, den der Trainer lesen soll - wortwoertlich."""


@dataclass
class Abholung:
    """Was ein Leser zu einem Spiel aus DFBnet holt. Roh, wie es kam."""

    #: kennung, heim, gast, datum (ISO), uhrzeit, spieltag, spielklasse, wettbewerb
    spiel: dict[str, Any]
    #: Die Antwort von `report/{kennung}/teams`.
    mannschaften: list[dict[str, Any]]
    #: Kennung der eigenen Mannschaft und ihre Aufstellung (`team/{id}/line-up`).
    eigene_id: str
    aufstellung: dict[str, Any]
    #: Spieler-ID -> Antwort von `.../appearance-statistic`. Fehlt einer, ist
    #: seine Historie *unbekannt*, nicht leer.
    einsaetze: dict[str, dict[str, Any]] = field(default_factory=dict)


def spiel_aus_api(kopf: object) -> dict[str, Any]:
    """Kopfdaten eines Spiels aus der Schnittstelle - nur, was wirklich kam.

    Die Feldnamen sind die der Einsatzstatistik (`kickoff`, `homeTeamName`,
    `matchDay`, ...); fuer `report/{kennung}` sind sie vermutet. Fehlt etwas
    oder ist es unlesbar, fehlt es auch hier: die Angaben aus der Spielliste
    bleiben dann stehen, statt von einem leeren Feld ueberschrieben zu werden.
    """
    if not isinstance(kopf, Mapping):
        return {}
    daten: dict[str, Any] = {}
    try:
        anstoss = dt.datetime.fromisoformat(str(kopf.get("kickoff") or ""))
    except ValueError:
        pass
    else:
        daten["datum"] = anstoss.date().isoformat()
        daten["uhrzeit"] = anstoss.strftime("%H:%M")
    for feld, schluessel in (
        ("heim", "homeTeamName"),
        ("gast", "awayTeamName"),
        ("spielklasse", "divisionName"),
    ):
        wert = str(kopf.get(schluessel) or "").strip()
        if wert:
            daten[feld] = wert
    spieltag = kopf.get("matchDay")
    if isinstance(spieltag, int) and not isinstance(spieltag, bool) and spieltag > 0:
        daten["spieltag"] = spieltag
    return daten


def _norm(name: object) -> str:
    return " ".join(str(name or "").split()).casefold()


def eigene_mannschaft(mannschaften: Sequence[Mapping[str, Any]], name: str) -> Mapping[str, Any]:
    """Welche der beiden Mannschaften des Spiels die des Trainers ist.

    Ueber den Namen, so wie er in DFBnet steht. Passt keiner, steht im Grund,
    welche es gibt - meist ist es ein Tippfehler beim Anlegen.
    """
    gesucht = _norm(name)
    for m in mannschaften:
        if _norm(m.get("teamName")) == gesucht:
            return m
    namen = " und ".join(f"„{m.get('teamName', '')}“" for m in mannschaften) or "keine"
    raise TrainerFehler(
        f"„{name}“ spielt laut DFBnet nicht in diesem Spiel (dort stehen {namen}). "
        "Stimmt der Name der Mannschaft genau so, wie DFBnet ihn schreibt?"
    )


def _kader(abholung: Abholung, name: str) -> TeamSquad:
    """Die eigene Mannschaft als `TeamSquad`, mit Einsaetzen je Spieler."""
    eintrag = aufstellung.mannschaft_aus_api(
        {"id": abholung.eigene_id, "teamName": name, **_mannschaft_nach_id(abholung)},
        abholung.aufstellung,
    )
    if eintrag is None:
        raise TrainerFehler("DFBnet hat die Mannschaft ohne Kennung geliefert.")
    for abschnitt in eintrag["sections"]:
        for spieler in abschnitt["players"]:
            roh = abholung.einsaetze.get(str(spieler.get("player_id") or ""))
            if roh is not None:
                spieler["season_appearances"] = aufstellung.einsaetze_aus_api(roh)
    kader = MatchReportExtractor()._parse_raw_team(eintrag)
    # Vor dem Spiel ist niemand "auf der Bank geblieben". Leer heisst im
    # Regelwerk: eingesetzt - jeder auf dem Bogen kann kommen.
    for spieler in kader.bench:
        spieler.match_status = ""
    return kader


def _mannschaft_nach_id(abholung: Abholung) -> dict[str, Any]:
    for m in abholung.mannschaften:
        if str(m.get("id")) == abholung.eigene_id:
            return {"clubLogoUrl": m.get("clubLogoUrl", "")}
    return {}


def bericht_aus(abholung: Abholung, eigene: str) -> MatchReport:
    """Ein Spielbericht vor dem Spiel: Kopfdaten und die eigene Aufstellung."""
    spiel = abholung.spiel
    heim = str(spiel.get("heim") or "")
    gast = str(spiel.get("gast") or "")
    kader = _kader(abholung, eigene)
    ist_heim = _norm(eigene) == _norm(heim) or not heim
    kader.team = "Heim" if ist_heim else "Gast"
    gegner = TeamSquad(team="Gast" if ist_heim else "Heim", team_name=gast if ist_heim else heim)
    spieltag = spiel.get("spieltag")
    return MatchReport(
        meta=MatchMeta(
            match_id=str(spiel.get("kennung") or ""),
            home_team=heim or eigene,
            away_team=gast,
            match_date=str(spiel.get("datum") or ""),
            kickoff=str(spiel.get("uhrzeit") or ""),
            match_day=str(spieltag) if spieltag else "",
            league_class=str(spiel.get("spielklasse") or ""),
            competition=str(spiel.get("wettbewerb") or ""),
        ),
        home_squad=kader if ist_heim else gegner,
        away_squad=gegner if ist_heim else kader,
    )


def staffelangabe(mannschaft: Mapping[str, Any]) -> katalog.Staffelangabe:
    """Was die Regeln ueber die Staffel wissen muessen.

    `hoehere` ist `None`, solange der Trainer sie nicht bestaetigt hat: dann
    steht die Mannschaft nicht in der Zuordnung, und der Uebersetzer schliesst
    aus den Namen - wie beim StaffelPilot vor der Pflege.
    """
    name = str(mannschaft.get("name") or "")
    hoehere = mannschaft.get("hoehere")
    return katalog.Staffelangabe(
        altersklasse=str(mannschaft.get("altersklasse") or ""),
        spieltage=int(mannschaft.get("spieltage") or 0),
        hoehere_je_mannschaft={} if hoehere is None else {name: tuple(hoehere)},
    )


_SCHWERE = {Severity.INFO: "hinweis", Severity.WARNING: "warnung", Severity.CRITICAL: "kritisch"}

#: Befunde ohne Mannschaft, die vor dem Spiel trotzdem den Trainer angehen.
#: Alles andere ohne Mannschaft betrifft das Spiel nach dem Anpfiff.
_OHNE_MANNSCHAFT = {"regel_fehlerhaft", "spieltage_unbekannt"}


def _gehoert_dazu(verstoss: Violation, eigene: str) -> bool:
    team = verstoss.details.get("team")
    if team:
        return _norm(team) == _norm(eigene)
    return verstoss.rule in _OHNE_MANNSCHAFT


def _befund(verstoss: Violation, eigene: str) -> dict[str, Any]:
    d = verstoss.details
    text = verstoss.message
    # Der Katalog stellt die Mannschaft voran - fuer den Staffelleiter, der
    # zwei sieht. Der Trainer sieht nur seine.
    praefix = f"{eigene}: "
    if text.startswith(praefix):
        text = text[len(praefix) :]
    return {
        "regel": verstoss.rule,
        "regelname": str(d.get("regelname") or verstoss.rule),
        "schwere": _SCHWERE[verstoss.severity],
        "paragraf": str(d.get("paragraf") or ""),
        "text": text[:2000],
        "person": str(d.get("person") or "")[:200],
        "pass_nr": str(d.get("pass_nr") or "")[:200],
    }


def regeln_fuer_trainer(ordner: Path | None = None) -> list[dict[str, str]]:
    """Wonach geprueft wird - alle Regeln aus den Dateien des Staffelleiters.

    Mit Datei, damit sie sich gruppieren lassen ("Spielrecht",
    "Stammspieler"). Gelesen, nie geschrieben: Regeldateien sind Code, und
    den aendern nur Betreiber im StaffelPilot.
    """
    return [
        {
            "schluessel": r.id,
            "name": r.name,
            "paragraf": r.paragraf,
            "beschreibung": (r.beschreibung or "")[:1000],
            "schwere": r.schwere,
            "quelle": r.quelle,
        }
        for r in katalog.regeln(ordner).registry
    ]


def _spieler(report: MatchReport, eigene: str) -> list[dict[str, str]]:
    kader = (
        report.home_squad
        if _norm(report.home_squad.team_name) == _norm(eigene)
        else (report.away_squad)
    )
    return [
        {
            "name": s.name,
            "pass_nr": s.pass_number,
            "trikot": s.jersey_number,
            "aufstellung": aufstellung_,
        }
        for liste, aufstellung_ in ((kader.starting_eleven, "startelf"), (kader.bench, "bank"))
        for s in liste
    ]


def _hoehere(report: MatchReport, eigene: str, staffel: katalog.Staffelangabe) -> list[str]:
    spiel = uebersetzen(report, staffel)
    for elf in spiel.mannschaften:
        if _norm(elf.name) == _norm(eigene):
            return list(elf.hoehere)
    return []


def pruefen(
    abholung: Abholung, mannschaft: Mapping[str, Any], ordner: Path | None = None
) -> dict[str, Any]:
    """Die ganze Pruefung - so, wie das Artefakt sie entgegennimmt."""
    eigene = str(mannschaft.get("name") or "")
    report = bericht_aus(abholung, eigene)
    staffel = staffelangabe(mannschaft)

    befunde = [
        _befund(v, eigene)
        for v in katalog.pruefen(report, staffel, ordner)
        if _gehoert_dazu(v, eigene)
    ]
    if not abholung.spiel.get("datum"):
        befunde.append(
            {
                "regel": "spieldatum_unbekannt",
                "regelname": "Spieldatum unbekannt",
                "schwere": "warnung",
                "paragraf": "",
                "text": (
                    "DFBnet hat kein Spieldatum geliefert. Wartefrist und Spielrecht "
                    "ab einem Datum ließen sich deshalb nicht prüfen."
                ),
                "person": "",
                "pass_nr": "",
            }
        )

    return {
        "spiel": dict(abholung.spiel),
        "spieler": _spieler(report, eigene),
        "befunde": befunde,
        "regeln": regeln_fuer_trainer(ordner),
        "hoehere": _hoehere(report, eigene, staffel),
        # Was aus den Namen folgt - der Vorschlag, den der Trainer bestaetigt.
        "vorschlag_hoehere": _hoehere(report, eigene, katalog.Staffelangabe()),
    }
