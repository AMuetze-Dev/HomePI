"""Die Spielrechtspruefung fuer Trainer: eine Aufstellung **vor** dem Spiel.

Rein: kein Browser, kein Netz. Hier wird aus dem, was DFBnet ueber eine
Mannschaft liefert, ein Spielbericht gebaut, wie ihn die Regeln kennen - und
dann laufen **dieselben Regeldateien wie beim StaffelPilot** darueber. Ein
Trainer sieht vor dem Spiel, was der Staffelleiter danach sieht; eine zweite
Fassung der Spielordnung wuerde auseinanderlaufen.

Danach laesst sich mit `pruefen_gegner` auch der Gegner pruefen - siehe dort.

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
import re
from collections.abc import Iterable, Mapping, Sequence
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
    #: Kennung der geprueften Mannschaft (der eigenen, bei der Gegenpruefung
    #: der des Gegners) und ihre Aufstellung (`team/{id}/line-up`).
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
        # `report/<bericht>/info` sagt `planedKickoff` (sic), die
        # Einsatzstatistik `kickoff`.
        anstoss = dt.datetime.fromisoformat(
            str(kopf.get("planedKickoff") or kopf.get("kickoff") or "")
        )
    except ValueError:
        pass
    else:
        daten["datum"] = anstoss.date().isoformat()
        daten["uhrzeit"] = anstoss.strftime("%H:%M")
    for feld, schluessel in (
        ("heim", "homeTeamName"),
        ("gast", "guestTeamName"),
        ("gast", "awayTeamName"),
        ("spielklasse", "divisionName"),
    ):
        wert = str(kopf.get(schluessel) or "").strip()
        if wert and feld not in daten:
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
    # Passt der Name nicht, kennt DFBnet die eigene trotzdem: einer
    # Vereinskennung markiert es sie mit `ownTeam`. Nur wenn es genau eine ist.
    eigene = [m for m in mannschaften if m.get("ownTeam") is True]
    if len(eigene) == 1:
        return eigene[0]
    namen = " und ".join(f"„{m.get('teamName', '')}“" for m in mannschaften) or "keine"
    raise TrainerFehler(
        f"„{name}“ spielt laut DFBnet nicht in diesem Spiel (dort stehen {namen}). "
        "Stimmt der Name der Mannschaft genau so, wie DFBnet ihn schreibt?"
    )


def gegner_mannschaft(
    mannschaften: Sequence[Mapping[str, Any]], eigene: Mapping[str, Any]
) -> Mapping[str, Any]:
    """Die andere der beiden - sofern DFBnet ihre Aufstellung zeigt."""
    andere = [m for m in mannschaften if m is not eigene]
    if len(andere) != 1:
        raise TrainerFehler("DFBnet nennt zu diesem Spiel keinen eindeutigen Gegner.")
    if andere[0].get("authorizedToViewLineUp") is False:
        raise TrainerFehler("DFBnet gibt die Aufstellung des Gegners nicht frei.")
    return andere[0]


# ── Trefferliste der Spielberichte (Vereinskennung) ─────────────────────

_DATUM = re.compile(r"(\d{2})\.(\d{2})\.(\d{4})")
_UHR = re.compile(r"(\d{1,2}):(\d{2})")
_VERWEIS = re.compile(r"/match-report/report(?:-details)?/([^/?#]+)")


def _kennung(href: str) -> str:
    treffer = _VERWEIS.search(href or "")
    return treffer.group(1) if treffer else ""


def _gruppe(zelle: str) -> tuple[str, str, str]:
    """Die Gruppenzeile ueber den Spielen einer Staffel.

    Etwa "Herren, 2.Kreisliga (B), Kreis X" und darunter
    "633202 - Meisterschaft, Staffel B" ergibt (Mannschaftsart, Spielklasse,
    Wettbewerb).
    """
    zeilen = (zelle or "").splitlines()
    oben = [t.strip() for t in (zeilen[0] if zeilen else "").split(",")]
    art = oben[0] if oben else ""
    klasse = oben[1] if len(oben) > 1 else ""
    wettbewerb = ""
    if len(zeilen) > 1 and " - " in zeilen[1]:
        wettbewerb = zeilen[1].split(" - ", 1)[1].split(",", 1)[0].strip()
    return art, klasse, wettbewerb


def _spielzeile(zellen: Sequence[str]) -> dict[str, Any] | None:
    sauber = [str(z or "").strip() for z in zellen]
    stelle = next((i for i, z in enumerate(sauber) if _DATUM.search(z)), -1)
    strich = next((i for i, z in enumerate(sauber) if z == "-"), -1)
    if stelle < 0 or strich <= 0 or strich + 1 >= len(sauber):
        return None
    tag, monat, jahr = _DATUM.search(sauber[stelle]).groups()  # type: ignore[union-attr]
    zeile: dict[str, Any] = {
        "heim": sauber[strich - 1],
        "gast": sauber[strich + 1],
        "datum": f"{jahr}-{monat}-{tag}",
        "uhrzeit": "",
        "spieltag": None,
    }
    uhr = _UHR.search(sauber[stelle])
    if uhr:
        zeile["uhrzeit"] = f"{int(uhr.group(1)):02d}:{uhr.group(2)}"
    if stelle + 1 < strich - 1 and sauber[stelle + 1].isdigit():
        zeile["spieltag"] = int(sauber[stelle + 1]) or None
    return zeile


def spiele_aus_trefferliste(
    zeilen: Iterable[Mapping[str, Any]], mannschaft: str, arten: Sequence[str]
) -> list[dict[str, Any]]:
    """Die Spiele einer Mannschaft aus der Trefferliste "Spielberichte".

    Ueber den Namen **und** die Mannschaftsart der Gruppenzeile: Herren und
    Ue35 eines Vereins heissen in DFBnet gleich. Ist die Art unbekannt
    (`arten` leer), entscheidet nur der Name.
    """
    gesucht = _norm(mannschaft)
    erlaubt = {_norm(a) for a in arten}
    art, klasse, wettbewerb = "", "", ""
    spiele: list[dict[str, Any]] = []
    for roh in zeilen:
        zellen = list(roh.get("zellen") or [])
        href = str(roh.get("href") or "")
        if not href:
            if len(zellen) == 1:
                art, klasse, wettbewerb = _gruppe(str(zellen[0]))
            continue
        if erlaubt and _norm(art) not in erlaubt:
            continue
        zeile = _spielzeile(zellen)
        kennung = _kennung(href)
        if zeile is None or not kennung:
            continue
        if gesucht not in (_norm(zeile["heim"]), _norm(zeile["gast"])):
            continue
        spiele.append(
            {
                "kennung": kennung,
                **zeile,
                "spielklasse": klasse,
                "wettbewerb": wettbewerb,
            }
        )
    return spiele


def verweis_zu(zeilen: Iterable[Mapping[str, Any]], kennung: str) -> str:
    """Der Verweis der Trefferliste auf dieses Spiel, sonst leer."""
    for roh in zeilen:
        href = str(roh.get("href") or "")
        if href and _kennung(href) == kennung:
            return href
    return ""


def spielminuten(abholung: Abholung) -> dict[str, int] | None:
    """Spieler-ID -> Minuten in genau diesem Spiel, aus der Einsatzstatistik.

    Gefunden ueber Tag und Paarung: die Kennungen von Spielbericht und
    Statistik sind verschiedene. `None`, wenn bei niemandem Minuten stehen -
    dann sind sie noch nicht da, und 0 waere eine Behauptung.
    """
    spiel = abholung.spiel
    minuten: dict[str, int] = {}
    for spieler, roh in abholung.einsaetze.items():
        minuten[spieler] = sum(
            int(e.get("playedMinutesNormalized") or 0)
            for e in roh.get("appearances") or []
            if str(e.get("kickoff") or "")[:10] == str(spiel.get("datum") or "")
            and _norm(e.get("homeTeamName")) == _norm(spiel.get("heim"))
            and _norm(e.get("awayTeamName")) == _norm(spiel.get("gast"))
        )
    return minuten if any(minuten.values()) else None


def _kader(abholung: Abholung, name: str, minuten: Mapping[str, int] | None = None) -> TeamSquad:
    """Die gepruefte Mannschaft als `TeamSquad`, mit Einsaetzen je Spieler.

    Mit `minuten` bleibt auf der Bank nur, wer eingewechselt wurde.
    """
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
    # Regelwerk: eingesetzt - jeder auf dem Bogen kann kommen. Ebenso, wenn zu
    # einem Spieler die Einsaetze fehlen: unbekannt ist nicht null Minuten.
    for spieler in kader.bench:
        spieler.match_status = ""
    if minuten is not None:
        # Wer nur draussen sass, spielte nicht: kein Befund, auch kein
        # fehlendes Spielrecht. Seine Einsaetze bleiben im Kader - an ihnen
        # zaehlt das Regelwerk, wie viele Spiele die hoehere Mannschaft hatte.
        sassen = [s for s in kader.bench if minuten.get(s.player_id) == 0]
        kader.bench = [s for s in kader.bench if s not in sassen]
        kader.not_in_squad = [*kader.not_in_squad, *sassen]
    return kader


def _mannschaft_nach_id(abholung: Abholung) -> dict[str, Any]:
    for m in abholung.mannschaften:
        if str(m.get("id")) == abholung.eigene_id:
            return {"clubLogoUrl": m.get("clubLogoUrl", "")}
    return {}


def bericht_aus(
    abholung: Abholung, eigene: str, minuten: Mapping[str, int] | None = None
) -> MatchReport:
    """Ein Spielbericht mit Kopfdaten und der Aufstellung *einer* Mannschaft."""
    spiel = abholung.spiel
    heim = str(spiel.get("heim") or "")
    gast = str(spiel.get("gast") or "")
    kader = _kader(abholung, eigene, minuten)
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


def gehoert_dazu(verstoss: Violation, eigene: str) -> bool:
    team = verstoss.details.get("team")
    if team:
        return _norm(team) == _norm(eigene)
    return verstoss.rule in _OHNE_MANNSCHAFT


def befund_aus(verstoss: Violation, eigene: str) -> dict[str, Any]:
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
        befund_aus(v, eigene)
        for v in katalog.pruefen(report, staffel, ordner)
        if gehoert_dazu(v, eigene)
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
        # Vor der Freigabe ist der Normalfall; DFBnet sagt es mit `confirmed`.
        "entwurf": abholung.aufstellung.get("confirmed") is False,
    }


# ── Gegenpruefung ────────────────────────────────────────────────────────


def _wort(anzahl: int, eins: str, viele: str) -> str:
    return f"{anzahl} {eins if anzahl == 1 else viele}"


def pruefen_gegner(
    abholung: Abholung, mannschaft: Mapping[str, Any], ordner: Path | None = None
) -> dict[str, Any]:
    """Verstoesst der Gegner gegen eine Regel? Nach dem Spiel, dieselben Regeln.

    Anders als bei der eigenen Mannschaft:

    * **Nur wer gespielt hat**, ist eingesetzt - die Minuten stehen in den
      Einsaetzen. Fehlen sie, zaehlt die Bank mit, und das steht dabei.
    * **Hoehere Mannschaften aus den Namen.** Was der Trainer bestaetigt hat,
      gilt fuer seinen Verein, nicht fuer den anderen.
    * **Zurueck gehen nur Befunde**, nicht die Aufstellung: es sind Spieler
      eines fremden Vereins.
    * **Was nicht pruefbar war, ist eine Luecke**, kein Befund gegen ihn.
    """
    name = next(
        (
            str(m.get("teamName") or "")
            for m in abholung.mannschaften
            if str(m.get("id")) == abholung.eigene_id
        ),
        "",
    )
    minuten = spielminuten(abholung)
    report = bericht_aus(abholung, name, minuten)
    staffel = staffelangabe({**mannschaft, "hoehere": None})

    luecken: list[str] = []
    befunde: list[dict[str, Any]] = []
    for verstoss in katalog.pruefen(report, staffel, ordner):
        if not gehoert_dazu(verstoss, name):
            continue
        if verstoss.rule == "spieltage_unbekannt":
            luecken.append(
                "Bei deiner Mannschaft fehlt die Zahl der Spieltage. Ob die "
                "U23-Ausnahme noch gilt, ist ungeprüft."
            )
        elif verstoss.rule in _OHNE_MANNSCHAFT:
            luecken.append(verstoss.message[:2000])
        else:
            befund = befund_aus(verstoss, name)
            del befund["pass_nr"]
            befunde.append(befund)

    personen = [
        s
        for schluessel in ("lineUpPlayers", "reservePlayers")
        for s in abholung.aufstellung.get(schluessel) or []
    ]
    ohne = sum(1 for s in personen if str(s.get("playerId") or "") not in abholung.einsaetze)
    if not abholung.spiel.get("datum"):
        luecken.append("DFBnet hat kein Spieldatum geliefert. Fristen ließen sich nicht prüfen.")
    elif personen and minuten is None:
        luecken.append(
            "DFBnet hat zu diesem Spiel noch keine Spielminuten. Ersatzspieler "
            "zählen deshalb als eingesetzt."
        )
    if ohne:
        luecken.append(
            f"Zu {_wort(ohne, 'Spieler', 'Spielern')} kamen keine Einsätze. "
            "Wartefrist und Stammspieler sind dort ungeprüft."
        )

    return {
        "gegner": name,
        "anzahl": len(_spieler(report, name)),
        "befunde": befunde,
        "hoehere": _hoehere(report, name, staffel),
        "luecken": luecken,
    }
