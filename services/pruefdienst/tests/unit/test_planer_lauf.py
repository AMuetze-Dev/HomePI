"""Der Weg des Kaderplaners: Liste holen, vorausrechnen, einspielen.

Die Namen sind erfunden.
"""

from __future__ import annotations

import datetime as dt
from typing import Any

import httpx
import pytest

from homepi_pruefdienst import katalog, planer, trainer
from homepi_pruefdienst.gateway import GatewayFehler, TrainerGateway
from homepi_pruefdienst.regelwerk import vorlagen_ausrollen
from homepi_pruefdienst.trainer_browser import TrainerBrowser
from homepi_pruefdienst.trainer_lauf import BeispielTrainerLeser, TrainerLauf

HEUTE = dt.date(2026, 12, 10)
SPIEL = {"kennung": "031HERREN12000000VS5489BUVUR5FS5A", "datum": "2026-12-17"}


class _Sitzung:
    def __init__(self, liste: Any) -> None:
        self.liste = liste
        self.gefragt: list[str] = []

    def trefferliste(self, von: dt.date, bis: dt.date) -> list[dict[str, Any]]:
        return []

    def bericht_oeffnen(self, adresse: str) -> tuple[str, Any]:
        return "032BERICHT", {"planedKickoff": "2026-12-18T19:30:00+01:00"}

    def json(self, adresse: str, versuche: int = 3) -> Any:
        self.gefragt.append(adresse)
        if adresse.endswith("report/032BERICHT/teams"):
            return [
                {"id": "T1", "teamName": "FV Hafen", "clubLogoUrl": "https://x/?id=W1&s=2"},
                {"id": "T2", "teamName": "Gegner"},
            ]
        if adresse.endswith("team/T1/eligible-squad-players"):
            return self.liste
        if adresse.endswith("player/P1/appearance-statistic"):
            return {"appearances": [{"matchId": "M1", "playedMinutesNormalized": 45}]}
        return None


def _browser(sitzung: _Sitzung) -> TrainerBrowser:
    browser = TrainerBrowser(heute=lambda: HEUTE)
    browser._sitzung = sitzung  # type: ignore[assignment]
    return browser


def test_die_spielerliste_kommt_aus_der_spielberechtigungsliste() -> None:
    sitzung = _Sitzung([{"playerId": "P1", "lastName": "A"}, {"playerId": "P2", "lastName": "B"}])

    kader = _browser(sitzung).kader(dict(SPIEL), "FV Hafen", lambda *_: None)

    assert [s["lastName"] for s in kader["spieler"]] == ["A", "B"]
    assert kader["spieler"][0]["einsaetze"][0]["matchId"] == "M1"
    assert kader["spieler"][1]["einsaetze"] is None, "unbekannt, nicht leer"
    assert kader["kennung"] == SPIEL["kennung"]
    assert kader["datum"] == "2026-12-18"
    assert kader["wappen"] == "id=W1"
    # Die Aufstellung braucht es dafuer nicht - sie ist oft noch nicht da.
    assert not any("line-up" in a for a in sitzung.gefragt)


@pytest.mark.parametrize("liste", [None, {}, []])
def test_ohne_spielerliste_ein_grund(liste: Any) -> None:
    with pytest.raises(trainer.TrainerFehler, match="Spielerliste"):
        _browser(_Sitzung(liste)).kader(dict(SPIEL), "FV Hafen", lambda *_: None)


# --- Der Lauf -------------------------------------------------------------


class _Gateway:
    def __init__(self, art: str, simulation: dict[str, Any] | None = None) -> None:
        self.art = art
        self.simulation = simulation
        self.kader: dict[str, Any] | None = None
        self.ergebnis: dict[str, Any] | None = None
        self.abschluesse: list[tuple[str, str]] = []

    def fuer(self, konto: str) -> _Gateway:
        return self

    def offener_auftrag(self, warten: int = 0) -> dict[str, Any]:
        angaben = {
            "mannschaft": {"name": "SV Musterstadt II", "altersklasse": "maenner"},
            "spiel": dict(SPIEL),
        }
        return {"id": "A1", "konto": "K1", "art": self.art, "angaben": angaben}

    def zugang(self) -> tuple[str, str]:
        assert self.art != "simulation", "Dafuer braucht es DFBnet nicht"
        return ("verein01", "geheim")

    def fortschritt(self, auftrag_id: str, schritt: str, fortschritt: int) -> None: ...

    def abschluss(self, auftrag_id: str, zustand: str, meldung: str = "") -> None:
        self.abschluesse.append((zustand, meldung))

    def kader_einspielen(self, auftrag_id: str, kader: dict[str, Any]) -> None:
        self.kader = kader

    def simulation_holen(self, auftrag_id: str) -> dict[str, Any]:
        assert self.simulation is not None
        return self.simulation

    def simulation_einspielen(self, auftrag_id: str, ergebnis: dict[str, Any]) -> None:
        self.ergebnis = ergebnis


def _leser() -> BeispielTrainerLeser:
    return BeispielTrainerLeser(lambda: HEUTE)


def test_der_lauf_holt_den_kader() -> None:
    gateway = _Gateway("kader")

    assert TrainerLauf(gateway, _leser).runde()

    assert gateway.kader is not None
    anzahl = len(gateway.kader["spieler"])
    assert gateway.abschluesse == [("fertig", f"{anzahl} Spieler geholt")]


@pytest.mark.parametrize("eigene", ["SV Musterstadt", "SV Musterstadt II"])
def test_der_beispielkader_ist_bei_jeder_mannschaft_derselbe(eigene: str) -> None:
    kader = _leser().kader(dict(SPIEL), eigene, lambda *_: None)

    oben = {e["homeTeamName"] for s in kader["spieler"] for e in s["einsaetze"] or []}
    assert oben == {"SV Musterstadt"}


def _angaben() -> dict[str, Any]:
    kader = _leser().kader(dict(SPIEL), "SV Musterstadt II", lambda *_: None)
    spieler = next(s for s in kader["spieler"] if s["lastName"] == "Brandt")
    einer = {**kader, "spieler": spieler}
    return {
        "heute": HEUTE.isoformat(),
        "pass_nr": spieler["playerIdCardNumber"],
        "gewaehlt": ["a"],
        "mannschaften": [
            {"id": "m1", "name": "SV Musterstadt", "altersklasse": "maenner", "hoehere": []}
            | {"kader": einer},
            {"id": "m2", "name": "SV Musterstadt II", "altersklasse": "maenner"}
            | {"hoehere": ["SV Musterstadt"], "kader": einer},
        ],
        "spiele": [
            {"id": "a", "mannschaft_id": "m1", "heim": "SV Musterstadt", "gast": "X"}
            | {"datum": "2026-12-12", "spieltag": 8},
            {"id": "b", "mannschaft_id": "m2", "heim": "SV Musterstadt II", "gast": "Y"}
            | {"datum": "2026-12-13", "spieltag": 14},
        ],
    }


def test_der_lauf_rechnet_ohne_dfbnet(tmp_path, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    ordner = tmp_path / "eigene-regeln"
    vorlagen_ausrollen(ordner)
    monkeypatch.setenv("PRUEFDIENST_REGELN", str(ordner))
    katalog.zuruecksetzen()
    gateway = _Gateway("simulation", _angaben())

    def kein_leser() -> BeispielTrainerLeser:
        raise AssertionError("Dafuer braucht es keinen Browser")

    assert TrainerLauf(gateway, kein_leser).runde()

    assert gateway.abschluesse == [("fertig", "")]
    assert gateway.ergebnis is not None
    b = gateway.ergebnis["spiele"][1]
    assert "stammspieler_wartefrist" in {f["regel"] for f in b["befunde"]}


def test_geht_das_rechnen_schief_steht_der_grund_da() -> None:
    gateway = _Gateway("simulation", {**_angaben(), "pass_nr": "unbekannt"})

    TrainerLauf(gateway, _leser).runde()

    assert gateway.abschluesse == [
        ("gescheitert", "Diesen Spieler gibt es in keiner Spielerliste.")
    ]


def test_der_draht() -> None:
    gesehen: list[httpx.Request] = []

    def handler(anfrage: httpx.Request) -> httpx.Response:
        gesehen.append(anfrage)
        return httpx.Response(200, json={"pass_nr": "1"})

    g = TrainerGateway("http://artefakt", "dienst", "geheim")
    g._client = httpx.Client(base_url="http://artefakt", transport=httpx.MockTransport(handler))

    g.kader_einspielen("A1", {"spieler": []})
    assert g.simulation_holen("A1") == {"pass_nr": "1"}
    g.simulation_einspielen("A1", {"spiele": []})

    assert [(r.method, r.url.path) for r in gesehen] == [
        ("PUT", "/spielrecht/auftraege/A1/kader"),
        ("GET", "/spielrecht/auftraege/A1/simulation"),
        ("PUT", "/spielrecht/auftraege/A1/simulation"),
    ]


def test_das_ergebnis_nennt_den_ersten_planbaren_tag(tmp_path) -> None:  # type: ignore[no-untyped-def]
    ordner = tmp_path / "regeln2"
    vorlagen_ausrollen(ordner)
    katalog.zuruecksetzen()

    assert planer.simulieren(_angaben(), ordner)["ab"] == "2026-12-13"


def test_eine_verworfene_simulation_haelt_niemanden_auf() -> None:
    """Der Trainer hakt schneller an, als gerechnet wird: die alte Simulation
    ist dann weg, und der Pruefdienst soll gleich die naechste nehmen."""

    class Weg(_Gateway):
        def simulation_holen(self, auftrag_id: str) -> dict[str, Any]:
            raise GatewayFehler("Diesen Auftrag gibt es nicht.")

        def abschluss(self, auftrag_id: str, zustand: str, meldung: str = "") -> None:
            raise GatewayFehler("Diesen Auftrag gibt es nicht.")

    assert TrainerLauf(Weg("simulation"), _leser).runde()


def test_im_beispielkader_hat_niemand_in_der_zukunft_gespielt() -> None:
    kader = _leser().kader(dict(SPIEL), "SV Musterstadt II", lambda *_: None)

    tage = [e["kickoff"][:10] for s in kader["spieler"] for e in s["einsaetze"] or []]
    assert tage and max(tage) < HEUTE.isoformat()
