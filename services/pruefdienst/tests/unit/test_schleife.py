"""Der ganze Weg — gegen ein nachgebautes Gateway und den Demo-Leser.

Das ist der Punkt des Leser-Protokolls: anfordern, anmelden, lesen,
einspielen, abschließen und melden lässt sich hier vollständig prüfen. Offen
bleibt allein, ob die Selektoren in `dfbnet.py` noch zur Seite passen — und
das zeigt kein Test, sondern der erste echte Lauf.
"""

from __future__ import annotations

import datetime as dt
from pathlib import Path
from typing import Any, ClassVar

import pytest

from homepi_pruefdienst import dienst, fallanlage, regeln
from homepi_pruefdienst.bericht import MatchMeta, MatchReport, Player, TeamSquad
from homepi_pruefdienst.dienst import Spielzeile, Staffelkennung
from homepi_pruefdienst.gateway import GatewayFehler
from homepi_pruefdienst.leser import BeispielLeser, DemoLeser
from homepi_pruefdienst.regelwerk import lader
from homepi_pruefdienst.schleife import Prueflauf

HEUTE = dt.date.today()


def kennung(name: str) -> Staffelkennung:
    """Eine Staffel, wie der Leser sie bekommt."""
    return Staffelkennung(name=name, spielklasse="3.Kreisliga (C)", altersklasse="maenner")


#: Was am Spiel steht, wenn der Bericht nicht kam. Eine leere Liste waere die
#: gefaehrlichere Auskunft: sie sieht aus wie "geprueft und sauber".
UNGELESEN = regeln.nicht_gelesen("der Prüfdienst hat ihn nicht bekommen")

STAFFEL = {
    "id": "s1",
    "name": "Stadtliga C",
    "altersklasse": "maenner",
    "spielklasse": "3.Kreisliga (C)",
    "saison": "26/27",
    # Ohne Gericht liesse sich kein Fall anlegen -- siehe TestFallanlage.
    "sportgericht": "Sportgericht Stadtverband Fußball Dresden e.V.",
    "aktiv": True,
}


def zeile(kennung: str = "M-1", tage_her: int = 1, **rest: Any) -> Spielzeile:
    felder: dict[str, Any] = {
        "dfbnet_id": kennung,
        "datum": HEUTE - dt.timedelta(days=tage_her),
        "heim": "SG Gittersee",
        "gast": "SV Fortschritt",
        "ergebnis": "2 : 1",
    }
    return Spielzeile(**{**felder, **rest})


class FalschesGateway:
    """Schreibt mit, was der Dienst getan hätte."""

    def __init__(
        self,
        auftrag: dict[str, Any] | None = None,
        staffeln: list[dict[str, Any]] | None = None,
        pausiert: bool = True,
        offen: int = 0,
    ) -> None:
        self._auftrag = auftrag
        self._staffeln = [STAFFEL] if staffeln is None else staffeln
        self._pausiert = pausiert
        self._offen = offen

        self.fortschritte: list[dict[str, Any]] = []
        #: Abbilder fuers Zusehen: (art, schritt).
        self.ansichten: list[tuple[str, str]] = []
        self.abschluesse: list[tuple[str, str, str]] = []
        self.importe: list[tuple[str, list[dict[str, Any]]]] = []
        #: Was als "nur Karten" eingespielt wurde -- getrennt, damit kein
        #: Test eine Nachlese fuer einen Prueflauf haelt.
        self.nachgetragen: list[tuple[str, list[dict[str, Any]]]] = []
        #: Die Spielkennungen, die das Artefakt schon kennt.
        self.bekannte_spiele: set[str] = set()
        self.meldungen: list[tuple[str, list[dict[str, Any]]]] = []
        self.geaendert: list[tuple[str, dict[str, Any]]] = []
        self.werte: dict[str, Any] = {"pruefzeitraum_tage": 30, "frist_tage": 14}
        self.katalog: list[dict[str, Any]] = []
        self.abgeschaltet: set[str] = set()
        self.regelsaetze: dict[str, dict[str, Any]] = {}
        self.spiele_nach_id: dict[str, dict[str, Any]] | None = {
            "sp1": {
                "id": "sp1",
                "staffel_id": "s1",
                "dfbnet_id": "M-1",
                # Die Spielkennung, nach der die Fallanlage in DFBnet sucht --
                # eine andere Zahl als die Kennung der Trefferliste.
                "spielnummer": "633203004",
                "datum": (HEUTE - dt.timedelta(days=1)).isoformat(),
            }
        }
        self.vorgaenge_nach_id: dict[str, dict[str, Any]] | None = {
            "v1": {
                "id": "v1",
                # Das Spiel steht am Vorgang: Spielnummer und Staffel haengen
                # daran, und auf den Vorgang kopiert waeren sie zweimal da.
                "spiel_id": "sp1",
                "art": "sportgericht",
                "grund": "Feldverweis auf Dauer wegen Tätlichkeit",
                "text": "Der ganze Antrag, viel zu lang für das Formular.",
            }
        }
        self.zugang_geholt = 0
        # Fuer wen gerade gearbeitet wird. Leer: fuer niemand Bestimmten.
        self.konto = ""
        self.zugaenge: list[str] = []
        self.uebernommen_staffeln: list[list[dict[str, Any]]] = []
        # Wie nach der Uebergabe: das Artefakt fuehrt die mitgelieferten
        # Regeln, und der Dienst schreibt sie sich in seinen Ordner.
        self.regeldateien_liste: list[dict[str, Any]] = mitgelieferte_regeldateien()
        # Was der Dienst an Vorlagen angeboten hat, je Aufruf eine Liste.
        self.angebotene_vorlagen: list[list[str]] = []
        # Wie eine Installation, die die Uebergabe hinter sich hat. Sonst
        # bekaeme jeder Test hier neun mitgelieferte Regeln dazu, die er nicht
        # bestellt hat -- und pruefte etwas anderes als das, was dasteht.
        self.vorlagen_schon_geschehen = True
        self.uebernommen: list[str] = []
        self.gemeldet: list[tuple[str, str, str]] = []
        # Was der Dienst als Aktenzeichen zurueckgemeldet hat, je Abschluss
        # eines. Leer heisst: DFBnet hat keines gezeigt.
        self.aktenzeichen: list[str] = []
        self._warteschlange = [
            {
                "id": f"u{i + 1}",
                "aktion": "prueferfreigabe",
                "spiel_id": "sp1",
                "referenz": "sp1",
                "konto": "k1",
            }
            for i in range(offen)
        ]

    # Was der Prueflauf davon braucht:
    def fuer(self, konto: str) -> FuerKonto:
        return FuerKonto(self, konto)

    def offener_auftrag(self) -> dict[str, Any] | None:
        return {"konto": "k1", **self._auftrag} if self._auftrag else None

    def staffeln(self) -> list[dict[str, Any]]:
        return self._staffeln

    def einstellungen(self) -> dict[str, Any]:
        return self.werte

    def zugang(self) -> tuple[str, str]:
        self.zugang_geholt += 1
        self.zugaenge.append(self.konto)
        return f"dfbnet-{self.konto}", "dfbnet-passwort"

    def fortschritt(self, auftrag_id: str, **felder: Any) -> None:
        self.fortschritte.append({"id": auftrag_id, **felder})

    def ansicht(self, auftrag_id: str, art: str, bild: bytes, schritt: str = "") -> None:
        self.ansichten.append((art, schritt))

    def abschluss(self, auftrag_id: str, zustand: str, meldung: str = "") -> None:
        self.abschluesse.append((auftrag_id, zustand, meldung))

    def einspielen(
        self, staffel_id: str, spiele: list[dict[str, Any]], nur_karten: bool = False
    ) -> dict[str, Any]:
        if nur_karten:
            self.nachgetragen.append((staffel_id, spiele))
        else:
            self.importe.append((staffel_id, spiele))
        return {"angelegt": len(spiele), "aktualisiert": 0, "befunde": 0}

    def spielkennungen(self, staffel_id: str) -> list[str]:
        return sorted(self.bekannte_spiele)

    def mannschaften_setzen(
        self, staffel_id: str, mannschaften: list[dict[str, Any]]
    ) -> list[dict[str, Any]]:
        self.meldungen.append((staffel_id, mannschaften))
        return mannschaften

    def staffel_aendern(self, staffel_id: str, felder: dict[str, Any]) -> dict[str, Any]:
        self.geaendert.append((staffel_id, felder))
        return {**STAFFEL, **felder}

    def regelkatalog_setzen(self, regeln: list[dict[str, Any]]) -> list[dict[str, Any]]:
        self.katalog = regeln
        return [{**r, "aktiv": r["schluessel"] not in self.abgeschaltet} for r in regeln]

    def regelsatz(self) -> dict[str, Any]:
        return self.regelsaetze.get(
            self.konto, {"staffelleiter": "", "aus": sorted(self.abgeschaltet), "werte": {}}
        )

    def spiel(self, spiel_id: str) -> dict[str, Any]:
        if self.spiele_nach_id is None:
            raise GatewayFehler("Artefakt weg")
        return self.spiele_nach_id[spiel_id]

    def regeldateien(self) -> list[dict[str, Any]]:
        return self.regeldateien_liste

    def vorlagen_uebergeben(self, vorlagen: list[dict[str, Any]]) -> dict[str, Any]:
        self.angebotene_vorlagen.append([str(v["name"]) for v in vorlagen])
        if self.vorlagen_schon_geschehen:
            return {"uebernommen": [], "uebergangen": [], "schon_geschehen": True}
        schon_da = {str(d["name"]) for d in self.regeldateien_liste}
        neu = [v for v in vorlagen if str(v["name"]) not in schon_da]
        self.regeldateien_liste += [
            {"id": f"v{i}", "name": v["name"], "aktiv": True, "inhalt": v["inhalt"]}
            for i, v in enumerate(neu)
        ]
        self.vorlagen_schon_geschehen = True
        return {
            "uebernommen": [str(v["name"]) for v in neu],
            "uebergangen": sorted(schon_da & {str(v["name"]) for v in vorlagen}),
            "schon_geschehen": False,
        }

    def regeldatei(self, datei_id: str) -> dict[str, Any]:
        return next(d for d in self.regeldateien_liste if str(d["id"]) == datei_id)

    def staffeln_aus_dfbnet(self, staffeln: list[dict[str, Any]]) -> dict[str, Any]:
        self.uebernommen_staffeln.append(staffeln)
        return {"angelegt": len(staffeln), "aktualisiert": 0, "namen": []}

    def vorgang(self, vorgang_id: str) -> dict[str, Any]:
        if self.vorgaenge_nach_id is None:
            raise GatewayFehler("Artefakt weg")
        return self.vorgaenge_nach_id[vorgang_id]

    def uebertragung(self) -> dict[str, Any]:
        return {
            "pausiert": self._pausiert,
            "offen": len(self._warteschlange),
            "fehler": 0,
        }

    def uebertragung_uebernehmen(self) -> dict[str, Any] | None:
        meine = [z for z in self._warteschlange if self.konto in ("", z["konto"])]
        if not meine:
            return None
        naechste = meine[0]
        self._warteschlange.remove(naechste)
        self.uebernommen.append(str(naechste["id"]))
        return naechste

    def uebertragung_abschliessen(
        self, uebertragung_id: str, zustand: str, meldung: str = "", aktenzeichen: str = ""
    ) -> None:
        self.gemeldet.append((uebertragung_id, zustand, meldung))
        self.aktenzeichen.append(aktenzeichen)

    # Hilfen fuer die Tests:
    @property
    def protokoll(self) -> str:
        return " | ".join(str(f.get("zeile", "")) for f in self.fortschritte)

    @property
    def schritte(self) -> str:
        return " | ".join(str(f.get("schritt", "")) for f in self.fortschritte)


class FuerKonto:
    """Dasselbe Gateway, aber fuer ein Konto -- wie `Gateway.fuer`.

    Setzt fuer die Dauer eines Aufrufs, fuer wen gearbeitet wird. Wer am Konto
    vorbei ruft, ruft `FalschesGateway` selbst und steht dann mit leerem Konto
    da -- genau das soll ein Test sehen koennen.
    """

    def __init__(self, gateway: FalschesGateway, konto: str) -> None:
        self._gateway = gateway
        self._konto = konto

    def __getattr__(self, name: str) -> Any:
        def ruf(*args: Any, **kwargs: Any) -> Any:
            vorher, self._gateway.konto = self._gateway.konto, self._konto
            try:
                return getattr(self._gateway, name)(*args, **kwargs)
            finally:
                self._gateway.konto = vorher

        return ruf


def mitgelieferte_regeldateien() -> list[dict[str, Any]]:
    """Die neun Vorlagen, wie sie nach der Uebergabe im Artefakt stehen.

    Frueher legte der Lader sie in den Ordner, und jeder Lauf hatte sie.
    Jetzt fuehrt sie das Artefakt -- ein falsches Gateway ohne sie pruefte
    eine Installation, die es so nicht gibt.
    """
    return [
        {"id": f"v{i}", "name": p.name, "aktiv": True, "inhalt": p.read_text(encoding="utf-8")}
        for i, p in enumerate(sorted(lader.VORLAGEN.glob("*.py")))
    ]


def lauf(gateway: Any, leser: Any = None, darf_schreiben: bool = False) -> Prueflauf:
    return Prueflauf(gateway, leser or DemoLeser(), darf_schreiben=darf_schreiben)


class TestOhneArbeit:
    def test_ohne_auftrag_passiert_nichts(self) -> None:
        gateway = FalschesGateway()

        assert lauf(gateway).runde() is False
        assert gateway.abschluesse == []
        assert gateway.zugang_geholt == 0

    def test_und_die_zugangsdaten_werden_gar_nicht_erst_geholt(self) -> None:
        """Ein Passwort, das nicht geholt wird, kann auch nicht danebengehen."""
        gateway = FalschesGateway()

        lauf(gateway).runde()

        assert gateway.zugang_geholt == 0


class TestRegelkatalog:
    """Was geprüft wird, gehört in die Übersicht — und zwar vollständig.

    Eine Liste, die nur die Regeldateien zeigt und die eingebauten verschweigt,
    beantwortet die Frage falsch, die man ihr stellt.
    """

    def test_der_katalog_wird_gemeldet(self) -> None:
        gateway = FalschesGateway({"id": "a1", "art": "pruflauf", "staffel_id": None})

        lauf(gateway, DemoLeser({"Stadtliga C": [zeile()]})).runde()

        kennungen = {r["schluessel"] for r in gateway.katalog}
        # Eine aus regeln.py und eine aus den Regeldateien.
        assert "confirmation_missing" in kennungen
        assert "spielfuehrer_fehlt" in kennungen

    def test_jede_regel_hat_name_schwere_und_weg(self) -> None:
        gateway = FalschesGateway({"id": "a1", "art": "pruflauf", "staffel_id": None})

        lauf(gateway, DemoLeser({"Stadtliga C": [zeile()]})).runde()

        assert gateway.katalog
        for r in gateway.katalog:
            assert r["name"]
            assert r["schwere"] in ("kritisch", "warnung", "hinweis")
            assert r["weg"] in ("kein", "mahnung", "sportgericht")

    def test_eine_abgeschaltete_regel_meldet_nichts(self, tmp_path: Any, monkeypatch: Any) -> None:
        monkeypatch.setenv("PRUEFDIENST_REGELN", str(tmp_path / "regeln"))
        from homepi_pruefdienst import katalog

        katalog.zuruecksetzen()
        bericht = MatchReport(
            meta=MatchMeta(
                match_id="M-1",
                home_team="SG Gittersee",
                away_team="SV Fortschritt",
                match_date=(HEUTE - dt.timedelta(days=1)).strftime("%d.%m.%Y"),
            ),
            home_squad=TeamSquad(
                team_name="SG Gittersee",
                starting_eleven=[Player(name=f"S{i}", pass_number=f"P{i}") for i in range(11)],
            ),
        )
        leser = DemoLeser({"Stadtliga C": [zeile("M-1")]}, berichte_je_spiel={"M-1": bericht})

        gateway = FalschesGateway({"id": "a1", "art": "pruflauf", "staffel_id": None})
        gateway.abgeschaltet = {"spielfuehrer_fehlt", "confirmation_missing"}

        lauf(gateway, leser).runde()

        _, spiele = gateway.importe[0]
        gefunden = {b["regel"] for b in spiele[0]["befunde"]}
        assert "spielfuehrer_fehlt" not in gefunden
        assert "confirmation_missing" not in gefunden

    def test_und_das_steht_im_protokoll(self) -> None:
        """Eine abgeschaltete Regel ist nicht dasselbe wie eine, die nichts
        gefunden hat."""
        gateway = FalschesGateway({"id": "a1", "art": "pruflauf", "staffel_id": None})
        gateway.abgeschaltet = {"spielfuehrer_fehlt"}

        lauf(gateway, DemoLeser({"Stadtliga C": [zeile()]})).runde()

        zeilen = [str(f.get("zeile", "")) for f in gateway.fortschritte]
        assert any("abgeschaltet" in z for z in zeilen)

    def test_ein_fehler_beim_melden_kippt_den_lauf_nicht(self) -> None:
        """Eine veraltete Übersicht ist ärgerlich. Achtzig ungeprüfte
        Spielberichte sind schlimmer."""

        class Stur(FalschesGateway):
            def regelkatalog_setzen(self, regeln: list[dict[str, Any]]) -> list[dict[str, Any]]:
                raise GatewayFehler("Artefakt weg")

        gateway = Stur({"id": "a1", "art": "pruflauf", "staffel_id": None})

        lauf(gateway, DemoLeser({"Stadtliga C": [zeile()]})).runde()

        assert gateway.abschluesse[0][1] == "fertig"
        assert gateway.importe


class TestAbgleichBeimStart:
    """Die Regeln stehen im Artefakt, bevor jemand einen Prüflauf anfordert.

    Am 30.11.2026 war die Liste "Regeln" auf dem Pi leer: der Dienst lief,
    Anmeldeprobe und Staffeln waren durch -- aber Katalog und Vorlagen meldete
    er nur im Prüflauf, und den gab es noch nicht. Wer seinen Regelsatz
    einstellen will, bevor das erste Schreiben an einen Verein geht, stand
    vor einer leeren Seite.
    """

    def _runde(self, gateway: Any, ordner: Any, prueflauf: Prueflauf | None = None) -> Prueflauf:
        import homepi_pruefdienst.schleife as schleife_modul

        p = prueflauf or lauf(gateway)
        urspruenglich = schleife_modul.regelordner
        schleife_modul.regelordner = lambda: ordner  # type: ignore[assignment]
        try:
            p.runde()
        finally:
            schleife_modul.regelordner = urspruenglich  # type: ignore[assignment]
        return p

    def test_ohne_auftrag_wird_der_katalog_gemeldet(self, tmp_path: Any) -> None:
        gateway = FalschesGateway()

        self._runde(gateway, tmp_path / "regeln")

        kennungen = {r["schluessel"] for r in gateway.katalog}
        assert "confirmation_missing" in kennungen
        assert "spielfuehrer_fehlt" in kennungen

    def test_und_die_vorlagen_werden_angeboten(self, tmp_path: Any) -> None:
        gateway = FalschesGateway()
        gateway.regeldateien_liste = []
        gateway.vorlagen_schon_geschehen = False

        self._runde(gateway, tmp_path / "regeln")

        assert "10_altersklassen.py" in {d["name"] for d in gateway.regeldateien_liste}

    def test_das_zaehlt_nicht_als_arbeit(self, tmp_path: Any) -> None:
        """Sonst wartete der Dienst nach dem Start kürzer, als er soll."""
        import homepi_pruefdienst.schleife as schleife_modul

        gateway = FalschesGateway()
        urspruenglich = schleife_modul.regelordner
        schleife_modul.regelordner = lambda: tmp_path / "regeln"  # type: ignore[assignment]
        try:
            assert lauf(gateway).runde() is False
        finally:
            schleife_modul.regelordner = urspruenglich  # type: ignore[assignment]

    def test_einmal_je_start_und_nicht_jede_runde(self, tmp_path: Any) -> None:
        gateway = FalschesGateway()

        p = self._runde(gateway, tmp_path / "regeln")
        self._runde(gateway, tmp_path / "regeln", p)

        assert len(gateway.angebotene_vorlagen) == 1

    def test_scheitert_er_wird_es_in_der_naechsten_runde_wieder_versucht(
        self, tmp_path: Any
    ) -> None:
        """Ein Gateway, das beim Start des Dienstes noch nicht steht, darf den
        Abgleich nicht bis zum nächsten Neustart verschieben."""

        class ErstWeg(FalschesGateway):
            weg = True

            def regelkatalog_setzen(self, regeln: list[dict[str, Any]]) -> list[dict[str, Any]]:
                if self.weg:
                    raise GatewayFehler("Artefakt weg")
                return super().regelkatalog_setzen(regeln)

        gateway = ErstWeg()
        p = self._runde(gateway, tmp_path / "regeln")
        assert gateway.katalog == []

        gateway.weg = False
        self._runde(gateway, tmp_path / "regeln", p)

        assert gateway.katalog, "der zweite Versuch fehlt"

    def test_ein_fehler_beim_abgleich_haelt_den_auftrag_nicht_auf(self, tmp_path: Any) -> None:
        class Streikt(FalschesGateway):
            def regelkatalog_setzen(self, regeln: list[dict[str, Any]]) -> list[dict[str, Any]]:
                raise GatewayFehler("Artefakt weg")

        gateway = Streikt({"id": "a1", "art": "anmeldeprobe", "konto": "k1"})

        self._runde(gateway, tmp_path / "regeln")

        assert gateway.abschluesse and gateway.abschluesse[-1][1] == "fertig"


class TestRegelsatz:
    """Geprüft wird mit dem Satz dessen, der den Lauf angefordert hat."""

    @staticmethod
    def _bericht(kennung: str) -> MatchReport:
        gestern = (HEUTE - dt.timedelta(days=1)).strftime("%d.%m.%Y")
        return MatchReport(
            meta=MatchMeta(
                match_id=kennung,
                home_team="SG Gittersee",
                away_team="SV Fortschritt",
                match_date=gestern,
                kickoff="15:00",
                end_time="16:45",
                referee_release_at=f"{gestern} 20:00",
            ),
        )

    def _lauf(
        self, regelsaetze: dict[str, dict[str, Any]], klasse: type[FalschesGateway] | None = None
    ) -> FalschesGateway:
        gateway = (klasse or FalschesGateway)({"id": "a1", "art": "pruflauf", "staffel_id": None})
        gateway.regelsaetze = regelsaetze
        leser = DemoLeser(
            {"Stadtliga C": [zeile("M-1")]}, berichte_je_spiel={"M-1": self._bericht("M-1")}
        )
        lauf(gateway, leser).runde()
        return gateway

    @staticmethod
    def _befunde(gateway: FalschesGateway) -> set[str]:
        return {
            str(b["regel"]) for _, spiele in gateway.importe for s in spiele for b in s["befunde"]
        }

    def test_der_schalter_des_anforderers_gilt(self) -> None:
        gateway = self._lauf(
            {"k1": {"staffelleiter": "Erika", "aus": ["release_late"], "werte": {}}}
        )

        assert "release_late" not in self._befunde(gateway)

    def test_der_eines_anderen_nicht(self) -> None:
        gateway = self._lauf(
            {"k2": {"staffelleiter": "Erika", "aus": ["release_late"], "werte": {}}}
        )

        assert "release_late" in self._befunde(gateway)

    def test_und_seine_werte(self) -> None:
        gateway = self._lauf(
            {
                "k1": {
                    "staffelleiter": "Erika",
                    "aus": [],
                    "werte": {"release_late": {"kulanz": 6}},
                }
            }
        )

        assert "release_late" not in self._befunde(gateway)

    def test_das_protokoll_nennt_wessen_satz_galt(self) -> None:
        gateway = self._lauf(
            {"k1": {"staffelleiter": "Erika", "aus": ["release_late"], "werte": {}}}
        )

        zeilen = [str(f.get("zeile", "")) for f in gateway.fortschritte]
        assert "Regelsatz von Erika, 1 Regel(n) abgeschaltet" in zeilen

    def test_ohne_regelsatz_wird_mit_den_vorgaben_geprueft(self) -> None:
        """Und zwar laut: wer eine Kulanz eingestellt hat und trotzdem eine
        Verspätung sieht, soll im Protokoll lesen können, warum."""

        class Stumm(FalschesGateway):
            def regelsatz(self) -> dict[str, Any]:
                raise GatewayFehler("Artefakt weg")

        gateway = self._lauf({}, Stumm)

        assert gateway.abschluesse[0][1] == "fertig"
        assert "release_late" in self._befunde(gateway)
        zeilen = [str(f.get("zeile", "")) for f in gateway.fortschritte]
        assert any("Regelsatz liess sich nicht lesen" in z for z in zeilen)

    def test_dann_gelten_auch_die_schalter_der_vorgabe(self) -> None:
        class Stumm(FalschesGateway):
            def regelsatz(self) -> dict[str, Any]:
                raise GatewayFehler("Artefakt weg")

            def regelkatalog_setzen(self, regeln: list[dict[str, Any]]) -> list[dict[str, Any]]:
                self.abgeschaltet = {"release_late"}
                return super().regelkatalog_setzen(regeln)

        gateway = self._lauf({}, Stumm)

        assert "release_late" not in self._befunde(gateway)


class TestFuerWen:
    """Jeder Auftrag wird mit den Augen und dem Zugang dessen abgearbeitet, der
    ihn angefordert hat."""

    def test_mit_seinem_zugang(self) -> None:
        gateway = FalschesGateway({"id": "a1", "art": "anmeldeprobe", "konto": "k7"})
        leser = DemoLeser()

        lauf(gateway, leser).runde()

        assert gateway.zugaenge == ["k7"]
        assert leser.angemeldet_als == "dfbnet-k7"

    @pytest.mark.parametrize("art", ["pruflauf", "initialisierung", "staffeln", "karten"])
    def test_kein_aufruf_geht_am_konto_vorbei(self, art: str) -> None:
        """Mit leerem Konto sähe der Dienst die Staffeln aller."""
        gesehen: list[tuple[str, str]] = []

        class Merkt(FalschesGateway):
            def __getattribute__(self, name: str) -> Any:
                wert = super().__getattribute__(name)
                if callable(wert) and not name.startswith("_"):
                    gesehen.append((name, super().__getattribute__("konto")))
                return wert

        gateway = Merkt({"id": "a1", "art": art, "konto": "k7"})
        leser = DemoLeser({"Stadtliga C": [zeile()]})
        leser._eigene_staffeln = [{"name": "Stadtliga C"}]

        lauf(gateway, leser).runde()

        vorbei = {name for name, konto in gesehen if konto != "k7"}
        # Als er selbst darf er nur nachsehen -- und beim Start Katalog und
        # Regeldateien abgleichen. Die gehoeren niemandem: das Artefakt fragt
        # dort nach keinem Konto (`TestAbgleichBeimStart`).
        assert vorbei <= {
            "fuer",
            "offener_auftrag",
            "uebertragung",
            "regelkatalog_setzen",
            "regeldateien",
            "regeldatei",
            "vorlagen_uebergeben",
        }

    def test_danach_ist_er_wieder_fuer_alle_da(self) -> None:
        gateway = FalschesGateway({"id": "a1", "art": "anmeldeprobe", "konto": "k7"})
        dienst_lauf = lauf(gateway, DemoLeser())

        dienst_lauf.runde()
        dienst_lauf.runde()

        assert gateway.zugaenge == ["k7", "k7"]
        assert gateway.konto == ""

    def test_ohne_anforderer_wird_nicht_gearbeitet(self) -> None:
        gateway = FalschesGateway({"id": "a1", "art": "pruflauf", "konto": None})

        lauf(gateway).runde()

        assert gateway.zugang_geholt == 0
        assert gateway.abschluesse[0][1] == "gescheitert"
        assert "wer ihn angefordert hat" in gateway.abschluesse[0][2]


class TestAnmeldeprobe:
    """Der kuerzeste Auftrag von allen: anmelden und sonst nichts.

    Ein eigener und kein Nebenprodukt des Staffelholens: ein falsches Passwort
    soll als falsches Passwort dastehen und nicht als "Staffeln liessen sich
    nicht holen". Wer das zusammenlegt, laesst den Staffelleiter raten, woran
    es lag -- und genau dafuer ist die Einrichtung da.
    """

    def test_sie_meldet_sich_an_und_ist_fertig(self) -> None:
        gateway = FalschesGateway({"id": "a1", "art": "anmeldeprobe"})

        lauf(gateway).runde()

        assert gateway.abschluesse == [("a1", "fertig", "Die Anmeldung bei DFBnet hat geklappt")]
        assert gateway.zugang_geholt == 1

    def test_sie_liest_nichts(self) -> None:
        """Keine Staffel, kein Spiel, kein Einspielen. Eine Probe, die
        nebenbei Daten aendert, ist keine Probe."""
        gateway = FalschesGateway({"id": "a1", "art": "anmeldeprobe"})

        lauf(gateway).runde()

        assert gateway.importe == []
        assert gateway.uebernommen_staffeln == []

    def test_ein_falsches_passwort_steht_am_auftrag(self) -> None:
        """Nicht nur im Protokoll des Containers: dort sucht niemand, und die
        Oberflaeche zeigte sonst eine Anzeige, die stehenbleibt."""

        class Weigert(DemoLeser):
            def anmelden(self, benutzer: str, passwort: str) -> None:
                raise RuntimeError("DFBnet hat die Anmeldung abgelehnt")

        gateway = FalschesGateway({"id": "a1", "art": "anmeldeprobe"})
        lauf(gateway, Weigert()).runde()

        _, zustand, meldung = gateway.abschluesse[0]
        assert zustand == "gescheitert"
        assert "abgelehnt" in meldung


class TestFallprobe:
    """Denselben Weg gehen und nicht speichern.

    Ein Aktenzeichen ist dauerhaft: wer die Fallanlage ausprobieren will, legt
    sonst ein Verfahren gegen eine benannte Person an. Die Probe geht bis vor
    das Speichern und sagt, ob alles gepasst hat.
    """

    def test_sie_fuellt_dieselben_angaben(self) -> None:
        """Eine Probe mit anderen Angaben pruefte eine andere Sache."""
        gateway = FalschesGateway({"id": "a1", "art": "fallprobe", "referenz": "v1"})
        leser = DemoLeser()

        lauf(gateway, leser).runde()

        assert len(leser.faelle) == 1
        anlage = leser.faelle[0]
        assert anlage.spielkennung == "633203004"
        assert anlage.gericht.startswith("Sportgericht")
        assert anlage.tatbestand == "Feldverweis auf Dauer wegen Tätlichkeit"

    def test_sie_legt_nichts_an(self) -> None:
        gateway = FalschesGateway({"id": "a1", "art": "fallprobe", "referenz": "v1"})
        leser = DemoLeser()

        lauf(gateway, leser).runde()

        assert leser.trockenlaeufe == [True]
        assert gateway.abschluesse[0][1] == "fertig"
        assert "Trockenlauf" in gateway.abschluesse[0][2]

    def test_ohne_vorgang_wird_nichts_geprobt(self) -> None:
        gateway = FalschesGateway({"id": "a1", "art": "fallprobe", "referenz": ""})
        leser = DemoLeser()

        lauf(gateway, leser).runde()

        assert leser.faelle == []
        assert gateway.abschluesse[0][1] == "gescheitert"

    def test_sie_braucht_keine_freigabe_der_uebertragung(self) -> None:
        """Die beiden Schalter huetten das Eintragen. Eine Probe traegt nichts
        ein -- sie an ihnen haengen zu lassen, hiesse: wer sie am dringendsten
        braucht, kommt nicht an sie heran."""
        gateway = FalschesGateway({"id": "a1", "art": "fallprobe", "referenz": "v1"}, pausiert=True)
        leser = DemoLeser()

        lauf(gateway, leser, darf_schreiben=False).runde()

        assert leser.trockenlaeufe == [True]
        assert gateway.abschluesse[0][1] == "fertig"


class TestVorlagen:
    """Die mitgelieferten Regeln gehoeren ins Artefakt, nicht nur in den Ordner.

    Vorher lagen die neun Pruefungen allein im Band am Dienst: die Oberflaeche
    zeigte "Keine eigenen Regeldateien", obwohl neun liefen -- und zu
    bearbeiten gab es nichts. Genau das hat der Staffelleiter gemeldet.
    """

    def _lauf(self, gateway: Any, ordner: Any) -> None:
        """Wie beim Spiegeln: `regelordner` wird in der Schleife nachgeschlagen,
        also muss der Tausch dort stattfinden und nicht nur in der Umgebung."""
        import homepi_pruefdienst.schleife as schleife_modul

        urspruenglich = schleife_modul.regelordner
        schleife_modul.regelordner = lambda: ordner  # type: ignore[assignment]
        try:
            lauf(gateway, DemoLeser()).runde()
        finally:
            schleife_modul.regelordner = urspruenglich  # type: ignore[assignment]

    def test_der_dienst_bietet_sie_an(self, tmp_path: Any, monkeypatch: Any) -> None:
        monkeypatch.setenv("PRUEFDIENST_REGELN", str(tmp_path / "regeln"))
        gateway = FalschesGateway({"id": "a1", "art": "pruflauf"})
        gateway.regeldateien_liste = []
        gateway.vorlagen_schon_geschehen = False

        lauf(gateway).runde()

        assert gateway.angebotene_vorlagen, "es wurde nichts angeboten"
        angeboten = gateway.angebotene_vorlagen[0]
        assert "10_altersklassen.py" in angeboten
        assert len(angeboten) >= 9

    def test_was_das_artefakt_nimmt_landet_im_ordner(self, tmp_path: Any, monkeypatch: Any) -> None:
        """Erst herueber, dann zurueck: das Artefakt ist die Wahrheit, der
        Ordner die Kopie -- auch bei den mitgelieferten."""
        ordner = tmp_path / "regeln"
        monkeypatch.setenv("PRUEFDIENST_REGELN", str(ordner))
        gateway = FalschesGateway({"id": "a1", "art": "pruflauf"})
        gateway.regeldateien_liste = []
        gateway.vorlagen_schon_geschehen = False

        self._lauf(gateway, ordner)

        assert (ordner / "10_altersklassen.py").is_file()

    def test_angeboten_wird_nur_einmal(self, tmp_path: Any, monkeypatch: Any) -> None:
        """Das Artefakt entscheidet, und es sagt es auch: nach der Uebergabe
        kommt "schon geschehen" zurueck. Wer eine Regel loescht, soll sie los
        sein."""
        ordner = tmp_path / "regeln"
        monkeypatch.setenv("PRUEFDIENST_REGELN", str(ordner))
        gateway = FalschesGateway({"id": "a1", "art": "pruflauf"})
        # Die Uebergabe ist geschehen, und der Staffelleiter hat alle geloescht.
        gateway.regeldateien_liste = []

        self._lauf(gateway, ordner)

        assert gateway.angebotene_vorlagen, "angeboten wird trotzdem -- es entscheidet das Artefakt"
        assert gateway.regeldateien_liste == []
        assert not (ordner / "10_altersklassen.py").exists()

    def test_ein_fehler_beim_anbieten_kippt_den_lauf_nicht(
        self, tmp_path: Any, monkeypatch: Any
    ) -> None:
        """Die Vorlagen sind eine Bequemlichkeit, der Prueflauf die Arbeit.
        Ein Artefakt, das die Uebergabe abweist, darf ihn nicht umreissen --
        aber es muss im Protokoll stehen."""
        ordner = tmp_path / "regeln"
        monkeypatch.setenv("PRUEFDIENST_REGELN", str(ordner))

        class Streikt(FalschesGateway):
            def vorlagen_uebergeben(self, vorlagen: list[dict[str, Any]]) -> dict[str, Any]:
                raise GatewayFehler("Artefakt weg")

        gateway = Streikt({"id": "a1", "art": "pruflauf"})
        self._lauf(gateway, ordner)

        assert gateway.abschluesse and gateway.abschluesse[-1][1] == "fertig"
        assert "ließen sich nicht übergeben" in gateway.protokoll


class TestZusehen:
    """Der Schalter aus den Einstellungen: beim Prüfen zusehen.

    Er wird **vor jedem Anmelden** gelesen und nicht beim Start des Dienstes:
    wer ihn umlegt, will den nächsten Lauf sehen und nicht den übernächsten.
    """

    def test_aus_heisst_unsichtbar(self) -> None:
        gateway = FalschesGateway({"id": "a1", "art": "pruflauf", "staffel_id": None})
        leser = DemoLeser({"Stadtliga C": [zeile()]})

        lauf(gateway, leser).runde()

        assert leser.sichtbar is False

    def test_an_heisst_sichtbar(self) -> None:
        gateway = FalschesGateway({"id": "a1", "art": "pruflauf", "staffel_id": None})
        gateway.werte = {**gateway.werte, "browser_sichtbar": True}
        leser = DemoLeser({"Stadtliga C": [zeile()]})

        lauf(gateway, leser).runde()

        assert leser.sichtbar is True

    def test_und_es_steht_im_protokoll(self) -> None:
        """Sonst rätselt jemand, warum plötzlich ein Fenster aufgeht."""
        gateway = FalschesGateway({"id": "a1", "art": "pruflauf", "staffel_id": None})
        gateway.werte = {**gateway.werte, "browser_sichtbar": True}

        lauf(gateway, DemoLeser({"Stadtliga C": [zeile()]})).runde()

        zeilen = [str(f.get("zeile", "")) for f in gateway.fortschritte]
        assert any("sichtbar" in z for z in zeilen)


class FotografierenderLeser(DemoLeser):
    """Ein Demo-Leser mit Seite: er liefert ein Abbild, das sich zaehlen laesst."""

    def abbild(self) -> bytes:
        return b"jpeg"


class TestLaufendZusehen:
    """Am 03.12.2026 auf dem Pi: "Was der Pruefdienst gerade sieht" zeigte
    den ganzen Lauf lang die Startseite nach der Anmeldung. Abgelegt wurde
    ein Abbild nur beim Anmelden und an zwei, drei Stellen der Suche - beim
    Lesen der Berichte, also fast die ganze Zeit, nie."""

    def _lauf(self, takt: float) -> FalschesGateway:
        gateway = FalschesGateway({"id": "a1", "art": "pruflauf", "staffel_id": None})
        gateway.werte = {**gateway.werte, "browser_sichtbar": True}
        leser = FotografierenderLeser({"Stadtliga C": [zeile("M-1"), zeile("M-2")]})
        pruefung = lauf(gateway, leser)
        pruefung.vorschau_takt_s = takt
        pruefung.runde()
        return gateway

    def test_mit_jedem_schritt_kommt_ein_neues_bild(self) -> None:
        gateway = self._lauf(takt=0)

        aktuelle = [schritt for art, schritt in gateway.ansichten if art == "aktuell"]
        # Mehr als das eine Bild nach der Anmeldung - und zwar eines je
        # gemeldetem Schritt.
        assert len(aktuelle) > 2
        assert len(aktuelle) >= len(gateway.fortschritte) - 1

    def test_aber_nicht_oefter_als_der_takt(self) -> None:
        """Ein Bild kostet ~85 KiB. Alle paar Millisekunden eines waere eine
        Leitung voller Bilder, die niemand sieht."""

        def zahl(gateway: FalschesGateway) -> int:
            return sum(1 for art, _ in gateway.ansichten if art == "aktuell")

        langsam = zahl(self._lauf(takt=3600))
        schnell = zahl(self._lauf(takt=0))

        # Mit langem Takt bleiben nur die festen Stellen (Anmelden, Suche).
        assert langsam < schnell
        assert langsam <= 3

    def test_ohne_zusehen_kein_bild(self) -> None:
        gateway = FalschesGateway({"id": "a1", "art": "pruflauf", "staffel_id": None})
        pruefung = lauf(gateway, FotografierenderLeser({"Stadtliga C": [zeile()]}))
        pruefung.vorschau_takt_s = 0

        pruefung.runde()

        assert gateway.ansichten == []


class TestPrueflauf:
    def test_der_ganze_weg(self) -> None:
        gateway = FalschesGateway({"id": "a1", "art": "pruflauf", "staffel_id": None})
        leser = DemoLeser({"Stadtliga C": [zeile("M-1"), zeile("M-2")]})

        assert lauf(gateway, leser).runde() is True

        assert leser.angemeldet_als == "dfbnet-k1"
        assert gateway.importe == [
            (
                "s1",
                [
                    {
                        "dfbnet_id": "M-1",
                        "datum": (HEUTE - dt.timedelta(days=1)).isoformat(),
                        "heim": "SG Gittersee",
                        "gast": "SV Fortschritt",
                        "ergebnis": "2 : 1",
                        "karten": [],
                        "wettbewerb": "",
                        "befunde": UNGELESEN,
                    },
                    {
                        "dfbnet_id": "M-2",
                        "datum": (HEUTE - dt.timedelta(days=1)).isoformat(),
                        "heim": "SG Gittersee",
                        "gast": "SV Fortschritt",
                        "ergebnis": "2 : 1",
                        "karten": [],
                        "wettbewerb": "",
                        "befunde": UNGELESEN,
                    },
                ],
            )
        ]
        assert gateway.abschluesse == [("a1", "fertig", "")]

    def test_der_browser_wird_auch_danach_geschlossen(self) -> None:
        """Ein Chromium, das stehenbleibt, frisst auf dem Pi ein halbes
        Gigabyte - und beim naechsten Lauf noch eins."""
        gateway = FalschesGateway({"id": "a1", "art": "pruflauf", "staffel_id": None})
        leser = DemoLeser({"Stadtliga C": [zeile()]})

        lauf(gateway, leser).runde()

        assert leser.geschlossen

    def test_der_zeitraum_kommt_aus_den_einstellungen(self) -> None:
        gateway = FalschesGateway({"id": "a1", "art": "pruflauf", "staffel_id": None})
        # 40 Tage her: ausserhalb der eingestellten 30.
        leser = DemoLeser({"Stadtliga C": [zeile("M-1", tage_her=40)]})

        lauf(gateway, leser).runde()

        assert gateway.importe == []
        assert "nichts im Zeitraum" in gateway.protokoll

    def test_nur_die_gewaehlte_staffel(self) -> None:
        zweite = {**STAFFEL, "id": "s2", "name": "Stadtliga D"}
        gateway = FalschesGateway(
            {"id": "a1", "art": "pruflauf", "staffel_id": "s2"}, staffeln=[STAFFEL, zweite]
        )
        leser = DemoLeser({"Stadtliga C": [zeile("M-1")], "Stadtliga D": [zeile("M-2")]})

        lauf(gateway, leser).runde()

        assert [staffel for staffel, _ in gateway.importe] == ["s2"]

    def test_ohne_staffel_alle_aktiven(self) -> None:
        still = {**STAFFEL, "id": "s2", "name": "Stadtliga D", "aktiv": False}
        gateway = FalschesGateway(
            {"id": "a1", "art": "pruflauf", "staffel_id": None}, staffeln=[STAFFEL, still]
        )
        leser = DemoLeser({"Stadtliga C": [zeile("M-1")], "Stadtliga D": [zeile("M-2")]})

        lauf(gateway, leser).runde()

        assert [staffel for staffel, _ in gateway.importe] == ["s1"]

    def test_ohne_aktive_staffel_ist_er_gleich_fertig(self) -> None:
        """Wer keine aktive Staffel hat, hat nichts zu pruefen - das ist kein
        Fehler, und ein Browser muss dafuer nicht starten."""
        gateway = FalschesGateway({"id": "a1", "art": "pruflauf", "staffel_id": None}, staffeln=[])
        leser = DemoLeser()

        lauf(gateway, leser).runde()

        assert gateway.abschluesse[0][1] == "fertig"
        assert leser.angemeldet_als == ""
        assert gateway.zugang_geholt == 0

    def test_und_sagt_in_der_liste_warum(self) -> None:
        """Ein Lauf, der "fertig, 0 geprueft" meldet, sieht aus wie einer, der
        nichts gefunden hat. Genau das war die verwirrende Auskunft."""
        gateway = FalschesGateway({"id": "a1", "art": "pruflauf", "staffel_id": None}, staffeln=[])

        lauf(gateway).runde()

        _, _, meldung = gateway.abschluesse[0]
        assert "Keine aktive Staffel" in meldung
        assert "Staffeln" in meldung

    def test_unbrauchbare_zeilen_werden_gemeldet_und_nicht_verschwiegen(self) -> None:
        gateway = FalschesGateway({"id": "a1", "art": "pruflauf", "staffel_id": None})
        leser = DemoLeser({"Stadtliga C": [zeile("M-1"), zeile("M-2", heim="", gast="")]})

        lauf(gateway, leser).runde()

        assert "1 Zeile(n) ohne Datum übersprungen" in gateway.protokoll
        assert len(gateway.importe[0][1]) == 1

    def test_der_fortschritt_wird_mitgeschrieben(self) -> None:
        gateway = FalschesGateway({"id": "a1", "art": "pruflauf", "staffel_id": None})
        leser = DemoLeser({"Stadtliga C": [zeile()]})

        lauf(gateway, leser).runde()

        assert "Melde mich bei DFBnet an" in gateway.schritte
        assert "Lese Stadtliga C" in gateway.schritte
        assert "Angemeldet als dfbnet-k1" in gateway.protokoll

    def test_das_passwort_steht_in_keiner_meldung(self) -> None:
        """Was im Protokoll steht, liest irgendwann jemand vor."""
        gateway = FalschesGateway({"id": "a1", "art": "pruflauf", "staffel_id": None})

        lauf(gateway, DemoLeser({"Stadtliga C": [zeile()]})).runde()

        assert "dfbnet-passwort" not in str(gateway.fortschritte)


class TestWennEsSchiefgeht:
    def test_der_fehler_landet_am_auftrag(self) -> None:
        """Sonst sieht der Staffelleiter eine Anzeige, die stehenbleibt, und
        weiss nicht, warum."""

        class KaputterLeser(DemoLeser):
            def anmelden(self, benutzer: str, passwort: str) -> None:
                raise RuntimeError("DFBnet antwortet nicht")

        gateway = FalschesGateway({"id": "a1", "art": "pruflauf", "staffel_id": None})

        lauf(gateway, KaputterLeser()).runde()

        assert gateway.abschluesse == [("a1", "gescheitert", "DFBnet antwortet nicht")]

    def test_und_der_browser_wird_trotzdem_geschlossen(self) -> None:
        class KaputterLeser(DemoLeser):
            def spiele(
                self, staffel: Staffelkennung, von: dt.date, bis: dt.date
            ) -> list[Spielzeile]:
                raise RuntimeError("Seite hat sich geaendert")

        gateway = FalschesGateway({"id": "a1", "art": "pruflauf", "staffel_id": None})
        leser = KaputterLeser()

        lauf(gateway, leser).runde()

        assert leser.geschlossen

    def test_ein_stummes_gateway_laesst_den_auftrag_offen(self) -> None:
        """Dann findet ihn der naechste Start wieder - besser als ein Auftrag,
        der als fertig gilt, ohne es zu sein."""

        class StummesGateway(FalschesGateway):
            def abschluss(self, auftrag_id: str, zustand: str, meldung: str = "") -> None:
                raise GatewayFehler("weg")

        class KaputterLeser(DemoLeser):
            def anmelden(self, benutzer: str, passwort: str) -> None:
                raise RuntimeError("kaputt")

        gateway = StummesGateway({"id": "a1", "art": "pruflauf", "staffel_id": None})

        lauf(gateway, KaputterLeser()).runde()

        assert gateway.abschluesse == []


class TestInitialisierung:
    def test_sie_setzt_die_meldung(self) -> None:
        gateway = FalschesGateway({"id": "a1", "art": "initialisierung", "staffel_id": None})
        leser = DemoLeser(mannschaften_je_staffel={"Stadtliga C": [{"name": "SV Loschwitz"}]})

        lauf(gateway, leser).runde()

        assert gateway.meldungen == [("s1", [{"name": "SV Loschwitz"}])]
        assert gateway.abschluesse == [("a1", "fertig", "1 Mannschaften übernommen")]

    def test_die_spieltage_kommen_mit(self) -> None:
        """Sie stehen in der Meisterschaftsliste, an der die Initialisierung
        ohnehin vorbeikommt. Ohne sie meldet `spieltage_unbekannt` bei jedem
        einzelnen Spiel."""
        gateway = FalschesGateway({"id": "a1", "art": "initialisierung", "staffel_id": None})
        leser = DemoLeser(mannschaften_je_staffel={"Stadtliga C": [{"name": "SV Loschwitz"}]})
        leser.spieltage = 26

        lauf(gateway, leser).runde()

        assert gateway.geaendert == [("s1", {"spieltage": 26})]

    def test_ohne_zahl_wird_nichts_geaendert(self) -> None:
        """0 heisst *nicht bekannt*. Sie zu schreiben hiesse, eine von Hand
        eingetragene Zahl wegzuwerfen."""
        gateway = FalschesGateway({"id": "a1", "art": "initialisierung", "staffel_id": None})
        leser = DemoLeser(mannschaften_je_staffel={"Stadtliga C": [{"name": "SV Loschwitz"}]})

        lauf(gateway, leser).runde()

        assert gateway.geaendert == []

    def test_dieselbe_zahl_wird_nicht_noch_einmal_geschrieben(self) -> None:
        gateway = FalschesGateway({"id": "a1", "art": "initialisierung", "staffel_id": None})
        gateway._staffeln = [{**STAFFEL, "spieltage": 26}]
        leser = DemoLeser(mannschaften_je_staffel={"Stadtliga C": [{"name": "SV Loschwitz"}]})
        leser.spieltage = 26

        lauf(gateway, leser).runde()

        assert gateway.geaendert == []

    def test_eine_leere_meldung_ueberschreibt_nichts(self) -> None:
        """Sonst waere ein Leser, der die Meldung nicht holen kann, ein Leser,
        der jede Handkorrektur wegwirft."""
        gateway = FalschesGateway({"id": "a1", "art": "initialisierung", "staffel_id": None})

        lauf(gateway, DemoLeser()).runde()

        assert gateway.meldungen == []
        assert gateway.abschluesse == [("a1", "fertig", "Es kam keine Meldung — nichts geändert")]


class TestUebertragung:
    def test_ohne_vorgemerktes_passiert_nichts(self) -> None:
        gateway = FalschesGateway(pausiert=False, offen=0)

        assert lauf(gateway, darf_schreiben=True).runde() is False

    @pytest.mark.parametrize(
        ("pausiert", "darf_schreiben"),
        [(True, True), (False, False), (True, False)],
    )
    def test_es_geht_nichts_hinaus_ohne_beide_schalter(
        self, pausiert: bool, darf_schreiben: bool
    ) -> None:
        """Eine Pruferfreigabe ist eine Handlung, die ein Verein sieht."""
        gateway = FalschesGateway(pausiert=pausiert, offen=3)

        ergebnis = lauf(gateway, darf_schreiben=darf_schreiben).runde()

        assert ergebnis is False

    def test_die_freigabe_wird_eingetragen(self) -> None:
        """Hier verlässt die Software das eigene Netz — und nur hier."""
        gateway = FalschesGateway(pausiert=False, offen=1)
        leser = DemoLeser({"Stadtliga C": [zeile("M-1")]})

        lauf(gateway, leser, darf_schreiben=True).runde()

        assert leser.freigegeben == ["M-1"]
        assert gateway.gemeldet[0][1] == "fertig"

    def test_davor_meldet_er_sich_mit_dem_richtigen_zugang_an(self) -> None:
        gateway = FalschesGateway(pausiert=False, offen=2)
        leser = DemoLeser({"Stadtliga C": [zeile("M-1")]})

        lauf(gateway, leser, darf_schreiben=True).runde()

        # Einmal fuer beide Zeilen, und danach ist der Browser zu.
        assert gateway.zugaenge == ["k1"]
        assert leser.angemeldet_als == "dfbnet-k1"
        assert leser.geschlossen

    def test_je_konto_einmal_und_nicht_je_zeile(self) -> None:
        gateway = FalschesGateway(pausiert=False, offen=4)
        for z, konto in zip(gateway._warteschlange, ["k1", "k2", "k1", "k2"], strict=True):
            z["konto"] = konto
        leser = DemoLeser({"Stadtliga C": [zeile("M-1")]})

        lauf(gateway, leser, darf_schreiben=True).runde()

        assert gateway.zugaenge == ["k1", "k2"]
        assert gateway.uebernommen == ["u1", "u3", "u2", "u4"]
        assert [m[1] for m in gateway.gemeldet] == ["fertig"] * 4

    def test_scheitert_die_anmeldung_wird_sie_nicht_wiederholt(self) -> None:
        """Nach ein paar falschen Passwörtern sperrt DFBnet das Konto."""
        versuche: list[str] = []

        class Verweigert(DemoLeser):
            def anmelden(self, benutzer: str, passwort: str) -> None:
                versuche.append(benutzer)
                if benutzer == "dfbnet-k1":
                    raise RuntimeError("Passwort falsch\nCall log: fill('geheim')")

        gateway = FalschesGateway(pausiert=False, offen=3)
        gateway._warteschlange[2]["konto"] = "k2"

        lauf(gateway, Verweigert({"Stadtliga C": [zeile("M-1")]}), darf_schreiben=True).runde()

        assert versuche == ["dfbnet-k1", "dfbnet-k2"]
        assert [m[1] for m in gateway.gemeldet] == ["fehler", "fehler", "fertig"]
        assert "Passwort falsch" in gateway.gemeldet[0][2]
        # Playwright schreibt mit, was es eingetippt hat.
        assert "geheim" not in gateway.gemeldet[0][2]

    def test_ein_fehler_haelt_die_anderen_nicht_auf(self) -> None:
        class Stolpert(DemoLeser):
            def spiele(self, *_: Any) -> list[Spielzeile]:
                raise dienst.StaffelNichtGefunden("Die Staffel gibt es in DFBnet nicht")

        gateway = FalschesGateway(pausiert=False, offen=2)

        lauf(gateway, Stolpert(), darf_schreiben=True).runde()

        assert [m[1] for m in gateway.gemeldet] == ["fehler", "fehler"]
        assert "gibt es in DFBnet nicht" in gateway.gemeldet[0][2]

    def test_ohne_den_bericht_in_der_trefferliste_passiert_nichts(self) -> None:
        """Der Bericht wird über den Verweis in der Liste geöffnet. Steht er
        nicht drin, ist die Freigabe nicht erledigt — und sagt das."""
        gateway = FalschesGateway(pausiert=False, offen=1)
        leser = DemoLeser({"Stadtliga C": []})

        lauf(gateway, leser, darf_schreiben=True).runde()

        assert leser.freigegeben == []
        zustand, meldung = gateway.gemeldet[0][1], gateway.gemeldet[0][2]
        assert zustand == "fehler"
        assert "Trefferliste" in meldung

    def test_eine_unbekannte_aktion_wird_nicht_stillschweigend_erledigt(self) -> None:
        """Eine Zeile auf "fertig" zu setzen, ohne dass etwas passiert ist,
        wäre die schlimmste aller Auskünfte.

        Das Beispiel war einmal die Fallanlage. Die gibt es inzwischen; die
        Aussage gilt für jede Aktion, die ein älteres Artefakt einreiht und
        dieser Dienst noch nicht kennt.
        """
        gateway = FalschesGateway(pausiert=False, offen=1)
        gateway._warteschlange[0]["aktion"] = "briefkasten_leeren"

        lauf(gateway, DemoLeser(), darf_schreiben=True).runde()

        assert gateway.gemeldet[0][1] == "fehler"
        assert "portiert" in gateway.gemeldet[0][2]

    def test_ohne_spiel_im_artefakt_ebenso(self) -> None:
        gateway = FalschesGateway(pausiert=False, offen=1)
        gateway.spiele_nach_id = None

        lauf(gateway, DemoLeser(), darf_schreiben=True).runde()

        assert gateway.gemeldet[0][1] == "fehler"

    def test_mit_den_beispieldaten_wird_es_simuliert(self) -> None:
        """Und das steht an jeder Zeile: nur so lässt sich der Weg bis zum
        Freigeben durchklicken, ohne einen Verband anzufassen."""
        gateway = FalschesGateway(pausiert=False, offen=2)

        lauf(gateway, BeispielLeser(), darf_schreiben=True).runde()

        assert [m[1] for m in gateway.gemeldet] == ["fertig", "fertig"]
        assert all("Simuliert" in m[2] for m in gateway.gemeldet)


class TestStaffelNichtGefunden:
    """Der teuerste stille Ausfall: eine Staffel, die niemand geprueft hat.

    In der alten Anwendung war das der Fall "Ue35 1. Stadtklasse wird nicht
    geprueft" -- das Feld liess sich nicht setzen, der Lauf lief weiter und
    meldete "keine Spiele". Eine ganze Staffel war eine Saison lang ungeprueft.
    """

    def kaputt(self) -> DemoLeser:
        class Unauffindbar(DemoLeser):
            def spiele(
                self, staffel: Staffelkennung, von: dt.date, bis: dt.date
            ) -> list[Spielzeile]:
                raise dienst.StaffelNichtGefunden("Angeboten: 1.Kreisklasse, 2.Kreisklasse")

            def mannschaften(
                self, staffel: Staffelkennung, verband: str = ""
            ) -> list[dict[str, object]]:
                raise dienst.StaffelNichtGefunden("steht nicht in der Liste")

        return Unauffindbar()

    def test_der_prueflauf_meldet_sie_und_gilt_nicht_als_fertig(self) -> None:
        gateway = FalschesGateway({"id": "a1", "art": "pruflauf", "staffel_id": None})

        lauf(gateway, self.kaputt()).runde()

        zustand, meldung = gateway.abschluesse[0][1], gateway.abschluesse[0][2]
        assert zustand == "gescheitert"
        assert "Stadtliga C" in meldung

    def test_der_grund_steht_im_protokoll(self) -> None:
        """Mit den Optionen, die DFBnet angeboten hat -- sonst ist die naechste
        Frage 'warum' und die Antwort ein Screenshot."""
        gateway = FalschesGateway({"id": "a1", "art": "pruflauf", "staffel_id": None})

        lauf(gateway, self.kaputt()).runde()

        zeilen = [f.get("zeile", "") for f in gateway.fortschritte]
        assert any("Angeboten" in str(z) for z in zeilen)

    def test_nichts_wird_eingespielt(self) -> None:
        """Eine Suche ohne Filter liefert alles, was das Konto sieht."""
        gateway = FalschesGateway({"id": "a1", "art": "pruflauf", "staffel_id": None})

        lauf(gateway, self.kaputt()).runde()

        assert gateway.importe == []

    def test_die_initialisierung_ebenso(self) -> None:
        gateway = FalschesGateway({"id": "a1", "art": "initialisierung", "staffel_id": None})

        lauf(gateway, self.kaputt()).runde()

        assert gateway.abschluesse[0][1] == "gescheitert"
        assert gateway.meldungen == []


class TestDemoLeser:
    def test_er_merkt_sich_das_passwort_nicht(self) -> None:
        leser = DemoLeser()

        leser.anmelden("wer", "geheim")

        assert "geheim" not in str(vars(leser))

    def test_er_filtert_nach_zeitraum(self) -> None:
        leser = DemoLeser({"A": [zeile("M-1", tage_her=1), zeile("M-2", tage_her=40)]})

        gefunden = leser.spiele(kennung("A"), HEUTE - dt.timedelta(days=30), HEUTE)

        assert [z.dfbnet_id for z in gefunden] == ["M-1"]

    def test_eine_unbekannte_staffel_gibt_nichts(self) -> None:
        assert DemoLeser().spiele(kennung("gibt es nicht"), HEUTE, HEUTE) == []


class TestBeispielLeser:
    """Der Leser, mit dem sich der ganze Weg durchklicken laesst."""

    def test_er_erfindet_spiele_zu_jeder_staffel(self) -> None:
        gefunden = BeispielLeser().spiele(
            kennung("Egal wie sie heisst"), HEUTE - dt.timedelta(days=30), HEUTE
        )

        assert len(gefunden) == BeispielLeser.SPIELTAGE
        assert all(z.brauchbar for z in gefunden)

    def test_und_sagt_an_jeder_kennung_dass_es_eine_attrappe_ist(self) -> None:
        """Wer das in der Oberflaeche sieht, weiss, dass niemand bei DFBnet
        war."""
        gefunden = BeispielLeser().spiele(kennung("A"), HEUTE - dt.timedelta(days=30), HEUTE)

        assert all(z.dfbnet_id.startswith("DEMO-") for z in gefunden)

    def test_die_spiele_liegen_im_zeitraum(self) -> None:
        von, bis = HEUTE - dt.timedelta(days=30), HEUTE

        gefunden = BeispielLeser().spiele(kennung("A"), von, bis)

        assert all(z.datum is not None and von <= z.datum <= bis for z in gefunden)

    def test_ein_enger_zeitraum_liefert_weniger(self) -> None:
        assert len(BeispielLeser().spiele(kennung("A"), HEUTE - dt.timedelta(days=3), HEUTE)) == 1

    def test_befunde_gibt_es_nur_am_ersten_spiel(self) -> None:
        """An jedem Spiel waere die Warteschlange voller Arbeit, die es nicht
        gibt - und "geprueft und sauber" nicht mehr von "geprueft und
        auffaellig" zu unterscheiden."""
        leser = BeispielLeser()
        spiele = leser.spiele(kennung("A"), HEUTE - dt.timedelta(days=30), HEUTE)

        assert len([z for z in spiele if leser.befunde_zu(z)]) == 1

    def test_jeder_befund_traegt_den_hinweis(self) -> None:
        leser = BeispielLeser()
        erstes = leser.spiele(kennung("A"), HEUTE - dt.timedelta(days=30), HEUTE)[0]

        befunde = leser.befunde_zu(erstes)

        assert befunde
        assert all("Beispieldaten" in str(b["text"]) for b in befunde)

    def test_die_mannschaften_enthalten_eine_spielgemeinschaft(self) -> None:
        """Sonst zeigt die Oberflaeche nie, wozu "pruefen" da ist."""
        assert any(m["ist_sg"] for m in BeispielLeser().mannschaften(kennung("A")))


class TestSimulierteUebertragung:
    def test_mit_beispieldaten_wird_sie_simuliert(self) -> None:
        gateway = FalschesGateway(pausiert=False, offen=2)

        assert lauf(gateway, BeispielLeser(), darf_schreiben=True).runde() is True
        assert gateway.uebernommen == ["u1", "u2"]
        assert [z for _, z, _ in gateway.gemeldet] == ["fertig", "fertig"]

    def test_und_jede_zeile_sagt_dass_sie_simuliert_ist(self) -> None:
        """Sonst steht in der Akte eine Freigabe, die es nicht gibt."""
        gateway = FalschesGateway(pausiert=False, offen=1)

        lauf(gateway, BeispielLeser(), darf_schreiben=True).runde()

        assert "Simuliert" in gateway.gemeldet[0][2]

    @pytest.mark.parametrize(("pausiert", "darf_schreiben"), [(True, True), (False, False)])
    def test_auch_simuliert_braucht_es_beide_schalter(
        self, pausiert: bool, darf_schreiben: bool
    ) -> None:
        gateway = FalschesGateway(pausiert=pausiert, offen=2)

        lauf(gateway, BeispielLeser(), darf_schreiben=darf_schreiben).runde()

        assert gateway.gemeldet == []


class TestBefundeImLauf:
    def test_der_beispiel_leser_bringt_befunde_mit(self) -> None:
        gateway = FalschesGateway({"id": "a1", "art": "pruflauf", "staffel_id": None})

        lauf(gateway, BeispielLeser()).runde()

        _, spiele = gateway.importe[0]
        assert sum(len(s["befunde"]) for s in spiele) > 0

    def test_und_sie_werden_mitgezaehlt(self) -> None:
        gateway = FalschesGateway({"id": "a1", "art": "pruflauf", "staffel_id": None})

        lauf(gateway, BeispielLeser()).runde()

        assert any(f.get("befunde") for f in gateway.fortschritte)

    def test_ein_bericht_der_nicht_kam_wird_zur_warnung(self) -> None:
        """Eine leere Liste sieht in der Warteschlange aus wie "geprueft und
        sauber" -- dieses Spiel hat aber niemand angesehen."""
        gateway = FalschesGateway({"id": "a1", "art": "pruflauf", "staffel_id": None})

        lauf(gateway, DemoLeser({"Stadtliga C": [zeile()]})).runde()

        _, spiele = gateway.importe[0]
        befunde = spiele[0]["befunde"]
        assert [b["regel"] for b in befunde] == ["bericht_ungelesen"]
        assert befunde[0]["schwere"] == "warnung"

    def test_der_katalog_laeuft_mit(self, tmp_path: Any, monkeypatch: Any) -> None:
        """Zwei Quellen, und beide laufen: die eingebauten Regeln und der
        Katalog des Staffelleiters."""
        monkeypatch.setenv("PRUEFDIENST_REGELN", str(tmp_path / "regeln"))
        from homepi_pruefdienst import katalog

        katalog.zuruecksetzen()
        bericht = MatchReport(
            meta=MatchMeta(
                match_id="M-1",
                home_team="SG Gittersee",
                away_team="SV Fortschritt",
                match_date=(HEUTE - dt.timedelta(days=1)).strftime("%d.%m.%Y"),
            ),
            home_squad=TeamSquad(
                team_name="SG Gittersee",
                starting_eleven=[Player(name=f"S{i}", pass_number=f"P{i}") for i in range(11)],
            ),
        )
        gateway = FalschesGateway({"id": "a1", "art": "pruflauf", "staffel_id": None})
        leser = DemoLeser({"Stadtliga C": [zeile("M-1")]}, berichte_je_spiel={"M-1": bericht})

        lauf(gateway, leser).runde()

        _, spiele = gateway.importe[0]
        gefunden = {b["regel"] for b in spiele[0]["befunde"]}
        # Aus regeln.py und aus 80_wechsel_und_spielfuehrer.py.
        assert "confirmation_missing" in gefunden
        assert "spielfuehrer_fehlt" in gefunden

    def test_ohne_aufstellung_wird_die_luecke_gemeldet(self) -> None:
        """Ein Spiel, das nur deshalb sauber aussieht, weil der Kader fehlte,
        ist die gefährlichste Zeile in der Warteschlange."""
        bericht = MatchReport(
            meta=MatchMeta(
                match_id="M-1",
                home_team="SG Gittersee",
                away_team="SV Fortschritt",
                match_date=(HEUTE - dt.timedelta(days=1)).strftime("%d.%m.%Y"),
            )
        )
        gateway = FalschesGateway({"id": "a1", "art": "pruflauf", "staffel_id": None})
        leser = DemoLeser({"Stadtliga C": [zeile("M-1")]}, berichte_je_spiel={"M-1": bericht})

        lauf(gateway, leser).runde()

        _, spiele = gateway.importe[0]
        assert "aufstellung_fehlt" in {b["regel"] for b in spiele[0]["befunde"]}

    def test_mit_aufstellung_nicht(self) -> None:
        bericht = MatchReport(
            meta=MatchMeta(
                match_id="M-1",
                home_team="SG Gittersee",
                away_team="SV Fortschritt",
                match_date=(HEUTE - dt.timedelta(days=1)).strftime("%d.%m.%Y"),
            ),
            home_squad=TeamSquad(
                team_name="SG Gittersee",
                starting_eleven=[Player(name="Müller, Max", pass_number="P1")],
            ),
        )
        gateway = FalschesGateway({"id": "a1", "art": "pruflauf", "staffel_id": None})
        leser = DemoLeser({"Stadtliga C": [zeile("M-1")]}, berichte_je_spiel={"M-1": bericht})

        lauf(gateway, leser).runde()

        _, spiele = gateway.importe[0]
        assert "aufstellung_fehlt" not in {b["regel"] for b in spiele[0]["befunde"]}

    def test_ein_spiel_das_noch_laeuft_ist_keine_warnung(self) -> None:
        """Am Spieltag stehen die Spiele des Nachmittags schon in der Liste,
        ihr Bericht aber noch nicht. Eine Warnung je angesetztem Spiel waere
        jede Woche so viel Rauschen, wie am Wochenende gespielt wird."""
        gateway = FalschesGateway({"id": "a1", "art": "pruflauf", "staffel_id": None})
        # Kein Ergebnis: das Spiel hat noch nicht stattgefunden.
        leser = DemoLeser({"Stadtliga C": [zeile("M-1", ergebnis="")]})

        lauf(gateway, leser).runde()

        _, spiele = gateway.importe[0]
        assert spiele[0]["befunde"] == []

    def test_ein_gespieltes_ohne_bericht_schon(self) -> None:
        """Dort ist das Schweigen gefaehrlich: der Bericht ist da, nur
        gelesen hat ihn niemand."""
        gateway = FalschesGateway({"id": "a1", "art": "pruflauf", "staffel_id": None})
        leser = DemoLeser({"Stadtliga C": [zeile("M-1", ergebnis="2 : 1")]})

        lauf(gateway, leser).runde()

        _, spiele = gateway.importe[0]
        assert [b["regel"] for b in spiele[0]["befunde"]] == ["bericht_ungelesen"]

    def test_ein_bericht_wird_durch_die_regeln_geschickt(self) -> None:
        bericht = MatchReport(
            meta=MatchMeta(
                match_id="M-1",
                home_team="SG Gittersee",
                away_team="SV Fortschritt",
                match_date=(HEUTE - dt.timedelta(days=1)).strftime("%d.%m.%Y"),
                kickoff="15:00",
                end_time="16:45",
            )
        )
        gateway = FalschesGateway({"id": "a1", "art": "pruflauf", "staffel_id": None})
        leser = DemoLeser({"Stadtliga C": [zeile("M-1")]}, berichte_je_spiel={"M-1": bericht})

        lauf(gateway, leser).runde()

        _, spiele = gateway.importe[0]
        regelnamen = [b["regel"] for b in spiele[0]["befunde"]]
        # Keine Bestaetigung im Bericht, also meldet die Regel sie an -- und
        # "bericht_ungelesen" steht gerade nicht dabei. Die fehlende
        # Aufstellung wird eigens gemeldet: ohne sie schweigen die Regeln, die
        # etwas wert sind.
        assert regelnamen == [
            "confirmation_missing",
            "confirmation_missing",
            "aufstellung_fehlt",
        ]


class TestFallanlage:
    """Einen Sportgerichtsfall aus der Warteschlange anlegen.

    Die folgenreichste Handlung des Dienstes: sie eroeffnet ein Verfahren
    gegen eine benannte Person. Deshalb steht hier mehr ueber das Abweisen als
    ueber das Gelingen.
    """

    def _zeile(self, gateway: Any) -> None:
        gateway._warteschlange[0].update(
            {"aktion": "fallanlage", "referenz": "v1", "spiel_id": "sp1"}
        )

    def test_der_fall_wird_angelegt(self) -> None:
        gateway = FalschesGateway(pausiert=False, offen=1)
        self._zeile(gateway)
        leser = DemoLeser()

        lauf(gateway, leser, darf_schreiben=True).runde()

        assert gateway.gemeldet[0][1] == "fertig"
        assert len(leser.faelle) == 1

    def test_das_aktenzeichen_geht_an_das_artefakt_zurueck(self) -> None:
        """Aus dieser Nummer entsteht die Mail an den Sportrichter.

        Bis sie am Vorgang steht, endete sie in einer Meldungszeile: der Fall
        war angelegt, aber das Schreiben dazu liess sich nicht vorbereiten,
        weil niemand mehr wusste, wie die Akte heisst.
        """

        class MitNummer(DemoLeser):
            def fall_anlegen(self, anlage: Any) -> Any:
                self.faelle.append(anlage)
                return fallanlage.Ergebnis(
                    True, "Fall angelegt, Aktenzeichen 00042-26/27-SPG_DD.", "00042-26/27-SPG_DD"
                )

        gateway = FalschesGateway(pausiert=False, offen=1)
        self._zeile(gateway)

        lauf(gateway, MitNummer(), darf_schreiben=True).runde()

        assert gateway.aktenzeichen == ["00042-26/27-SPG_DD"]

    def test_ohne_nummer_wird_keine_gemeldet(self) -> None:
        """DFBnet zeigt sie nicht immer. Dann steht dort nichts -- und nicht
        etwas Erfundenes."""
        gateway = FalschesGateway(pausiert=False, offen=1)
        self._zeile(gateway)

        lauf(gateway, DemoLeser(), darf_schreiben=True).runde()

        assert gateway.aktenzeichen == [""]

    def test_eine_freigabe_meldet_keines(self) -> None:
        """Sie traegt einen Haken, und dafuer vergibt DFBnet keine Nummer."""
        gateway = FalschesGateway(pausiert=False, offen=1)

        lauf(gateway, DemoLeser(), darf_schreiben=True).runde()

        assert gateway.aktenzeichen == [""]

    def test_die_angaben_kommen_aus_vorgang_staffel_und_spiel(self) -> None:
        """Jede aus der Quelle, in der sie lebt -- nicht auf die Zeile kopiert.

        Die Spielkennung ist die **Spielnummer** und nicht die Kennung der
        Trefferliste: danach sucht das Formular in DFBnet.
        """
        gateway = FalschesGateway(pausiert=False, offen=1)
        self._zeile(gateway)
        leser = DemoLeser()

        lauf(gateway, leser, darf_schreiben=True).runde()

        anlage = leser.faelle[0]
        assert anlage.spielkennung == "633203004"
        assert anlage.saison == "26/27"
        assert anlage.gericht.startswith("Sportgericht")
        assert anlage.tatbestand == "Feldverweis auf Dauer wegen Tätlichkeit"

    def test_der_tatbestand_ist_der_grund_und_nicht_das_ganze_schreiben(self) -> None:
        """Im Formular steht ein Tatbestand, kein Antrag.

        Der Text des Vorgangs ist das Schreiben an den Verband -- mit Anrede,
        Kopfdaten und Unterschrift. In das Feld gehoert der Grund.
        """
        gateway = FalschesGateway(pausiert=False, offen=1)
        self._zeile(gateway)
        leser = DemoLeser()

        lauf(gateway, leser, darf_schreiben=True).runde()

        assert "Sehr geehrte" not in leser.faelle[0].tatbestand
        assert "viel zu lang" not in leser.faelle[0].tatbestand

    def test_ohne_sportgericht_wird_kein_browser_gestartet(self) -> None:
        """Die Staffel sagt, welches Gericht zustaendig ist. Ohne sie waere
        jede Wahl geraten -- und ein Verfahren vor dem falschen Gericht ist
        schlimmer als keines."""
        ohne = {**STAFFEL, "sportgericht": ""}
        gateway = FalschesGateway(pausiert=False, offen=1, staffeln=[ohne])
        self._zeile(gateway)
        leser = DemoLeser()

        lauf(gateway, leser, darf_schreiben=True).runde()

        assert gateway.gemeldet[0][1] == "fehler"
        assert "Gericht" in gateway.gemeldet[0][2]
        assert leser.faelle == []

    def test_ohne_spielnummer_ebenso(self) -> None:
        gateway = FalschesGateway(pausiert=False, offen=1)
        self._zeile(gateway)
        assert gateway.spiele_nach_id is not None
        gateway.spiele_nach_id["sp1"]["spielnummer"] = ""
        leser = DemoLeser()

        lauf(gateway, leser, darf_schreiben=True).runde()

        assert gateway.gemeldet[0][1] == "fehler"
        assert "Spielkennung" in gateway.gemeldet[0][2]
        assert leser.faelle == []

    def test_ohne_vorgang_in_der_zeile_ebenso(self) -> None:
        gateway = FalschesGateway(pausiert=False, offen=1)
        self._zeile(gateway)
        gateway._warteschlange[0]["referenz"] = ""
        leser = DemoLeser()

        lauf(gateway, leser, darf_schreiben=True).runde()

        assert gateway.gemeldet[0][1] == "fehler"
        assert leser.faelle == []

    def test_ein_weggebrochenes_artefakt_meldet_den_grund(self) -> None:
        gateway = FalschesGateway(pausiert=False, offen=1)
        self._zeile(gateway)
        gateway.vorgaenge_nach_id = None

        lauf(gateway, DemoLeser(), darf_schreiben=True).runde()

        assert gateway.gemeldet[0][1] == "fehler"
        assert "lesen" in gateway.gemeldet[0][2]

    def test_der_demo_leser_erfindet_kein_aktenzeichen(self) -> None:
        """Aus dieser Nummer entstuende die Mail an den Sportrichter."""
        leser = DemoLeser()

        ergebnis = leser.fall_anlegen(
            fallanlage.Anlage(
                spielkennung="633203004",
                saison="26/27",
                gericht="Sportgericht",
                tatbestand="Tätlichkeit",
            )
        )

        assert ergebnis.erfolg
        assert ergebnis.aktenzeichen == ""
        assert "Simuliert" in ergebnis.meldung


class TestEigeneStaffeln:
    """Der Auftrag "staffeln": anmelden, eine Liste lesen, einspielen.

    Er ersetzt das Abschreiben von Hand -- und genau daran war die Pruefung
    gescheitert: an einer Spielklasse, die DFBnet nicht kennt, und einem
    Namen, der nicht in der Meisterschaftsliste steht.
    """

    ZEILEN: ClassVar[list[dict[str, Any]]] = [
        {
            "kennung": "633222",
            "name": "1. Stadtklasse Ü35",
            "spielklasse": "1.Kreisklasse",
            "altersklasse": "ue35",
            "saison": "26/27",
            "spieltage": 18,
        }
    ]

    def _leser(self, zeilen: list[dict[str, Any]] | None = None) -> DemoLeser:
        leser = DemoLeser()
        leser._eigene_staffeln = list(self.ZEILEN if zeilen is None else zeilen)
        return leser

    def test_die_liste_geht_ins_artefakt(self) -> None:
        gateway = FalschesGateway({"id": "a1", "art": "staffeln"})

        lauf(gateway, self._leser()).runde()

        assert gateway.uebernommen_staffeln == [self.ZEILEN]
        assert gateway.abschluesse[0][1] == "fertig"

    def test_der_abschluss_sagt_wie_viele(self) -> None:
        gateway = FalschesGateway({"id": "a1", "art": "staffeln"})

        lauf(gateway, self._leser()).runde()

        assert "1 angelegt" in gateway.abschluesse[0][2]

    def test_eine_leere_liste_ist_kein_erfolg(self) -> None:
        """Sie hiesse, das Konto fuehre keine Staffeln. Ein "fertig" darauf
        liesse den Staffelleiter vor einer Anzeige stehen, die nichts sagt."""
        gateway = FalschesGateway({"id": "a1", "art": "staffeln"})

        lauf(gateway, self._leser([])).runde()

        assert gateway.abschluesse[0][1] == "gescheitert"
        assert gateway.uebernommen_staffeln == []

    def test_die_saison_kommt_aus_einer_vorhandenen_staffel(self) -> None:
        """Ohne Angabe bleibt DFBnets eigene Vorauswahl stehen, und die steht
        auf der laufenden. Eine geratene Jahreszahl waere schlechter."""
        gateway = FalschesGateway({"id": "a1", "art": "staffeln"})
        gesehen: list[str] = []
        leser = self._leser()
        echt = leser.eigene_staffeln

        def merken(saison: str, verband: str = "") -> list[dict[str, Any]]:
            gesehen.append(saison)
            return echt(saison, verband)

        leser.eigene_staffeln = merken  # type: ignore[method-assign]
        lauf(gateway, leser).runde()

        assert gesehen == ["26/27"]

    def test_der_demo_leser_erfindet_keine(self) -> None:
        """Eine erfundene Staffel waere schlimmer als keine: aus ihr
        entstuenden Spiele, die es nie gab, und daraus Mahnungen."""
        assert DemoLeser().eigene_staffeln("26/27") == []


class TestSchonBearbeitete:
    """Was der Staffelleiter freigegeben hat, wird nicht noch einmal gelesen.

    "Prueferfreigabe" ist der Stand, den **seine** Freigabe setzt. Einen
    solchen Bericht erneut einzuspielen setzte ein abgehaktes Spiel zurueck in
    die Warteschlange -- und er saehe wieder aus wie Arbeit.
    """

    def _lauf(self, zeilen: list[Spielzeile]) -> FalschesGateway:
        gateway = FalschesGateway({"id": "a1", "art": "pruflauf"})
        leser = DemoLeser({STAFFEL["name"]: zeilen})
        lauf(gateway, leser).runde()
        return gateway

    def test_prueferfreigabe_wird_uebersprungen(self) -> None:
        gateway = self._lauf(
            [
                zeile("M-1", status="Prüferfreigabe"),
                zeile("M-2", status="Schiedsrichterfreigabe"),
            ]
        )

        kennungen = [s["dfbnet_id"] for _, spiele in gateway.importe for s in spiele]
        assert kennungen == ["M-2"]

    def test_das_ueberspringen_steht_im_protokoll(self) -> None:
        """Still weglassen waere schlimmer als nicht filtern: niemand wuesste,
        warum von vierzehn Spielen keines ankam."""
        gateway = self._lauf([zeile("M-1", status="Prüferfreigabe")])

        zeilen = [z for f in gateway.fortschritte for z in [f.get("zeile") or ""]]
        assert any("Prüferfreigabe" in z and "übersprungen" in z for z in zeilen)

    def test_ein_leerer_stand_wird_geprueft(self) -> None:
        """Leer heisst *nicht bekannt*. Ihn zu ueberspringen waere die
        gefaehrlichste Zeile in der Warteschlange."""
        gateway = self._lauf([zeile("M-1", status="")])

        kennungen = [s["dfbnet_id"] for _, spiele in gateway.importe for s in spiele]
        assert kennungen == ["M-1"]

    def test_in_nacherfassung_wird_geprueft(self) -> None:
        gateway = self._lauf([zeile("M-1", status="In Nacherfassung")])

        kennungen = [s["dfbnet_id"] for _, spiele in gateway.importe for s in spiele]
        assert kennungen == ["M-1"]


class TestRegeldateienSpiegeln:
    """Der Quelltext im Artefakt ist die Wahrheit, der Ordner die Kopie.

    Vorher lagen die Pruefungen nur in einem Band am Dienst; wer eine aendern
    wollte, brauchte eine Konsole auf dem Pi.
    """

    def _lauf(self, gateway: Any, ordner: Path) -> None:
        import homepi_pruefdienst.schleife as schleife_modul

        urspruenglich = schleife_modul.regelordner
        schleife_modul.regelordner = lambda: ordner  # type: ignore[assignment]
        try:
            lauf(gateway, DemoLeser()).runde()
        finally:
            schleife_modul.regelordner = urspruenglich  # type: ignore[assignment]

    def _gateway(self, dateien: list[dict[str, Any]]) -> Any:
        gateway = FalschesGateway({"id": "a1", "art": "pruflauf"})
        gateway.regeldateien_liste = dateien
        return gateway

    def test_eine_datei_landet_im_ordner(self, tmp_path: Path) -> None:
        gateway = self._gateway(
            [{"id": "d1", "name": "95_eigene.py", "aktiv": True, "inhalt": "# hallo\n"}]
        )

        self._lauf(gateway, tmp_path)

        assert (tmp_path / "95_eigene.py").read_text(encoding="utf-8") == "# hallo\n"

    def test_eine_abgeschaltete_wird_nicht_geschrieben(self, tmp_path: Path) -> None:
        """Aus heisst: liegt im Artefakt, laeuft hier nicht."""
        gateway = self._gateway(
            [{"id": "d1", "name": "95_eigene.py", "aktiv": False, "inhalt": "# hallo\n"}]
        )

        self._lauf(gateway, tmp_path)

        assert not (tmp_path / "95_eigene.py").exists()

    def test_eine_abgeschaltete_wird_wieder_entfernt(self, tmp_path: Path) -> None:
        (tmp_path / "95_eigene.py").write_text("# alt\n", encoding="utf-8")
        gateway = self._gateway(
            [{"id": "d1", "name": "95_eigene.py", "aktiv": False, "inhalt": "# hallo\n"}]
        )

        self._lauf(gateway, tmp_path)

        assert not (tmp_path / "95_eigene.py").exists()

    def test_eine_geloeschte_faellt_beim_naechsten_lauf(self, tmp_path: Path) -> None:
        """Der Fall, der beim ersten Anlauf kaputt war.

        Wer seine **letzte** eigene Datei loescht, bekam eine leere Liste --
        und das Spiegeln kehrte frueh zurueck. Die Kopie lag fuer immer da und
        lief bei jedem Lauf mit.
        """
        self._lauf(
            self._gateway(
                [{"id": "d1", "name": "95_eigene.py", "aktiv": True, "inhalt": "# hallo\n"}]
            ),
            tmp_path,
        )
        assert (tmp_path / "95_eigene.py").exists()

        self._lauf(self._gateway([]), tmp_path)

        assert not (tmp_path / "95_eigene.py").exists()

    def test_die_mitgelieferten_vorlagen_bleiben(self, tmp_path: Path) -> None:
        """Sie tragen keine Entsprechung im Artefakt. Sie wegzuraeumen hiesse,
        das Regelwerk beim ersten Lauf zu leeren."""
        (tmp_path / "10_altersklassen.py").write_text("# Vorlage\n", encoding="utf-8")

        self._lauf(self._gateway([]), tmp_path)

        assert (tmp_path / "10_altersklassen.py").exists()

    def test_unveraenderte_dateien_werden_nicht_neu_geschrieben(self, tmp_path: Path) -> None:
        datei = tmp_path / "95_eigene.py"
        datei.write_text("# hallo\n", encoding="utf-8")
        vorher = datei.stat().st_mtime_ns
        gateway = self._gateway(
            [{"id": "d1", "name": "95_eigene.py", "aktiv": True, "inhalt": "# hallo\n"}]
        )

        self._lauf(gateway, tmp_path)

        assert datei.stat().st_mtime_ns == vorher

    def test_ein_weggebrochenes_artefakt_raeumt_nichts_weg(self, tmp_path: Path) -> None:
        """Nicht erreichbar heisst *nicht bekannt*. Daraufhin den Ordner zu
        leeren waere ein Lauf ohne Regeln -- und der saehe aus wie einer, bei
        dem nichts war."""
        (tmp_path / "95_eigene.py").write_text("# alt\n", encoding="utf-8")
        gateway = FalschesGateway({"id": "a1", "art": "pruflauf"})

        def kaputt() -> list[dict[str, Any]]:
            raise GatewayFehler("Artefakt weg")

        gateway.regeldateien = kaputt  # type: ignore[method-assign]
        self._lauf(gateway, tmp_path)

        assert (tmp_path / "95_eigene.py").exists()


def mit_karte(kennung: str, tage_her: int = 1, wer: str = "Max") -> MatchReport:
    """Ein Bericht mit einer gelben Karte, die einem Spieler gehoert."""
    from homepi_pruefdienst.bericht import CardEvent

    return MatchReport(
        meta=MatchMeta(
            match_id=kennung,
            home_team="SG Gittersee",
            away_team="SV Fortschritt",
            match_date=(HEUTE - dt.timedelta(days=tage_her)).strftime("%d.%m.%Y"),
            competition="Meisterschaft",
        ),
        home_squad=TeamSquad(
            team_name="SG Gittersee",
            starting_eleven=[Player(name=wer, pass_number="P-1")],
        ),
        cards=[CardEvent(minute="30", team="SG Gittersee", player=wer, card_type="Gelbe Karte")],
    )


class MerktEinsaetze(DemoLeser):
    """Schreibt mit, ob beim Lesen nach den Einsaetzen gefragt worden waere."""

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        self.mit_einsaetzen_beim_lesen: list[bool] = []

    def bericht(self, kennung: str) -> MatchReport | None:
        self.mit_einsaetzen_beim_lesen.append(self.mit_einsaetzen)
        return super().bericht(kennung)


class TestKartenNachholen:
    """Gewuenscht am 30.11.2026: wer mitten in der Saison umsteigt oder einen
    Tag Ausfall hatte, verlor die Karten davor -- und mit ihnen den Nutzen
    des Verwarnungszaehlers."""

    def _auftrag(self) -> dict[str, Any]:
        return {"id": "a1", "art": "karten", "konto": "k1", "staffel_id": None}

    def test_liest_auch_freigegebene_und_spielt_nur_karten_ein(self) -> None:
        gateway = FalschesGateway(self._auftrag())
        leser = DemoLeser(
            {"Stadtliga C": [zeile("M-1", status="Prüferfreigabe"), zeile("M-2", tage_her=3)]},
            berichte_je_spiel={"M-1": mit_karte("M-1"), "M-2": mit_karte("M-2", 3)},
        )

        lauf(gateway, leser).runde()

        assert gateway.importe == []
        _, spiele = gateway.nachgetragen[0]
        nach_kennung = {s["dfbnet_id"]: s for s in spiele}
        assert set(nach_kennung) == {"M-1", "M-2"}
        assert nach_kennung["M-1"]["karten"][0]["pass_nr"] == "P-1"
        assert nach_kennung["M-1"]["freigegeben"] is True
        assert nach_kennung["M-2"]["freigegeben"] is False
        assert all(s["befunde"] == [] for s in spiele)
        assert gateway.abschluesse[-1][1] == "fertig"

    def test_ab_dem_ersten_juli(self) -> None:
        """Die ganze Saison und nicht der Pruefzeitraum."""
        juli = dt.date(HEUTE.year if HEUTE.month >= 7 else HEUTE.year - 1, 7, 1)
        alt = (HEUTE - juli).days + 5
        drin = (HEUTE - juli).days - 1
        gateway = FalschesGateway(self._auftrag())
        leser = DemoLeser(
            {"Stadtliga C": [zeile("ALT", tage_her=alt), zeile("DRIN", tage_her=drin)]},
            berichte_je_spiel={"DRIN": mit_karte("DRIN", drin), "ALT": mit_karte("ALT", alt)},
        )

        lauf(gateway, leser).runde()

        _, spiele = gateway.nachgetragen[0]
        assert [s["dfbnet_id"] for s in spiele] == ["DRIN"]

    def test_ohne_die_einsaetze_je_spieler(self) -> None:
        """Fuer Karten braucht es die Aufstellung (Passnummern), aber nicht
        die dreissig Einsatzabfragen je Spiel."""
        gateway = FalschesGateway(self._auftrag())
        leser = MerktEinsaetze(
            {"Stadtliga C": [zeile("M-1")]}, berichte_je_spiel={"M-1": mit_karte("M-1")}
        )

        lauf(gateway, leser).runde()

        assert leser.mit_einsaetzen_beim_lesen == [False]
        assert leser.mit_einsaetzen is True, "danach wieder wie vorher"

    def test_ein_bericht_der_nicht_kam_steht_im_protokoll(self) -> None:
        gateway = FalschesGateway(self._auftrag())
        leser = DemoLeser(
            {"Stadtliga C": [zeile("M-1"), zeile("M-2")]},
            berichte_je_spiel={"M-1": mit_karte("M-1")},
        )

        lauf(gateway, leser).runde()

        assert "1 Bericht(e) nicht bekommen" in gateway.protokoll


class TestSelbstheilung:
    """Ein Spiel, das in DFBnet schon freigegeben ist, ueberspringt der
    Prueflauf. Kannte StaffelPilot es nie -- ein Tag Ausfall, oder von Hand
    in DFBnet freigegeben --, holt er wenigstens seine Karten nach."""

    def test_unbekannte_freigegebene_werden_auf_karten_gelesen(self) -> None:
        gateway = FalschesGateway({"id": "a1", "art": "pruflauf", "staffel_id": None})
        gateway.bekannte_spiele = {"BEKANNT"}
        leser = DemoLeser(
            {
                "Stadtliga C": [
                    zeile("BEKANNT", status="Prüferfreigabe"),
                    zeile("NEU", status="Prüferfreigabe"),
                ]
            },
            berichte_je_spiel={"NEU": mit_karte("NEU"), "BEKANNT": mit_karte("BEKANNT")},
        )

        lauf(gateway, leser).runde()

        _, spiele = gateway.nachgetragen[0]
        assert [s["dfbnet_id"] for s in spiele] == ["NEU"]
        assert spiele[0]["freigegeben"] is True
