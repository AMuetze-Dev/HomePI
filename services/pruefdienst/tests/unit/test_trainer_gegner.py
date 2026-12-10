"""Die Gegenpruefung: verstoesst der Gegner nach dem Spiel gegen eine Regel?

Belegt am 10.12.2026 mit einer Vereinskennung: nach dem Spiel antworten
`team/<gegner>/line-up` und die Einsaetze seiner Spieler mit 200, und die
Spielminuten dieses Spiels stehen in den Einsaetzen. Vor dem Spiel sagt
`teams` beim Gegner `authorizedToViewLineUp: false`, die Aufstellung 403.

Die Namen sind erfunden.
"""

from __future__ import annotations

import datetime as dt
from typing import Any

import pytest

from homepi_pruefdienst import katalog, trainer
from homepi_pruefdienst.regelwerk import vorlagen_ausrollen
from homepi_pruefdienst.trainer_browser import TrainerBrowser
from homepi_pruefdienst.trainer_lauf import (
    BeispielTrainerLeser,
    TrainerLauf,
    beispiel_abholung,
)

HEUTE = dt.date(2026, 12, 9)
EIGENE = "FV Hafen"
GEGNER = "TSV Probe 2"
MANNSCHAFT = {"name": EIGENE, "altersklasse": "maenner", "spieltage": 26, "hoehere": []}
SPIEL = {
    "kennung": "031HERREN13000000VS5489BUVUR5FS5A",
    "heim": GEGNER,
    "gast": EIGENE,
    "datum": "2026-12-06",
    "uhrzeit": "11:00",
    "spieltag": 13,
    "wettbewerb": "Meisterschaft",
}


@pytest.fixture
def regelordner(tmp_path):  # type: ignore[no-untyped-def]
    ordner = tmp_path / "regeln"
    vorlagen_ausrollen(ordner)
    katalog.zuruecksetzen()
    yield ordner
    katalog.zuruecksetzen()


def _einsatz_hier(minuten: int | None) -> dict[str, Any]:
    """Dieses Spiel in der Einsatzstatistik eines Spielers des Gegners."""
    return {
        "kickoff": "2026-12-06T11:00:00.000+01:00",
        "homeTeamName": GEGNER,
        "awayTeamName": EIGENE,
        "competitionTypeName": "Meisterschaft",
        "playedMinutesNormalized": minuten,
        "matchDay": 13,
    }


def _abholung(bank: int | None = 0) -> trainer.Abholung:
    """Der Gegner aus den Beispieldaten: Becker, Hoffmann (Elf) und Richter
    (Bank, P15) sind Stammspieler der Ersten. `bank` = Minuten der Bank."""
    abholung = beispiel_abholung(dict(SPIEL), GEGNER, HEUTE)
    abholung.aufstellung["confirmed"] = True
    for wo, minuten in (("lineUpPlayers", 90), ("reservePlayers", bank)):
        for s in abholung.aufstellung[wo]:
            alt = abholung.einsaetze.get(s["playerId"], {}).get("appearances", [])
            abholung.einsaetze[s["playerId"]] = {"appearances": [*alt, _einsatz_hier(minuten)]}
    return abholung


def _regeln(ergebnis: dict[str, Any]) -> set[str]:
    return {b["regel"] for b in ergebnis["befunde"]}


# --- Welche Mannschaft der Gegner ist -------------------------------------


def test_der_gegner_ist_die_andere_mannschaft() -> None:
    eigene = {"id": "T1", "teamName": EIGENE}
    andere = {"id": "T2", "teamName": GEGNER, "authorizedToViewLineUp": True}

    assert trainer.gegner_mannschaft([eigene, andere], eigene) is andere


def test_vor_der_freigabe_ein_grund() -> None:
    eigene = {"id": "T1", "teamName": EIGENE}
    andere = {"id": "T2", "teamName": GEGNER, "authorizedToViewLineUp": False}

    with pytest.raises(trainer.TrainerFehler, match="nicht frei"):
        trainer.gegner_mannschaft([eigene, andere], eigene)


def test_ohne_eindeutigen_gegner_ein_grund() -> None:
    eigene = {"id": "T1", "teamName": EIGENE}

    with pytest.raises(trainer.TrainerFehler, match="Gegner"):
        trainer.gegner_mannschaft([eigene], eigene)


# --- Wer gespielt hat -----------------------------------------------------


def test_ersatzspieler_ohne_minuten_zaehlen_nicht(regelordner) -> None:  # type: ignore[no-untyped-def]
    """Zwei Stammspieler von oben sind erlaubt. Der dritte sass nur draussen."""
    ergebnis = trainer.pruefen_gegner(_abholung(bank=0), MANNSCHAFT, regelordner)

    assert "stammspieler_limit" not in _regeln(ergebnis)
    assert ergebnis["luecken"] == []


def test_wer_nur_draussen_sass_bekommt_keinen_befund(regelordner) -> None:  # type: ignore[no-untyped-def]
    """Wolf (Bank) hat kein Spielrecht, kam aber nicht: kein Einsatz, kein
    Vorwurf. In der Vorschau stand er als moeglicher Verstoss da."""
    ohne = trainer.pruefen_gegner(_abholung(bank=0), MANNSCHAFT, regelordner)
    mit = trainer.pruefen_gegner(_abholung(bank=20), MANNSCHAFT, regelordner)

    assert "Wolf, Erik" not in str(ohne["befunde"])
    assert "Wolf, Erik" in str(mit["befunde"])
    assert (ohne["anzahl"], mit["anzahl"]) == (11, 15)


def test_eingewechselte_zaehlen(regelordner) -> None:  # type: ignore[no-untyped-def]
    ergebnis = trainer.pruefen_gegner(_abholung(bank=20), MANNSCHAFT, regelordner)

    assert "stammspieler_limit" in _regeln(ergebnis)


def test_auf_der_bank_ohne_angabe_ist_null_minuten(regelordner) -> None:  # type: ignore[no-untyped-def]
    """DFBnet laesst die Minuten bei manchen weg, statt 0 zu schreiben."""
    ergebnis = trainer.pruefen_gegner(_abholung(bank=None), MANNSCHAFT, regelordner)

    assert "stammspieler_limit" not in _regeln(ergebnis)


def test_ohne_jede_spielminute_steht_es_dabei(regelordner) -> None:  # type: ignore[no-untyped-def]
    """Gleich nach dem Abpfiff fehlen die Minuten noch. Dann zaehlt die Bank
    mit - aber nicht stillschweigend."""
    abholung = _abholung()
    for einsaetze in abholung.einsaetze.values():
        einsaetze["appearances"] = [
            e for e in einsaetze["appearances"] if e["kickoff"][:10] != SPIEL["datum"]
        ]

    ergebnis = trainer.pruefen_gegner(abholung, MANNSCHAFT, regelordner)

    assert "stammspieler_limit" in _regeln(ergebnis)
    assert any("Spielminuten" in text for text in ergebnis["luecken"])


# --- Was zurueckkommt -----------------------------------------------------


def test_nur_befunde_keine_aufstellung(regelordner) -> None:  # type: ignore[no-untyped-def]
    """Es sind Spieler eines fremden Vereins: zurueck geht nur, wer betroffen
    ist, nicht die ganze Aufstellung."""
    ergebnis = trainer.pruefen_gegner(_abholung(), MANNSCHAFT, regelordner)

    assert set(ergebnis) == {"gegner", "anzahl", "befunde", "hoehere", "luecken"}
    assert ergebnis["gegner"] == GEGNER
    assert ergebnis["anzahl"] == 11
    assert ergebnis["hoehere"] == ["TSV Probe"]
    assert "pflichtspielrecht_spaeter" in _regeln(ergebnis)
    assert "Keller" not in str(ergebnis), "ohne Befund kein Name"


def test_hoehere_mannschaften_kommen_nie_vom_trainer(regelordner) -> None:  # type: ignore[no-untyped-def]
    """Was der Trainer bestaetigt hat, gilt fuer seinen Verein."""
    mannschaft = {**MANNSCHAFT, "hoehere": ["FV Hafen Erste"]}

    ergebnis = trainer.pruefen_gegner(_abholung(), mannschaft, regelordner)

    assert ergebnis["hoehere"] == ["TSV Probe"]


def test_fehlende_einsaetze_sind_eine_luecke(regelordner) -> None:  # type: ignore[no-untyped-def]
    abholung = _abholung()
    del abholung.einsaetze["P03"]

    luecken = trainer.pruefen_gegner(abholung, MANNSCHAFT, regelordner)["luecken"]

    assert len(luecken) == 1
    assert "1 Spieler" in luecken[0]


def test_was_nicht_pruefbar_war_ist_kein_befund_gegen_den_gegner(regelordner) -> None:  # type: ignore[no-untyped-def]
    ergebnis = trainer.pruefen_gegner(_abholung(), {**MANNSCHAFT, "spieltage": 0}, regelordner)

    assert "spieltage_unbekannt" not in _regeln(ergebnis)
    assert any("Spieltage" in text for text in ergebnis["luecken"])


def test_ohne_datum_ist_eine_luecke(regelordner) -> None:  # type: ignore[no-untyped-def]
    abholung = _abholung()
    abholung.spiel["datum"] = ""

    luecken = trainer.pruefen_gegner(abholung, MANNSCHAFT, regelordner)["luecken"]

    assert any("Spieldatum" in text for text in luecken)


# --- Der echte Leser ------------------------------------------------------


class _Sitzung:
    def __init__(self, antworten: dict[str, Any]) -> None:
        self.antworten = antworten
        self.gefragt: list[str] = []

    def trefferliste(self, von: dt.date, bis: dt.date) -> list[dict[str, Any]]:
        return []

    def bericht_oeffnen(self, adresse: str) -> tuple[str, Any]:
        return "032BERICHT00000000", {"planedKickoff": "2026-12-06T11:00:00+01:00"}

    def json(self, adresse: str, versuche: int = 3) -> Any:
        self.gefragt.append(adresse)
        return next((a for teil, a in self.antworten.items() if teil in adresse), None)


def _teams(frei: bool = True) -> list[dict[str, Any]]:
    return [
        {"id": "T1", "teamName": EIGENE, "ownTeam": True, "authorizedToViewLineUp": True},
        {"id": "T2", "teamName": GEGNER, "ownTeam": False, "authorizedToViewLineUp": frei},
    ]


def _lesen(antworten: dict[str, Any]) -> tuple[trainer.Abholung, _Sitzung]:
    sitzung = _Sitzung(antworten)
    browser = TrainerBrowser(heute=lambda: HEUTE)
    browser._sitzung = sitzung  # type: ignore[assignment]
    return browser.aufstellung(dict(SPIEL), EIGENE, lambda *_: None, gegner=True), sitzung


def test_der_leser_holt_den_gegner_und_nicht_die_eigene() -> None:
    abholung, sitzung = _lesen(
        {
            "/teams": _teams(),
            "team/T2/line-up": {"lineUpPlayers": [{"playerId": "P1"}], "reservePlayers": []},
            "team/T2/player/P1": {"appearances": []},
        }
    )

    assert abholung.eigene_id == "T2"
    assert set(abholung.einsaetze) == {"P1"}
    assert not any("team/T1" in a for a in sitzung.gefragt)


def test_der_leser_fragt_nicht_nach_was_gesperrt_ist() -> None:
    with pytest.raises(trainer.TrainerFehler, match="nicht frei"):
        _lesen({"/teams": _teams(frei=False)})


# --- Der Lauf -------------------------------------------------------------


class _Gateway:
    def __init__(self) -> None:
        self.gegner: dict[str, Any] | None = None
        self.eigenes: dict[str, Any] | None = None
        self.ende: tuple[Any, ...] = ()

    def fuer(self, konto: str) -> _Gateway:
        return self

    def offener_auftrag(self, warten: int = 0) -> dict[str, Any]:
        return {
            "id": "A1",
            "konto": "K1",
            "art": "gegner",
            "angaben": {"mannschaft": MANNSCHAFT, "spiel": SPIEL},
        }

    def zugang(self) -> tuple[str, str]:
        return ("verein01", "geheim")

    def fortschritt(self, *_: Any, **__: Any) -> None:
        pass

    def abschluss(self, *args: Any) -> None:
        self.ende = args

    def ergebnis_einspielen(self, _: str, ergebnis: dict[str, Any]) -> None:
        self.eigenes = ergebnis

    def gegner_einspielen(self, _: str, ergebnis: dict[str, Any]) -> None:
        self.gegner = ergebnis


def test_der_lauf_spielt_den_gegner_getrennt_ein(regelordner, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    monkeypatch.setattr(katalog.regelwerk, "regelordner", lambda: regelordner)
    gateway = _Gateway()

    TrainerLauf(gateway, lambda: BeispielTrainerLeser(lambda: HEUTE)).runde()

    assert gateway.ende[1] == "fertig", gateway.ende
    assert gateway.eigenes is None, "die eigene Pruefung bleibt, wie sie war"
    assert gateway.gegner is not None
    assert gateway.gegner["gegner"] == GEGNER
