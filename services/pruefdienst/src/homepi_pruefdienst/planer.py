"""Der Kaderplaner: was waere, wenn er am Samstag oben spielt?

Rein: kein Browser, kein Netz. Aus der Spielerliste und den Einsaetzen, die
DFBnet kennt, und dem, was sich der Trainer ausdenkt, wird je Spiel ein
Spielbericht mit **einem** Mann gebaut - und darueber laufen **dieselben
Regeldateien wie bei der Pruefung**. Eine zweite Fassung der Spielordnung gibt
es hier nicht, deshalb rechnet der Pruefdienst und nicht das Gateway.

* **Jede Mannschaft fuer sich.** Ein Einsatz in der Ersten wirkt auf die
  Dritte nur, wenn die Erste dort als hoehere steht.
* **Spiele ohne ihn zaehlen mit.** Wer Stammspieler ist, haengt auch daran,
  wie oft die hoehere Mannschaft spielt. Kommende Spiele ohne Haken gehen
  deshalb mit null Minuten ein.
* **Ein Mann ist keine Elf.** Was die Regeln ueber die Aufstellung sagen,
  faellt weg; es bleibt, was ihn betrifft.
"""

from __future__ import annotations

import datetime as dt
from collections.abc import Iterable, Mapping, Sequence
from pathlib import Path
from typing import Any

from . import aufstellung, katalog, trainer
from .bericht import MatchReport
from .einsatzbild import LETZTE_SPIELTAGE, U23_ALTER
from .regelwerk import uebersetzen
from .regelwerk.spiel import Mannschaft, Person, Spiel, altersklasse_der_spielklasse

#: So weit wird nach dem ersten freien Tag gesucht. Die Wartefrist hat fuenf.
VORAUS_TAGE = 14

#: Was von einem Spieler der Liste bleibt. Kein Wappen, keine Staatsangehoerigkeit.
_FELDER = (
    "playerId",
    "firstName",
    "lastName",
    "playerIdCardNumber",
    "dateOfBirth",
    "eligibleForTeam",
    "eligibleForClub",
    "noChampionshipEligibility",
    "championshipEligibilityFrom",
    "beginDateForCompetitiveMatches",
    "guestEligibility",
    "secondEligibility",
    "suspensionLineUpError",
)

_EINSATZFELDER = (
    "matchId",
    "teamId",
    "kickoff",
    "homeTeamId",
    "homeTeamName",
    "awayTeamId",
    "awayTeamName",
    "divisionName",
    "competitionTypeName",
    "playedMinutesNormalized",
    "matchDay",
)

#: Der stille Mitspieler, der nur weiss, welche Spiele es gab.
_ZAEHLER = "_spiele"


def _knapp(einsatz: Mapping[str, Any]) -> dict[str, Any]:
    kurz = {k: einsatz[k] for k in _EINSATZFELDER if einsatz.get(k) is not None}
    for k in ("homeTeamClubLogoUrl", "awayTeamClubLogoUrl"):
        wappen = aufstellung.vereinswappen_aus_url(str(einsatz.get(k) or ""))
        if wappen:
            kurz[k] = f"id={wappen}"
    return kurz


def _spielschluessel(einsatz: Mapping[str, Any]) -> tuple[object, ...]:
    kennung = einsatz.get("matchId") or (
        einsatz.get("kickoff"),
        einsatz.get("homeTeamName"),
        einsatz.get("awayTeamName"),
    )
    return (kennung, einsatz.get("teamId"))


def kader_aus(
    liste: Iterable[Mapping[str, Any]], einsaetze: Mapping[str, Mapping[str, Any]]
) -> dict[str, Any]:
    """Spielerliste und Einsaetze, auf das eingedampft, was die Regeln lesen.

    Je Spieler nur die Spiele, in denen er auf dem Platz stand; dass es ein
    Spiel gab, steht einmal fuer alle in `spiele`. Kamen die Einsaetze eines
    Spielers nicht, steht `None` - unbekannt ist nicht leer.
    """
    spieler: list[dict[str, Any]] = []
    spiele: dict[tuple[object, ...], dict[str, Any]] = {}
    for roh in liste:
        knapp = {k: roh[k] for k in _FELDER if k in roh}
        foto = roh.get("playerPhoto")
        knapp["playerPhoto"] = {"timestamp": foto.get("timestamp")} if foto else None
        antwort = einsaetze.get(str(roh.get("playerId") or ""))
        knapp["einsaetze"] = None if antwort is None else []
        for e in (antwort or {}).get("appearances") or []:
            kurz = _knapp(e)
            spiele.setdefault(_spielschluessel(kurz), {**kurz, "playedMinutesNormalized": 0})
            if int(kurz.get("playedMinutesNormalized") or 0) > 0:
                knapp["einsaetze"].append(kurz)
        spieler.append(knapp)
    return {"spieler": spieler, "spiele": list(spiele.values())}


# ── Vorausrechnen ────────────────────────────────────────────────────────


def _norm(name: object) -> str:
    return " ".join(str(name or "").split()).casefold()


def _tag(wert: object) -> dt.date:
    return dt.date.fromisoformat(str(wert))


def _schreibweise(name: str, mannschaften: Sequence[Mapping[str, Any]]) -> str:
    """So, wie eine andere Mannschaft sie als hoehere fuehrt. Das Regelwerk
    vergleicht buchstabengenau."""
    for m in mannschaften:
        for hoehere in m.get("hoehere") or []:
            if _norm(hoehere) == _norm(name):
                return str(hoehere)
    return name


def _erdacht(
    spiel: Mapping[str, Any],
    mannschaft: Mapping[str, Any],
    mannschaften: Sequence[Mapping[str, Any]],
    minuten: int,
) -> dict[str, Any]:
    """Ein kommendes Spiel als Eintrag der Einsatzstatistik."""
    eigene = str(mannschaft["name"])
    name = _schreibweise(eigene, mannschaften)
    daheim = _norm(spiel.get("gast")) != _norm(eigene)
    gegner = str((spiel.get("gast") if daheim else spiel.get("heim")) or "")
    klasse = str(spiel.get("spielklasse") or "")
    alter = str(mannschaft.get("altersklasse") or "")
    if alter.startswith("ue") and altersklasse_der_spielklasse(klasse) != alter:
        # Die Suche in DFBnet nennt nur "1.Kreisliga (A)". Ohne das Ue waere
        # es fuer die Regeln ein Spiel der Herren.
        klasse = f"{klasse} Ü{alter[2:]}".strip()
    wappen = str((mannschaft.get("kader") or {}).get("wappen") or "")
    seite, andere = ("home", "away") if daheim else ("away", "home")
    return {
        "matchId": f"geplant-{spiel['id']}",
        "kickoff": f"{spiel['datum']}T{spiel.get('uhrzeit') or '12:00'}:00",
        "teamId": "eigene",
        f"{seite}TeamId": "eigene",
        f"{seite}TeamName": name,
        f"{seite}TeamClubLogoUrl": wappen,
        f"{andere}TeamId": "gegner",
        f"{andere}TeamName": gegner,
        "divisionName": klasse,
        "competitionTypeName": str(spiel.get("wettbewerb") or ""),
        "playedMinutesNormalized": minuten,
        "matchDay": spiel.get("spieltag"),
    }


class _Planung:
    """Ein Spieler, seine Einsaetze samt der erdachten, alle Mannschaften."""

    def __init__(self, angaben: Mapping[str, Any], ordner: Path | None) -> None:
        self.ordner = ordner
        self.mannschaften = {str(m["id"]): m for m in angaben["mannschaften"]}
        alle = list(self.mannschaften.values())
        gefunden = [m["kader"]["spieler"] for m in alle if (m.get("kader") or {}).get("spieler")]
        if not gefunden:
            raise trainer.TrainerFehler("Diesen Spieler gibt es in keiner Spielerliste.")
        self.spieler: dict[str, Any] = gefunden[0]
        bekannt = [s["einsaetze"] for s in gefunden if s.get("einsaetze") is not None]
        self.unbekannt = not bekannt
        self.pass_nr = str(self.spieler.get("playerIdCardNumber") or "")
        self.name = aufstellung.name_zusammensetzen(
            str(self.spieler.get("firstName") or ""), str(self.spieler.get("lastName") or "")
        )

        gewaehlt = {str(g) for g in angaben.get("gewaehlt") or []}
        self.spiele = sorted(
            angaben["spiele"], key=lambda s: (str(s["datum"]), str(s.get("uhrzeit") or ""))
        )
        erdacht = [
            (
                str(s["id"]) in gewaehlt,
                _erdacht(
                    s,
                    self.mannschaften[str(s["mannschaft_id"])],
                    alle,
                    90 if str(s["id"]) in gewaehlt else 0,
                ),
            )
            for s in self.spiele
        ]
        self.eigene = [*max(bekannt, key=len, default=[]), *(e for ja, e in erdacht if ja)]
        self.alle_spiele = [
            *(e for m in alle for e in (m.get("kader") or {}).get("spiele") or []),
            *(e for _, e in erdacht),
        ]
        heute = _tag(angaben["heute"])
        letzte = [_tag(s["datum"]) for s in self.spiele if str(s["id"]) in gewaehlt]
        self.ab = max([heute, *(d + dt.timedelta(days=1) for d in letzte)])

    # ---------------------------------------------------------------- Bericht

    def _roh(self, mannschaft: Mapping[str, Any]) -> tuple[dict[str, Any], str]:
        """Der Spieler, wie ihn diese Mannschaft fuehrt - und ob sie ihn fuehrt."""
        kader = mannschaft.get("kader")
        if kader and kader.get("spieler"):
            return dict(kader["spieler"]), "ja"
        # Das Spielrecht einer anderen Mannschaft sagt ueber diese nichts.
        return {**self.spieler, "eligibleForTeam": None}, "nein" if kader else "unbekannt"

    def _bericht(
        self, mannschaft: Mapping[str, Any], spiel: Mapping[str, Any], roh: Mapping[str, Any]
    ) -> MatchReport:
        eigene = str(mannschaft["name"])
        abholung = trainer.Abholung(
            spiel=dict(spiel),
            mannschaften=[
                {
                    "id": "eigene",
                    "teamName": eigene,
                    "clubLogoUrl": (mannschaft.get("kader") or {}).get("wappen") or "",
                }
            ],
            eigene_id="eigene",
            aufstellung={
                "lineUpPlayers": [dict(roh)],
                "reservePlayers": [{"playerId": _ZAEHLER, "lastName": _ZAEHLER}],
            },
            einsaetze={
                str(roh.get("playerId") or ""): {"appearances": self.eigene},
                _ZAEHLER: {"appearances": self.alle_spiele},
            },
        )
        return trainer.bericht_aus(abholung, eigene, {_ZAEHLER: 0})

    def _rechnen(
        self, mannschaft: Mapping[str, Any], spiel: Mapping[str, Any], roh: Mapping[str, Any]
    ) -> tuple[MatchReport, list[dict[str, Any]]]:
        eigene = str(mannschaft["name"])
        bericht = self._bericht(mannschaft, spiel, roh)
        befunde = []
        for v in katalog.pruefen(bericht, trainer.staffelangabe(mannschaft), self.ordner):
            if not trainer.gehoert_dazu(v, eigene):
                continue
            befund = trainer.befund_aus(v, eigene)
            if befund["regel"] == "regel_fehlerhaft" or self._ist_er(befund):
                befunde.append(befund)
        return bericht, befunde

    def _ist_er(self, befund: Mapping[str, Any]) -> bool:
        if befund["pass_nr"]:
            return bool(befund["pass_nr"] == self.pass_nr)
        return _norm(befund["person"]) == _norm(self.name)

    def _frei_ab(
        self, mannschaft: Mapping[str, Any], start: dt.date, roh: Mapping[str, Any]
    ) -> str | None:
        """Der erste Tag, an dem nichts Kritisches gegen ihn spricht.

        Ausprobiert statt gerechnet: die Frist steht in der Regeldatei, und
        der Staffelleiter kann sie aendern.
        """
        for tage in range(VORAUS_TAGE + 1):
            tag = start + dt.timedelta(days=tage)
            spiel = {"heim": mannschaft["name"], "datum": tag.isoformat()}
            _, befunde = self._rechnen(mannschaft, {**spiel, "wettbewerb": "Meisterschaft"}, roh)
            if not any(b["schwere"] == "kritisch" for b in befunde):
                return tag.isoformat()
        return None

    # --------------------------------------------------------------- Auskunft

    def _stammspieler(
        self, mannschaft: Mapping[str, Any], bericht: MatchReport
    ) -> tuple[dict[str, Any] | None, bool]:
        """Wo er Stammspieler ist, und ob er als U23 nicht mitzaehlt."""
        spiel = uebersetzen(bericht, trainer.staffelangabe(mannschaft))
        elf, person = _wer(spiel, str(mannschaft["name"]))
        angabe = person.stammspieler_angabe(elf.hoehere)
        rest = spiel.spieltage_bis_ende
        befreit = _ist_u23(person) and not (rest is not None and rest <= LETZTE_SPIELTAGE)
        if angabe is None:
            return None, befreit
        name, eigene, spiele = angabe
        return {"mannschaft": name, "eigene": eigene, "spiele": spiele}, befreit

    def _ohne_sperre(
        self, mannschaft: Mapping[str, Any], roh: Mapping[str, Any], kennung: object
    ) -> tuple[dict[str, Any], list[dict[str, Any]]]:
        """Den Sperrvermerk sagt DFBnet zu genau einem Spiel - dem, ueber das
        die Liste geholt wurde. Fuer jedes andere ist er nur ein Hinweis."""
        kader = mannschaft.get("kader") or {}
        if not aufstellung.sperrvermerk_aus_api(roh.get("suspensionLineUpError")) or (
            kennung and kennung == kader.get("kennung")
        ):
            return dict(roh), []
        stand = aufstellung.datum_deutsch(str(kader.get("datum") or ""))
        text = (
            f"DFBnet führt ihn im Spiel {f'am {stand}' if stand else 'der Spielerliste'} als "
            "gesperrt. Ob das hier noch gilt, steht erst in der Aufstellung."
        )
        return {**roh, "suspensionLineUpError": None}, [
            self._eigener_befund("sperre_offen", "Sperre ungeklärt", text)
        ]

    def _eigener_befund(self, regel: str, name: str, text: str) -> dict[str, Any]:
        return {
            "regel": regel,
            "regelname": name,
            "schwere": "warnung",
            "paragraf": "",
            "text": text,
            "person": self.name,
            "pass_nr": self.pass_nr,
        }

    def je_spiel(self, spiel: Mapping[str, Any]) -> dict[str, Any]:
        mannschaft = self.mannschaften[str(spiel["mannschaft_id"])]
        voll, liste = self._roh(mannschaft)
        roh, vorab = self._ohne_sperre(mannschaft, voll, spiel.get("kennung"))
        bericht, befunde = self._rechnen(mannschaft, spiel, roh)
        stammspieler, befreit = self._stammspieler(mannschaft, bericht)
        frei_ab = None
        if any(b["schwere"] == "kritisch" for b in befunde):
            morgen = _tag(spiel["datum"]) + dt.timedelta(days=1)
            frei_ab = self._frei_ab(mannschaft, morgen, roh)
        if self.unbekannt:
            vorab.append(
                self._eigener_befund(
                    "einsaetze_unbekannt",
                    "Einsätze unbekannt",
                    "DFBnet hat seine Einsätze nicht geliefert. Wartefrist und "
                    "Stammspieler sind ungeprüft.",
                )
            )
        return {
            "id": str(spiel["id"]),
            "befunde": [*befunde, *vorab],
            "liste": liste,
            "stammspieler": stammspieler,
            "befreit": befreit,
            "frei_ab": frei_ab,
        }

    def je_mannschaft(self, mannschaft: Mapping[str, Any]) -> dict[str, Any]:
        """Nach dem letzten angehakten Spiel: ab wann ist er hier frei?"""
        voll, liste = self._roh(mannschaft)
        roh, _ = self._ohne_sperre(mannschaft, voll, None)
        return {
            "id": str(mannschaft["id"]),
            "liste": liste,
            "frei_ab": self._frei_ab(mannschaft, self.ab, roh),
        }

    def u23(self) -> bool:
        mannschaft = next(iter(self.mannschaften.values()))
        bericht = self._bericht(
            mannschaft,
            {"heim": mannschaft["name"], "datum": self.ab.isoformat()},
            self.spieler,
        )
        return _ist_u23(_wer(uebersetzen(bericht), str(mannschaft["name"]))[1])


def _wer(spiel: Spiel, eigene: str) -> tuple[Mannschaft, Person]:
    elf = next(m for m in spiel.mannschaften if _norm(m.name) == _norm(eigene))
    return elf, elf.startelf[0]


def _ist_u23(person: Person) -> bool:
    alter = person.alter_am_1_juli
    return alter is not None and alter < U23_ALTER


def simulieren(angaben: Mapping[str, Any], ordner: Path | None = None) -> dict[str, Any]:
    """Je Spiel und je Mannschaft, was aus den angehakten Einsaetzen folgt."""
    gesucht = str(angaben.get("pass_nr") or "")
    planung = _Planung(angaben, ordner)
    if planung.pass_nr != gesucht:
        raise trainer.TrainerFehler("Diesen Spieler gibt es in keiner Spielerliste.")
    return {
        "name": planung.name,
        "u23": planung.u23(),
        # Ab diesem Tag gelten die Angaben je Mannschaft.
        "ab": planung.ab.isoformat(),
        "spiele": [planung.je_spiel(s) for s in planung.spiele],
        "mannschaften": [planung.je_mannschaft(m) for m in planung.mannschaften.values()],
    }
