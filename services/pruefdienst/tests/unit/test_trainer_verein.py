"""Der Trainer-Leser mit einer Vereinskennung - nach dem, was DFBnet am
09.12.2026 einem Vereinskonto wirklich zeigte.

Der Weg, belegt im Browser: Menue "Spielberichte" -> Suche nach Zeitraum ->
Trefferliste mit Gruppenzeilen ("Herren, 2.Kreisliga (B), ...") und je Spiel
einem Verweis `/sbo-mobile/v2/#/match-report/report/<kennung>?dmg_company=DFBNET`.
Die App tauscht beim Oeffnen die Kennung gegen die des Berichts; danach
antworten `report/<bericht>/teams`, `.../info`, `team/<id>/line-up` und die
Einsaetze. Direkt in die App gesprungen gab es auf dem Pi 401.

Die Namen hier sind erfunden, der Aufbau ist der echte.
"""

from __future__ import annotations

import datetime as dt
from typing import Any

import pytest

from homepi_pruefdienst import trainer
from homepi_pruefdienst.trainer_lauf import BeispielTrainerLeser, TrainerLauf

HEUTE = dt.date(2026, 12, 9)

#: So kommt die Trefferliste aus der Seite (je `tr`: Zellen, Verweis, Titel).
TREFFER: list[dict[str, Any]] = [
    {"zellen": [], "href": "", "titel": ["Spieltag"]},
    {
        "zellen": [
            "Herren Ü35, 1.Kreisliga (A), Kreis Muster\n633221 - Meisterschaft, Stadtliga Ü35"
        ],
        "href": "",
        "titel": [],
    },
    {
        "zellen": [
            "",
            "",
            "027",
            "Sa.\n05.12.2026\n10:30",
            "6",
            "SpVgg Nord",
            "-",
            "FV Hafen",
            "8 : 0",
            "",
        ],
        "href": "/sbo-mobile/v2/#/match-report/report/031UE35000000000VS5489BUVUR5FS5A?dmg_company=DFBNET",
        "titel": ["Spiel ist freigegeben"],
    },
    {
        "zellen": ["Herren, 2.Kreisliga (B), Kreis Muster\n633202 - Meisterschaft, Stadtliga B"],
        "href": "",
        "titel": [],
    },
    {
        "zellen": [
            "",
            "",
            "091",
            "So.\n06.12.2026\n11:00",
            "13",
            "SG Mitte 2",
            "-",
            "FV Hafen",
            "3 : 4",
            "",
        ],
        "href": "/sbo-mobile/v2/#/match-report/report/031HERREN13000000VS5489BUVUR5FS5A?dmg_company=DFBNET",
        "titel": ["Spiel ist freigegeben"],
    },
    {
        "zellen": [
            "",
            "",
            "078",
            "Do.\n17.12.2026\n19:30",
            "12",
            "FV Hafen",
            "-",
            "SV Eintracht Ost",
            "",
            "",
        ],
        "href": "/sbo-mobile/v2/#/match-report/report/031HERREN12000000VS5489BUVUR5FS5A?dmg_company=DFBNET",
        "titel": ["In Planung"],
    },
]


# --- Spielliste aus der Trefferliste ---------------------------------------


def test_spiele_der_eigenen_mannschaft_aus_der_trefferliste() -> None:
    spiele = trainer.spiele_aus_trefferliste(TREFFER, "FV Hafen", ["Herren"])
    assert spiele == [
        {
            "kennung": "031HERREN13000000VS5489BUVUR5FS5A",
            "heim": "SG Mitte 2",
            "gast": "FV Hafen",
            "datum": "2026-12-06",
            "uhrzeit": "11:00",
            "spieltag": 13,
            "spielklasse": "2.Kreisliga (B)",
            "wettbewerb": "Meisterschaft",
        },
        {
            "kennung": "031HERREN12000000VS5489BUVUR5FS5A",
            "heim": "FV Hafen",
            "gast": "SV Eintracht Ost",
            "datum": "2026-12-17",
            "uhrzeit": "19:30",
            "spieltag": 12,
            "spielklasse": "2.Kreisliga (B)",
            "wettbewerb": "Meisterschaft",
        },
    ]


def test_herren_und_ue35_heissen_gleich_und_bleiben_getrennt() -> None:
    """Beide Mannschaften heissen in DFBnet "FV Hafen" - die Gruppe trennt sie."""
    ue35 = trainer.spiele_aus_trefferliste(TREFFER, "FV Hafen", ["Herren Ü35", "Ü35"])
    assert [s["kennung"] for s in ue35] == ["031UE35000000000VS5489BUVUR5FS5A"]


def test_ohne_bekannte_mannschaftsart_zaehlt_nur_der_name() -> None:
    alle = trainer.spiele_aus_trefferliste(TREFFER, "fv  hafen", [])
    assert len(alle) == 3


def test_fremde_mannschaft_bekommt_keine_spiele() -> None:
    assert trainer.spiele_aus_trefferliste(TREFFER, "FV Hafen 2", ["Herren"]) == []


def test_verweis_zu_einer_kennung() -> None:
    assert trainer.verweis_zu(TREFFER, "031HERREN12000000VS5489BUVUR5FS5A").startswith(
        "/sbo-mobile/v2/#/match-report/report/031HERREN12"
    )
    assert trainer.verweis_zu(TREFFER, "GIBTESNICHT000") == ""


# --- Eigene Mannschaft: Name zuerst, sonst das Zeichen von DFBnet ----------


def test_eigene_mannschaft_ueber_own_team_wenn_der_name_nicht_passt() -> None:
    mannschaften = [
        {"id": "T1", "teamName": "FV Hafen Dresden", "ownTeam": True},
        {"id": "T2", "teamName": "SV Eintracht Ost", "ownTeam": False},
    ]
    assert trainer.eigene_mannschaft(mannschaften, "FV Hafen")["id"] == "T1"


def test_der_name_schlaegt_own_team() -> None:
    mannschaften = [
        {"id": "T1", "teamName": "FV Hafen", "ownTeam": False},
        {"id": "T2", "teamName": "FV Hafen 2", "ownTeam": True},
    ]
    assert trainer.eigene_mannschaft(mannschaften, "FV Hafen")["id"] == "T1"


def test_ohne_namen_und_ohne_eindeutiges_own_team_ein_grund() -> None:
    mannschaften = [
        {"id": "T1", "teamName": "A", "ownTeam": False},
        {"id": "T2", "teamName": "B", "ownTeam": False},
    ]
    with pytest.raises(trainer.TrainerFehler, match="„A“ und „B“"):
        trainer.eigene_mannschaft(mannschaften, "FV Hafen")


# --- Kopfdaten aus report/<bericht>/info ----------------------------------


def test_kopfdaten_aus_info() -> None:
    info = {
        "planedKickoff": "2026-12-17T19:30:00.000+01:00",
        "homeTeamName": "FV Hafen",
        "guestTeamName": "SV Eintracht Ost",
        "matchDay": 12,
        "divisionName": "2.Kreisliga (B)",
    }
    assert trainer.spiel_aus_api(info) == {
        "datum": "2026-12-17",
        "uhrzeit": "19:30",
        "heim": "FV Hafen",
        "gast": "SV Eintracht Ost",
        "spieltag": 12,
        "spielklasse": "2.Kreisliga (B)",
    }


# --- Der echte Leser mit falscher Sitzung ---------------------------------


class _Sitzung:
    """Steht fuer den Browser: Trefferliste, Bericht oeffnen, Schnittstelle."""

    def __init__(
        self,
        antworten: dict[str, Any],
        treffer: list[dict[str, Any]] | None = None,
        bericht: tuple[str, Any] = (
            "032BERICHT00000000",
            {"planedKickoff": "2026-12-17T19:30:00+01:00", "matchDay": 12},
        ),
    ) -> None:
        self.antworten = antworten
        self.treffer = TREFFER if treffer is None else treffer
        self.bericht = bericht
        self.gesucht: list[tuple[dt.date, dt.date]] = []
        self.geoeffnet: list[str] = []
        self.gefragt: list[str] = []

    def trefferliste(self, von: dt.date, bis: dt.date) -> list[dict[str, Any]]:
        self.gesucht.append((von, bis))
        return self.treffer

    def bericht_oeffnen(self, adresse: str) -> tuple[str, Any]:
        self.geoeffnet.append(adresse)
        return self.bericht

    def json(self, adresse: str, versuche: int = 3) -> Any:
        self.gefragt.append(adresse)
        for teil, antwort in self.antworten.items():
            if teil in adresse:
                return antwort
        return None


def _browser(sitzung: _Sitzung) -> Any:
    from homepi_pruefdienst.trainer_browser import TrainerBrowser

    browser = TrainerBrowser(heute=lambda: HEUTE)
    browser._sitzung = sitzung  # type: ignore[assignment]
    return browser


ANTWORTEN: dict[str, Any] = {
    "report/032BERICHT00000000/teams": [
        {"id": "T1", "teamName": "FV Hafen", "ownTeam": True},
        {"id": "T2", "teamName": "SV Eintracht Ost", "ownTeam": False},
    ],
    "team/T1/line-up": {
        "lineUpPlayers": [{"playerId": "P1"}],
        "reservePlayers": [{"playerId": "P2"}, {}],
    },
    "P1/appearance-statistic": {"appearances": []},
}


def test_spiele_holen_sucht_vier_wochen_voraus_und_eine_zurueck() -> None:
    sitzung = _Sitzung({})
    spiele = _browser(sitzung).spiele("FV Hafen", lambda *_: None, altersklasse="maenner")
    assert sitzung.gesucht == [(HEUTE - dt.timedelta(days=7), HEUTE + dt.timedelta(days=35))]
    assert [s["datum"] for s in spiele] == ["2026-12-06", "2026-12-17"]


def test_pruefung_oeffnet_den_bericht_ueber_den_verweis_der_trefferliste() -> None:
    sitzung = _Sitzung(ANTWORTEN)
    abholung = _browser(sitzung).aufstellung(
        {"kennung": "031HERREN12000000VS5489BUVUR5FS5A", "datum": "2026-12-17"},
        "FV Hafen",
        lambda *_: None,
    )
    assert sitzung.gesucht == [(dt.date(2026, 12, 16), dt.date(2026, 12, 18))]
    assert sitzung.geoeffnet == [
        "https://www.dfbnet.org/sbo-mobile/v2/#/match-report/report/"
        "031HERREN12000000VS5489BUVUR5FS5A?dmg_company=DFBNET"
    ]
    # Gefragt wird mit der Kennung des Berichts, nicht mit der aus der Liste.
    assert any("report/032BERICHT00000000/teams" in a for a in sitzung.gefragt)
    assert not any("team/T2" in a for a in sitzung.gefragt)
    assert abholung.eigene_id == "T1"
    assert set(abholung.einsaetze) == {"P1"}, "P2 kam nicht: unbekannt, nicht leer"
    # Die Kennung bleibt die des Spiels - unter ihr kennt das Artefakt es.
    assert abholung.spiel["kennung"] == "031HERREN12000000VS5489BUVUR5FS5A"
    assert abholung.spiel["datum"] == "2026-12-17"
    assert abholung.spiel["spieltag"] == 12


def test_kennung_aus_der_app_geht_ueber_die_berichtsadresse() -> None:
    """Wer den Link aus der geoeffneten App kopiert, hat die Berichtskennung -
    die steht in keiner Trefferliste."""
    sitzung = _Sitzung(ANTWORTEN)
    _browser(sitzung).aufstellung({"kennung": "032BERICHT00000000"}, "FV Hafen", lambda *_: None)
    assert sitzung.gesucht == [(HEUTE - dt.timedelta(days=7), HEUTE + dt.timedelta(days=35))]
    assert sitzung.geoeffnet == [
        "https://www.dfbnet.org/sbo-mobile/v2/#/match-report/report-details/032BERICHT00000000/info"
    ]


def test_geht_der_bericht_nicht_auf_ein_grund() -> None:
    sitzung = _Sitzung(ANTWORTEN, bericht=("", None))
    with pytest.raises(trainer.TrainerFehler, match="Spielbericht"):
        _browser(sitzung).aufstellung(
            {"kennung": "031HERREN12000000VS5489BUVUR5FS5A"}, "FV Hafen", lambda *_: None
        )


def test_ohne_aufstellung_ein_grund() -> None:
    sitzung = _Sitzung(
        {"report/032BERICHT00000000/teams": ANTWORTEN["report/032BERICHT00000000/teams"]}
    )
    with pytest.raises(trainer.TrainerFehler, match="schon angelegt"):
        _browser(sitzung).aufstellung(
            {"kennung": "031HERREN12000000VS5489BUVUR5FS5A"}, "FV Hafen", lambda *_: None
        )


# --- Der Lauf reicht die Altersklasse an die Spielsuche -------------------


class _Merker(BeispielTrainerLeser):
    def __init__(self) -> None:
        super().__init__(lambda: HEUTE)
        self.altersklasse: str | None = None

    def spiele(self, mannschaft, melden, altersklasse=""):  # type: ignore[no-untyped-def]
        self.altersklasse = altersklasse
        return []


class _Gateway:
    def fuer(self, konto: str) -> _Gateway:
        return self

    def offener_auftrag(self, warten: int = 0) -> dict[str, Any]:
        return {
            "id": "A1",
            "konto": "K1",
            "art": "spiele",
            "angaben": {"mannschaft": {"name": "FV Hafen", "altersklasse": "maenner"}},
        }

    def zugang(self) -> tuple[str, str]:
        return ("verein01", "geheim")

    def fortschritt(self, *_: Any, **__: Any) -> None:
        pass

    def abschluss(self, *_: Any, **__: Any) -> None:
        pass

    def spiele_einspielen(self, *_: Any) -> None:
        pass


def test_der_lauf_gibt_die_altersklasse_mit() -> None:
    merker = _Merker()
    TrainerLauf(_Gateway(), lambda: merker).runde()
    assert merker.altersklasse == "maenner"


# --- Entwurf vor der Freigabe: Sperrvermerk als true ----------------------


@pytest.fixture
def regelordner(tmp_path):  # type: ignore[no-untyped-def]
    from homepi_pruefdienst import katalog
    from homepi_pruefdienst.regelwerk import vorlagen_ausrollen

    ordner = tmp_path / "regeln"
    vorlagen_ausrollen(ordner)
    katalog.zuruecksetzen()
    yield ordner
    katalog.zuruecksetzen()


def test_ein_gesperrter_ersatzspieler_im_entwurf_wird_gemeldet(regelordner) -> None:  # type: ignore[no-untyped-def]
    """So kam es am 09.12.2026: Aufstellung nicht freigegeben, ein Spieler
    auf der Bank mit `suspensionLineUpError: true`. Vorher: Absturz."""
    from homepi_pruefdienst.trainer_lauf import beispiel_abholung, beispiel_spiele

    spiel = beispiel_spiele(HEUTE, "FV Hafen")[0]
    abholung = beispiel_abholung(spiel, "FV Hafen", HEUTE)
    bank = abholung.aufstellung["reservePlayers"]
    bank[0] = {**bank[0], "suspensionLineUpError": True}
    mannschaft = {"name": "FV Hafen", "altersklasse": "maenner", "spieltage": 26, "hoehere": None}

    ergebnis = trainer.pruefen(abholung, mannschaft, regelordner)

    sperren = [b for b in ergebnis["befunde"] if b["regel"] == "sperrvermerk_dfbnet"]
    assert len(sperren) == 1
    assert sperren[0]["schwere"] == "kritisch"
    assert "gesperrt" in sperren[0]["text"]
