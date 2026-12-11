"""Der Kaderplaner: was waere, wenn er am Samstag oben spielt?

Dieselben Regeldateien wie bei der Pruefung, auf erdachte Einsaetze. Belegt am
11.12.2026: `team/<id>/eligible-squad-players` liefert die
Spielberechtigungsliste in der Form der Aufstellung, die Einsaetze dazu kommen
je Spieler.

Die Namen sind erfunden.
"""

from __future__ import annotations

import datetime as dt
from typing import Any

import pytest

from homepi_pruefdienst import katalog, planer, trainer
from homepi_pruefdienst.regelwerk import vorlagen_ausrollen

HEUTE = dt.date(2026, 12, 10)
ERSTE, DRITTE = "SV Musterstadt", "SV Musterstadt 3"


@pytest.fixture
def regelordner(tmp_path):  # type: ignore[no-untyped-def]
    ordner = tmp_path / "regeln"
    vorlagen_ausrollen(ordner)
    katalog.zuruecksetzen()
    yield ordner
    katalog.zuruecksetzen()


def _einsatz(tag: str, fuer: str, minuten: int = 90, spieltag: int | None = None) -> dict[str, Any]:
    return {
        "matchId": f"M-{fuer}-{tag}",
        "kickoff": f"{tag}T15:00:00.000+01:00",
        "homeTeamName": fuer,
        "awayTeamName": "Gegner",
        "homeTeamId": f"ID-{fuer}",
        "awayTeamId": "ID-G",
        "teamId": f"ID-{fuer}",
        "divisionName": "Stadtliga",
        "competitionTypeName": "Meisterschaft",
        "playedMinutesNormalized": minuten,
        "matchDay": spieltag,
        "jerseyNumber": 9,
    }


def _roh(alter: int = 28, **mehr: Any) -> dict[str, Any]:
    return {
        "playerId": "P1",
        "firstName": "Max",
        "lastName": "Muster",
        "playerIdCardNumber": "0001-0001",
        "dateOfBirth": f"{2026 - alter}-03-15",
        "playerPhoto": {"id": "x", "thumbnailUrl": "…", "timestamp": "2025-01-01T00:00:00Z"},
        "eligibleForTeam": True,
        "eligibleForClub": True,
        "noChampionshipEligibility": False,
        "championshipEligibilityFrom": None,
        "beginDateForCompetitiveMatches": "2020-07-01",
        "guestEligibility": False,
        "secondEligibility": False,
        "suspensionLineUpError": None,
        "nationality": {"shortName": "D"},
        **mehr,
    }


#: Sieben Spiele der Ersten bisher, freitags im Herbst.
SPIELE_DER_ERSTEN = [
    _einsatz((dt.date(2026, 9, 4) + dt.timedelta(days=7 * i)).isoformat(), ERSTE, 0, i + 1)
    for i in range(7)
]


def _kader(roh: dict[str, Any] | None, einsaetze: list[dict[str, Any]], **mehr: Any) -> dict:
    return {
        "kennung": "ALT",
        "datum": "2026-12-01",
        "wappen": "",
        "spiele": SPIELE_DER_ERSTEN,
        "spieler": None if roh is None else {**roh, "einsaetze": einsaetze},
        **mehr,
    }


def _spiel(id_: str, mannschaft: str, tag: str, **mehr: Any) -> dict[str, Any]:
    return {
        "id": id_,
        "mannschaft_id": "m1" if mannschaft == ERSTE else "m3",
        "kennung": f"K{id_}",
        "heim": mannschaft,
        "gast": "Gegner",
        "datum": tag,
        "uhrzeit": "14:00",
        "spieltag": 14,
        "spielklasse": "Stadtliga",
        "wettbewerb": "Meisterschaft",
        **mehr,
    }


SAMSTAG_OBEN = _spiel("oben", ERSTE, "2026-12-12")
SONNTAG_UNTEN = _spiel("unten", DRITTE, "2026-12-13")
SPAETER_UNTEN = _spiel("spaeter", DRITTE, "2026-12-20")


def _angaben(
    gewaehlt: list[str],
    roh: dict[str, Any] | None = None,
    einsaetze: list[dict[str, Any]] | None = None,
    **mehr: Any,
) -> dict[str, Any]:
    roh = roh or _roh()
    kader = _kader(roh, einsaetze or [])
    return {
        "heute": HEUTE.isoformat(),
        "pass_nr": roh["playerIdCardNumber"],
        "gewaehlt": gewaehlt,
        "mannschaften": [
            {
                "id": "m1",
                "name": ERSTE,
                "altersklasse": "maenner",
                "spieltage": 26,
                "hoehere": [],
                "kader": kader,
            },
            {
                "id": "m3",
                "name": DRITTE,
                "altersklasse": "maenner",
                "spieltage": 26,
                "hoehere": [ERSTE],
                "kader": kader,
            },
        ],
        "spiele": [SAMSTAG_OBEN, SONNTAG_UNTEN, SPAETER_UNTEN],
        **mehr,
    }


def _je_spiel(ergebnis: dict[str, Any]) -> dict[str, dict[str, Any]]:
    return {s["id"]: s for s in ergebnis["spiele"]}


def _je_mannschaft(ergebnis: dict[str, Any]) -> dict[str, dict[str, Any]]:
    return {m["id"]: m for m in ergebnis["mannschaften"]}


def _regeln(spiel: dict[str, Any]) -> set[str]:
    return {b["regel"] for b in spiel["befunde"]}


# --- Wartefrist -----------------------------------------------------------


def test_samstag_oben_heisst_sonntag_unten_nicht(regelordner) -> None:  # type: ignore[no-untyped-def]
    je = _je_spiel(planer.simulieren(_angaben(["oben"]), regelordner))

    assert "stammspieler_wartefrist" in _regeln(je["unten"])
    assert je["unten"]["frei_ab"] == "2026-12-18"
    assert je["oben"]["befunde"] == []
    assert je["spaeter"]["befunde"] == []


def test_ohne_einsatz_oben_darf_er(regelordner) -> None:  # type: ignore[no-untyped-def]
    je = _je_spiel(planer.simulieren(_angaben([]), regelordner))

    assert [s["befunde"] for s in je.values()] == [[], [], []]
    assert je["unten"]["frei_ab"] is None


def test_unten_spielen_sperrt_oben_nicht(regelordner) -> None:  # type: ignore[no-untyped-def]
    angaben = _angaben(["unten"])
    angaben["spiele"].append(_spiel("oben2", ERSTE, "2026-12-15"))

    je = _je_spiel(planer.simulieren(angaben, regelordner))

    assert je["oben2"]["befunde"] == []


def test_ein_echter_einsatz_zaehlt_auch(regelordner) -> None:  # type: ignore[no-untyped-def]
    je = _je_spiel(
        planer.simulieren(_angaben([], einsaetze=[_einsatz("2026-12-09", ERSTE)]), regelordner)
    )

    assert "stammspieler_wartefrist" in _regeln(je["unten"])
    assert je["unten"]["frei_ab"] == "2026-12-15"


def test_die_u23_ist_ausgenommen(regelordner) -> None:  # type: ignore[no-untyped-def]
    ergebnis = planer.simulieren(_angaben(["oben"], roh=_roh(alter=21)), regelordner)

    assert ergebnis["u23"] is True
    assert _je_spiel(ergebnis)["unten"]["befunde"] == []


def test_an_den_letzten_vier_spieltagen_gilt_die_ausnahme_nicht(regelordner) -> None:  # type: ignore[no-untyped-def]
    angaben = _angaben(["oben"], roh=_roh(alter=21))
    angaben["spiele"][1] = {**SONNTAG_UNTEN, "spieltag": 24}

    unten = _je_spiel(planer.simulieren(angaben, regelordner))["unten"]

    assert "stammspieler_wartefrist" in _regeln(unten)
    assert unten["befreit"] is False


def test_die_mannschaften_werden_getrennt_beurteilt(regelordner) -> None:  # type: ignore[no-untyped-def]
    """Ohne hinterlegte hoehere Mannschaft wirkt der Einsatz nicht hinueber."""
    angaben = _angaben(["oben"])
    angaben["mannschaften"][1]["hoehere"] = []

    je = _je_spiel(planer.simulieren(angaben, regelordner))

    assert je["unten"]["befunde"] == []


def test_unbestaetigt_gilt_der_name(regelordner) -> None:  # type: ignore[no-untyped-def]
    angaben = _angaben(["oben"])
    angaben["mannschaften"][1]["hoehere"] = None

    je = _je_spiel(planer.simulieren(angaben, regelordner))

    assert "stammspieler_wartefrist" in _regeln(je["unten"])


def test_der_name_der_hoeheren_darf_anders_geschrieben_sein(regelordner) -> None:  # type: ignore[no-untyped-def]
    angaben = _angaben(["oben"])
    angaben["mannschaften"][1]["hoehere"] = ["sv  musterstadt"]

    je = _je_spiel(planer.simulieren(angaben, regelordner))

    assert "stammspieler_wartefrist" in _regeln(je["unten"])


def test_ue35_und_herren_stehen_nebeneinander(regelordner) -> None:  # type: ignore[no-untyped-def]
    """Die Spielklasse aus der Suche nennt das Ue nicht ("1.Kreisliga (A)")."""
    angaben = _angaben(["oben"])
    angaben["mannschaften"][0]["altersklasse"] = "ue35"
    angaben["spiele"][0] = {**SAMSTAG_OBEN, "spielklasse": "1.Kreisliga (A)"}

    je = _je_spiel(planer.simulieren(angaben, regelordner))

    assert je["unten"]["befunde"] == []


# --- Stammspieler ---------------------------------------------------------


def _oft_oben(anzahl: int) -> list[dict[str, Any]]:
    return [{**e, "playedMinutesNormalized": 90} for e in SPIELE_DER_ERSTEN[:anzahl]]


def test_er_spielt_sich_fest(regelordner) -> None:  # type: ignore[no-untyped-def]
    """Drei von sieben - noch keiner. Mit dem Samstag vier von acht: einer."""
    angaben = _angaben([], einsaetze=_oft_oben(3))
    angaben["spiele"][0] = {**SAMSTAG_OBEN, "spieltag": 8}

    ohne = _je_spiel(planer.simulieren(angaben, regelordner))
    mit = _je_spiel(planer.simulieren({**angaben, "gewaehlt": ["oben"]}, regelordner))

    assert ohne["spaeter"]["stammspieler"] is None
    assert mit["spaeter"]["stammspieler"] == {"mannschaft": ERSTE, "eigene": 4, "spiele": 8}
    assert mit["spaeter"]["befreit"] is False


def test_aussetzen_loest_ihn(regelordner) -> None:  # type: ignore[no-untyped-def]
    """Vier von sieben sind Stammspieler. Zwei Spiele oben ohne ihn: vier von neun."""
    angaben = _angaben([], einsaetze=_oft_oben(4))
    angaben["spiele"] = [
        {**SAMSTAG_OBEN, "spieltag": 8},
        SONNTAG_UNTEN,
        _spiel("oben2", ERSTE, "2026-12-19", spieltag=9),
        SPAETER_UNTEN,
    ]

    je = _je_spiel(planer.simulieren(angaben, regelordner))

    assert je["unten"]["stammspieler"] == {"mannschaft": ERSTE, "eigene": 4, "spiele": 8}
    assert je["spaeter"]["stammspieler"] is None


def test_stammspieler_unter_23_zaehlt_nicht_zur_grenze(regelordner) -> None:  # type: ignore[no-untyped-def]
    je = _je_spiel(
        planer.simulieren(_angaben([], roh=_roh(alter=20), einsaetze=_oft_oben(7)), regelordner)
    )

    assert je["spaeter"]["stammspieler"]["eigene"] == 7
    assert je["spaeter"]["befreit"] is True


# --- Ab wann frei ---------------------------------------------------------


def test_je_mannschaft_ab_wann_er_wieder_frei_ist(regelordner) -> None:  # type: ignore[no-untyped-def]
    je = _je_mannschaft(planer.simulieren(_angaben(["oben"]), regelordner))

    assert je["m3"]["frei_ab"] == "2026-12-18"
    assert je["m1"]["frei_ab"] == "2026-12-13"


def test_ohne_auswahl_ab_heute(regelordner) -> None:  # type: ignore[no-untyped-def]
    je = _je_mannschaft(planer.simulieren(_angaben([]), regelordner))

    assert je["m3"]["frei_ab"] == HEUTE.isoformat()


def test_nie_frei_heisst_kein_datum(regelordner) -> None:  # type: ignore[no-untyped-def]
    ergebnis = planer.simulieren(_angaben([], roh=_roh(eligibleForTeam=False)), regelordner)

    assert _je_mannschaft(ergebnis)["m3"]["frei_ab"] is None
    assert _je_spiel(ergebnis)["unten"]["frei_ab"] is None


# --- Spielerliste und Sperre ----------------------------------------------


def test_wer_nicht_auf_der_liste_steht(regelordner) -> None:  # type: ignore[no-untyped-def]
    angaben = _angaben([])
    angaben["mannschaften"][1]["kader"] = _kader(None, [])

    je = _je_spiel(planer.simulieren(angaben, regelordner))

    assert je["unten"]["liste"] == "nein"
    assert je["oben"]["liste"] == "ja"


def test_ohne_geholte_liste_ist_es_unbekannt(regelordner) -> None:  # type: ignore[no-untyped-def]
    angaben = _angaben(["oben"], roh=_roh(eligibleForTeam=False))
    angaben["mannschaften"][1]["kader"] = None

    unten = _je_spiel(planer.simulieren(angaben, regelordner))["unten"]

    assert unten["liste"] == "unbekannt"
    # Kein Spielrecht in der einen sagt nichts ueber die andere.
    assert _regeln(unten) == {"stammspieler_wartefrist"}


def test_unbekannter_spieler(regelordner) -> None:  # type: ignore[no-untyped-def]
    with pytest.raises(trainer.TrainerFehler, match="Spielerliste"):
        planer.simulieren({**_angaben([]), "pass_nr": "9999"}, regelordner)


def test_die_sperre_gilt_fuer_das_spiel_der_liste(regelordner) -> None:  # type: ignore[no-untyped-def]
    """DFBnet sagt es zu genau einem Spiel. Fuer spaetere weiss es niemand."""
    angaben = _angaben([], roh=_roh(suspensionLineUpError=True))
    for m in angaben["mannschaften"]:
        m["kader"]["kennung"] = "Kunten"

    je = _je_spiel(planer.simulieren(angaben, regelordner))

    assert any(b["schwere"] == "kritisch" for b in je["unten"]["befunde"])
    assert _regeln(je["spaeter"]) == {"sperre_offen"}
    assert je["spaeter"]["befunde"][0]["schwere"] == "warnung"


def test_ein_altes_spiel_der_liste_sperrt_nichts_hart(regelordner) -> None:  # type: ignore[no-untyped-def]
    ergebnis = planer.simulieren(
        _angaben([], roh=_roh(suspensionLineUpError="Gesperrt bis auf Weiteres")), regelordner
    )

    assert all(_regeln(s) == {"sperre_offen"} for s in ergebnis["spiele"])
    assert "01.12.2026" in ergebnis["spiele"][0]["befunde"][0]["text"]


def test_befunde_zu_anderen_fallen_weg(regelordner) -> None:  # type: ignore[no-untyped-def]
    """Ein Mann ist keine Elf: was die Regeln ueber die Aufstellung sagen, ist
    hier Rauschen."""
    ergebnis = planer.simulieren(_angaben(["oben", "unten"]), regelordner)

    assert all(b["person"] == "Muster, Max" for s in ergebnis["spiele"] for b in s["befunde"])


def test_spiele_nach_datum(regelordner) -> None:  # type: ignore[no-untyped-def]
    angaben = _angaben([])
    angaben["spiele"].reverse()

    assert [s["id"] for s in planer.simulieren(angaben, regelordner)["spiele"]] == [
        "oben",
        "unten",
        "spaeter",
    ]


# --- Was vom Kader gespeichert wird ---------------------------------------


def test_kader_behaelt_nur_was_die_regeln_brauchen() -> None:
    kader = planer.kader_aus(
        [_roh()],
        {
            "P1": {
                "appearances": [
                    _einsatz("2026-11-01", ERSTE),
                    _einsatz("2026-11-08", ERSTE, minuten=0),
                ]
            }
        },
    )

    (spieler,) = kader["spieler"]
    assert "nationality" not in spieler
    assert spieler["playerPhoto"] == {"timestamp": "2025-01-01T00:00:00Z"}
    assert [e["kickoff"][:10] for e in spieler["einsaetze"]] == ["2026-11-01"]
    assert "jerseyNumber" not in spieler["einsaetze"][0]
    # Gespielt hat die Erste beide Male - auch das ohne ihn zaehlt.
    assert len(kader["spiele"]) == 2


def test_kader_zaehlt_ein_spiel_einmal() -> None:
    kader = planer.kader_aus(
        [_roh(), _roh(playerId="P2", playerIdCardNumber="0002-0002")],
        {
            "P1": {"appearances": [_einsatz("2026-11-01", ERSTE)]},
            "P2": {"appearances": [_einsatz("2026-11-01", ERSTE)]},
        },
    )

    assert len(kader["spiele"]) == 1


def test_fehlen_die_einsaetze_steht_es_dabei() -> None:
    """Unbekannt ist nicht leer - sonst heisst es faelschlich "darf"."""
    kader = planer.kader_aus([_roh()], {})

    assert kader["spieler"][0]["einsaetze"] is None


def test_unbekannte_einsaetze_werden_gesagt(regelordner) -> None:  # type: ignore[no-untyped-def]
    angaben = _angaben([])
    for m in angaben["mannschaften"]:
        m["kader"]["spieler"]["einsaetze"] = None

    je = _je_spiel(planer.simulieren(angaben, regelordner))

    assert _regeln(je["unten"]) == {"einsaetze_unbekannt"}
