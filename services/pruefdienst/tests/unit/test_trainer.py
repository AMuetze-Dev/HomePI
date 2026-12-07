"""Die Spielrechtspruefung fuer Trainer: Aufstellung vor dem Spiel.

Die Regeln selbst sind die des StaffelPilot (Regeldateien). Hier geht es um
den Weg dorthin - eigene Mannschaft finden, Bank mitzaehlen, Fremdes
weglassen - und um den Auftrag von Anfang bis Ende.
"""

from __future__ import annotations

import datetime as dt
from typing import Any

import httpx
import pytest

from homepi_pruefdienst import katalog, trainer
from homepi_pruefdienst.gateway import GatewayFehler, TrainerGateway
from homepi_pruefdienst.regelwerk import vorlagen_ausrollen
from homepi_pruefdienst.trainer_lauf import (
    BeispielTrainerLeser,
    TrainerLauf,
    beispiel_abholung,
    beispiel_spiele,
)

HEUTE = dt.date(2026, 12, 7)
EIGENE = "SV Beispiel 2"


@pytest.fixture
def regelordner(tmp_path):
    ordner = tmp_path / "regeln"
    vorlagen_ausrollen(ordner)
    katalog.zuruecksetzen()
    yield ordner
    katalog.zuruecksetzen()


def _mannschaft(**mehr: Any) -> dict[str, Any]:
    return {"name": EIGENE, "altersklasse": "maenner", "spieltage": 26, "hoehere": None, **mehr}


def _beispiel(regelordner, **mehr: Any) -> dict[str, Any]:
    spiel = beispiel_spiele(HEUTE, EIGENE)[0]
    return trainer.pruefen(
        beispiel_abholung(spiel, EIGENE, HEUTE), _mannschaft(**mehr), regelordner
    )


def _gefunden(ergebnis: dict[str, Any]) -> set[tuple[str, str]]:
    return {(b["regel"], b["person"]) for b in ergebnis["befunde"]}


# ── Die Beispielaufstellung trifft jeden Fall ─────────────────────────────


class TestBeispiel:
    def test_jeder_fall_wird_gefunden(self, regelordner) -> None:
        assert _gefunden(_beispiel(regelordner)) == {
            ("pflichtspielrecht_spaeter", "Neumann, Lukas"),
            ("stammspieler_wartefrist", "Krüger, Jonas"),
            ("stammspieler_limit", ""),
            ("stammspieler_kennzeichnung", ""),
            ("spielrecht_fehlt", "Wolf, Erik"),
            ("spielerfoto_fehlt", "Lang, Moritz"),
        }

    def test_die_u23_ausnahme_greift(self, regelordner) -> None:
        """Schulz spielte wie Krueger gestern oben, ist aber U23."""
        assert not any(b["person"] == "Schulz, Ben" for b in _beispiel(regelordner)["befunde"])

    def test_befunde_tragen_paragraf_und_lesbaren_text(self, regelordner) -> None:
        befund = next(
            b
            for b in _beispiel(regelordner)["befunde"]
            if b["regel"] == "pflichtspielrecht_spaeter"
        )

        assert befund["schwere"] == "kritisch"
        assert befund["paragraf"].startswith("§ 56")
        assert befund["pass_nr"] == "002123456"
        # Die eigene Mannschaft steht nicht davor - der Trainer sieht nur sie.
        assert befund["text"].startswith("Neumann, Lukas")

    def test_spieler_mit_startelf_und_bank(self, regelordner) -> None:
        spieler = _beispiel(regelordner)["spieler"]

        assert len(spieler) == 15
        assert spieler[0] == {
            "name": "Keller, Tom",
            "pass_nr": "001123456",
            "trikot": "1",
            "aufstellung": "startelf",
        }
        assert sum(s["aufstellung"] == "bank" for s in spieler) == 4

    def test_regeln_kommen_aus_den_dateien_des_staffelleiters(self, regelordner) -> None:
        regeln = _beispiel(regelordner)["regeln"]

        wartefrist = next(r for r in regeln if r["schluessel"] == "stammspieler_wartefrist")
        assert wartefrist["paragraf"] == "§ 68 (2) a) SpO SFV"
        assert wartefrist["quelle"] == "20_stammspieler.py"

    def test_hoehere_aus_den_namen_solange_unbestaetigt(self, regelordner) -> None:
        ergebnis = _beispiel(regelordner)

        assert ergebnis["hoehere"] == ["SV Beispiel"]
        assert ergebnis["vorschlag_hoehere"] == ["SV Beispiel"]

    def test_bestaetigt_ohne_hoehere_heisst_keine(self, regelordner) -> None:
        """Bestaetigt leer: keine Wartefrist, keine Stammspieler - das ist
        etwas anderes als "nicht bekannt"."""
        ergebnis = _beispiel(regelordner, hoehere=[])

        regeln = {b["regel"] for b in ergebnis["befunde"]}
        assert not regeln & {"stammspieler_wartefrist", "stammspieler_limit"}
        assert ergebnis["hoehere"] == []
        # Der Vorschlag bleibt - er ist das, was aus den Namen folgt.
        assert ergebnis["vorschlag_hoehere"] == ["SV Beispiel"]

    def test_bestaetigte_hoehere_gelten(self, regelordner) -> None:
        ergebnis = _beispiel(regelordner, hoehere=["SV Beispiel"])

        assert ("stammspieler_wartefrist", "Krüger, Jonas") in _gefunden(ergebnis)

    def test_spiel_kommt_mit(self, regelordner) -> None:
        spiel = _beispiel(regelordner)["spiel"]

        assert spiel["datum"] == "2026-12-09"
        assert spiel["heim"] == EIGENE
        assert spiel["spieltag"] == 14


# ── Vor dem Spiel ─────────────────────────────────────────────────────────


class TestVorDemSpiel:
    def test_die_bank_wird_geprueft_als_kaeme_sie(self, regelordner) -> None:
        """Nach dem Spiel ist ein Ersatzspieler, der nicht kam, nicht
        eingesetzt. Vorher kann jeder kommen."""
        spiel = beispiel_spiele(HEUTE, EIGENE)[0]
        abholung = beispiel_abholung(spiel, EIGENE, HEUTE)
        krueger = abholung.aufstellung["lineUpPlayers"].pop(4)
        abholung.aufstellung["reservePlayers"].append(krueger)

        ergebnis = trainer.pruefen(abholung, _mannschaft(), regelordner)

        assert ("stammspieler_wartefrist", "Krüger, Jonas") in _gefunden(ergebnis)

    def test_falsche_mannschaft_nennt_die_beiden(self, regelordner) -> None:
        spiel = beispiel_spiele(HEUTE, EIGENE)[0]
        abholung = beispiel_abholung(spiel, EIGENE, HEUTE)

        with pytest.raises(trainer.TrainerFehler, match="„SV Beispiel 2“ und „FC Beispielstadt“"):
            trainer.eigene_mannschaft(abholung.mannschaften, "SV Beispiel 3")

    def test_eigene_mannschaft_trotz_leerzeichen_und_gross_klein(self) -> None:
        gefunden = trainer.eigene_mannschaft(
            [{"id": "1", "teamName": "SV  Beispiel 2"}], "sv beispiel 2"
        )

        assert gefunden["id"] == "1"

    def test_auswaerts(self, regelordner) -> None:
        spiel = beispiel_spiele(HEUTE, EIGENE)[1]
        ergebnis = trainer.pruefen(
            beispiel_abholung(spiel, EIGENE, HEUTE), _mannschaft(), regelordner
        )

        assert ergebnis["spiel"]["gast"] == EIGENE
        assert ("spielrecht_fehlt", "Wolf, Erik") in _gefunden(ergebnis)

    def test_ohne_datum_eine_warnung(self, regelordner) -> None:
        abholung = beispiel_abholung(beispiel_spiele(HEUTE, EIGENE)[0], EIGENE, HEUTE)
        abholung.spiel["datum"] = ""

        ergebnis = trainer.pruefen(abholung, _mannschaft(), regelordner)

        assert ("spieldatum_unbekannt", "") in _gefunden(ergebnis)

    def test_befunde_zum_gegner_fallen_weg(self) -> None:
        verstoss = katalog.Violation(  # type: ignore[attr-defined]
            rule="x", severity=katalog.Severity.CRITICAL, message="m", details={"team": "FC Fremd"}
        )

        assert not trainer._gehoert_dazu(verstoss, EIGENE)

    def test_ohne_mannschaft_nur_was_den_trainer_angeht(self) -> None:
        def v(regel: str) -> Any:
            return katalog.Violation(  # type: ignore[attr-defined]
                rule=regel, severity=katalog.Severity.WARNING, message="m", details={}
            )

        assert trainer._gehoert_dazu(v("spieltage_unbekannt"), EIGENE)
        assert trainer._gehoert_dazu(v("regel_fehlerhaft"), EIGENE)
        assert not trainer._gehoert_dazu(v("ergebnis_fehlt"), EIGENE)

    def test_einsaetze_fehlen_heisst_unbekannt(self, regelordner) -> None:
        """Ohne Einsatzstatistik keine Wartefrist - aber auch kein Absturz."""
        abholung = beispiel_abholung(beispiel_spiele(HEUTE, EIGENE)[0], EIGENE, HEUTE)
        abholung.einsaetze = {}

        ergebnis = trainer.pruefen(abholung, _mannschaft(), regelordner)

        assert not any(b["regel"].startswith("stammspieler") for b in ergebnis["befunde"])


# ── Der Auftrag ───────────────────────────────────────────────────────────


class FalschesGateway:
    def __init__(self, auftrag: dict[str, Any] | None) -> None:
        self.auftrag = auftrag
        self.konto = ""
        self.schritte: list[tuple[str, int]] = []
        self.abschluesse: list[tuple[str, str]] = []
        self.spiele: list[dict[str, Any]] | None = None
        self.ergebnis: dict[str, Any] | None = None

    def fuer(self, konto: str) -> FalschesGateway:
        self.konto = konto
        return self

    def offener_auftrag(self, warten: int = 0) -> dict[str, Any] | None:
        return self.auftrag

    def zugang(self) -> tuple[str, str]:
        return ("verein01", "geheim")

    def fortschritt(self, auftrag_id: str, schritt: str, fortschritt: int) -> None:
        self.schritte.append((schritt, fortschritt))

    def abschluss(self, auftrag_id: str, zustand: str, meldung: str = "") -> None:
        self.abschluesse.append((zustand, meldung))

    def spiele_einspielen(self, auftrag_id: str, spiele: list[dict[str, Any]]) -> None:
        self.spiele = spiele

    def ergebnis_einspielen(self, auftrag_id: str, ergebnis: dict[str, Any]) -> None:
        self.ergebnis = ergebnis


def _auftrag(art: str, spiel: dict[str, Any] | None = None) -> dict[str, Any]:
    return {
        "id": "A1",
        "konto": "K1",
        "art": art,
        "angaben": {"mannschaft": _mannschaft(), "spiel": spiel or {}},
    }


class Kaputt(BeispielTrainerLeser):
    def __init__(self) -> None:
        super().__init__(lambda: HEUTE)
        self.geschlossen = False

    def aufstellung(self, spiel, mannschaft, melden):  # type: ignore[no-untyped-def]
        raise trainer.TrainerFehler("„SV Beispiel 2“ spielt laut DFBnet nicht in diesem Spiel.")

    def schliessen(self) -> None:
        self.geschlossen = True


class TestLauf:
    def test_ohne_auftrag_nichts(self) -> None:
        assert not TrainerLauf(FalschesGateway(None), BeispielTrainerLeser).runde()

    def test_pruefung(self, regelordner, monkeypatch) -> None:
        monkeypatch.setenv("PRUEFDIENST_REGELN", str(regelordner))
        gateway = FalschesGateway(_auftrag("pruefung", beispiel_spiele(HEUTE, EIGENE)[0]))

        assert TrainerLauf(gateway, lambda: BeispielTrainerLeser(lambda: HEUTE)).runde(warten=20)

        assert gateway.konto == "K1"
        assert gateway.ergebnis is not None
        assert len(gateway.ergebnis["spieler"]) == 15
        assert gateway.abschluesse == [("fertig", "15 Spieler geprüft, 5 Befunde")]
        assert [s for s, _ in gateway.schritte][:2] == [
            "Bei DFBnet anmelden",
            "Spielbericht öffnen",
        ]
        assert [f for _, f in gateway.schritte] == sorted(f for _, f in gateway.schritte)

    def test_von_hand_hinzugefuegt_bekommt_ein_beispieldatum(
        self, regelordner, monkeypatch
    ) -> None:
        monkeypatch.setenv("PRUEFDIENST_REGELN", str(regelordner))
        gateway = FalschesGateway(_auftrag("pruefung", {"kennung": "ABCDEFGHIJ12"}))

        TrainerLauf(gateway, lambda: BeispielTrainerLeser(lambda: HEUTE)).runde()

        assert gateway.ergebnis is not None
        assert gateway.ergebnis["spiel"]["kennung"] == "ABCDEFGHIJ12"
        assert gateway.ergebnis["spiel"]["datum"] == "2026-12-09"

    def test_spiele_holen(self) -> None:
        gateway = FalschesGateway(_auftrag("spiele"))

        TrainerLauf(gateway, lambda: BeispielTrainerLeser(lambda: HEUTE)).runde()

        assert gateway.spiele is not None
        assert [s["datum"] for s in gateway.spiele] == ["2026-12-09", "2026-12-16", "2026-12-02"]
        assert gateway.abschluesse == [("fertig", "3 Spiele geholt")]

    def test_fehler_wird_woertlich_gemeldet_und_der_browser_geschlossen(self) -> None:
        gateway = FalschesGateway(_auftrag("pruefung", {"kennung": "K"}))
        leser = Kaputt()

        TrainerLauf(gateway, lambda: leser).runde()

        assert gateway.abschluesse == [
            ("gescheitert", "„SV Beispiel 2“ spielt laut DFBnet nicht in diesem Spiel.")
        ]
        assert leser.geschlossen

    def test_leere_aufstellung(self, regelordner, monkeypatch) -> None:
        monkeypatch.setenv("PRUEFDIENST_REGELN", str(regelordner))

        class Leer(BeispielTrainerLeser):
            def aufstellung(self, spiel, mannschaft, melden):  # type: ignore[no-untyped-def]
                abholung = super().aufstellung(spiel, mannschaft, melden)
                abholung.aufstellung = {"lineUpPlayers": [], "reservePlayers": []}
                return abholung

        gateway = FalschesGateway(_auftrag("pruefung", beispiel_spiele(HEUTE, EIGENE)[0]))
        TrainerLauf(gateway, lambda: Leer(lambda: HEUTE)).runde()

        assert gateway.abschluesse == [("fertig", "Keine Aufstellung gefunden")]


# ── Draht ─────────────────────────────────────────────────────────────────


def draht(antwort: Any) -> tuple[TrainerGateway, list[httpx.Request]]:
    gesehen: list[httpx.Request] = []

    def handler(anfrage: httpx.Request) -> httpx.Response:
        gesehen.append(anfrage)
        return antwort(anfrage)

    g = TrainerGateway("http://artefakt", "dienst", "geheim")
    g._client = httpx.Client(base_url="http://artefakt", transport=httpx.MockTransport(handler))
    return g, gesehen


class TestTrainerGateway:
    def test_wartet_beim_artefakt_auf_arbeit(self) -> None:
        g, gesehen = draht(lambda _: httpx.Response(200, json=None))

        assert g.offener_auftrag(warten=20) is None
        assert gesehen[0].url.path == "/spielrecht/auftraege/offen"
        assert gesehen[0].url.params["warten"] == "20"

    def test_zugang_mit_den_augen_des_kontos(self) -> None:
        g, gesehen = draht(lambda _: httpx.Response(200, json={"benutzer": "b", "passwort": "p"}))

        assert g.fuer("K1").zugang() == ("b", "p")
        assert gesehen[0].url.path == "/spielrecht/zugang/abholen"
        assert gesehen[0].url.params["konto"] == "K1"

    def test_fortschritt_spiele_ergebnis_abschluss(self) -> None:
        g, gesehen = draht(lambda _: httpx.Response(204))

        g.fortschritt("A1", schritt="s", fortschritt=5)
        g.spiele_einspielen("A1", [])
        g.ergebnis_einspielen("A1", {"spieler": []})
        g.abschluss("A1", "fertig", "ok")

        assert [(r.method, r.url.path) for r in gesehen] == [
            ("POST", "/spielrecht/auftraege/A1/fortschritt"),
            ("PUT", "/spielrecht/auftraege/A1/spiele"),
            ("PUT", "/spielrecht/auftraege/A1/ergebnis"),
            ("POST", "/spielrecht/auftraege/A1/abschluss"),
        ]

    def test_fehler_kommt_als_satz(self) -> None:
        g, _ = draht(lambda _: httpx.Response(403, json={"detail": "Nur für den Prüfdienst."}))

        with pytest.raises(GatewayFehler, match="Nur für den Prüfdienst"):
            g.abschluss("A1", "fertig")


# --- Kopfdaten aus der Schnittstelle: tolerant, nichts erfinden ---------------


def test_kopfdaten_aus_der_schnittstelle() -> None:
    kopf = {
        "kickoff": "2026-12-13T14:30:00+01:00",
        "homeTeamName": "SV Musterstadt",
        "awayTeamName": "FC Beispiel",
        "matchDay": 14,
        "divisionName": "Kreisliga A",
    }
    assert trainer.spiel_aus_api(kopf) == {
        "datum": "2026-12-13",
        "uhrzeit": "14:30",
        "heim": "SV Musterstadt",
        "gast": "FC Beispiel",
        "spieltag": 14,
        "spielklasse": "Kreisliga A",
    }


@pytest.mark.parametrize("kopf", [None, [], "x", {}, {"kickoff": "kein Datum"}])
def test_kopfdaten_ohne_brauchbares_bleiben_leer(kopf: object) -> None:
    """Was nicht kam, ueberschreibt nicht, was der Trainer schon hat."""
    assert trainer.spiel_aus_api(kopf) == {}


# --- Der echte Leser ohne Browser: welche Adressen, was daraus wird ------------


class _FalscheSitzung:
    def __init__(self, antworten: dict[str, Any]) -> None:
        self.antworten = antworten
        self.gefragt: list[str] = []
        self.geoeffnet: list[str] = []

    def oeffnen(self, adresse: str) -> None:
        self.geoeffnet.append(adresse)

    def json(self, adresse: str, versuche: int = 3) -> Any:
        self.gefragt.append(adresse)
        for teil, antwort in self.antworten.items():
            if teil in adresse:
                return antwort
        return None


def _browser(antworten: dict[str, Any]) -> tuple[Any, _FalscheSitzung]:
    from homepi_pruefdienst.trainer_browser import TrainerBrowser

    browser = TrainerBrowser()
    sitzung = _FalscheSitzung(antworten)
    browser._sitzung = sitzung  # type: ignore[assignment]
    return browser, sitzung


def test_der_echte_leser_holt_nur_die_eigene_mannschaft() -> None:
    browser, sitzung = _browser(
        {
            "/teams": [
                {"id": "T1", "teamName": "SV Musterstadt II"},
                {"id": "T2", "teamName": "FC Gast"},
            ],
            "team/T1/line-up": {
                "lineUpPlayers": [{"playerId": "P1"}],
                "reservePlayers": [{"playerId": "P2"}, {}],
            },
            "P1/appearance-statistic": {"appearances": []},
            "report/K123": {"kickoff": "2026-12-13T14:30:00+01:00", "matchDay": 14},
        }
    )
    abholung = browser.aufstellung(
        {"kennung": "K123", "datum": "2026-12-12"}, "SV Musterstadt II", lambda *_: None
    )
    assert sitzung.geoeffnet == ["https://www.dfbnet.org/sbo-mobile/v2/#/match-report/report/K123"]
    assert not any("team/T2" in a for a in sitzung.gefragt)
    assert abholung.eigene_id == "T1"
    assert set(abholung.einsaetze) == {"P1"}, "P2 kam nicht: unbekannt, nicht leer"
    assert abholung.spiel["datum"] == "2026-12-13"
    assert abholung.spiel["spieltag"] == 14


def test_der_echte_leser_sagt_wenn_keine_aufstellung_kam() -> None:
    browser, _ = _browser({"/teams": [{"id": "T1", "teamName": "SV Musterstadt II"}]})
    with pytest.raises(trainer.TrainerFehler, match="schon angelegt"):
        browser.aufstellung({"kennung": "K1"}, "SV Musterstadt II", lambda *_: None)


def test_der_echte_leser_hat_noch_keine_spielliste() -> None:
    browser, _ = _browser({})
    with pytest.raises(trainer.TrainerFehler, match="Link"):
        browser.spiele("SV Musterstadt II", lambda *_: None)
