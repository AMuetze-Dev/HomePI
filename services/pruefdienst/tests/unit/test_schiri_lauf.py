"""Ein Abruf fuer die Schiri-Quittung, von Auftrag bis Abschluss."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

import httpx
import pytest
from test_schiri import funde

from homepi_pruefdienst import schiri
from homepi_pruefdienst.gateway import GatewayFehler, SchiriGateway
from homepi_pruefdienst.schiri_lauf import BeispielSchiriLeser, SchiriLauf


class FalschesGateway:
    def __init__(self, auftrag: dict[str, Any] | None = None) -> None:
        self.auftrag = auftrag
        self.konto = ""
        self.schritte: list[tuple[str, int]] = []
        self.abschluesse: list[tuple[str, str]] = []
        self.eingespielt: list[dict[str, Any]] | None = None
        self.gewartet: list[int] = []
        self.einspielen_scheitert = False

    def fuer(self, konto: str) -> FalschesGateway:
        self.konto = konto
        return self

    def offener_auftrag(self, warten: int = 0) -> dict[str, Any] | None:
        self.gewartet.append(warten)
        return self.auftrag

    def zugang(self) -> tuple[str, str]:
        return ("sr-123", "geheim")

    def fortschritt(self, auftrag_id: str, schritt: str, fortschritt: int) -> None:
        self.schritte.append((schritt, fortschritt))

    def spiele_einspielen(self, auftrag_id: str, spiele: list[dict[str, Any]]) -> int:
        if self.einspielen_scheitert:
            raise GatewayFehler("Spiel 3: uhrzeit passt nicht")
        self.eingespielt = spiele
        return len(spiele)

    def abschluss(self, auftrag_id: str, zustand: str, meldung: str = "") -> None:
        self.abschluesse.append((zustand, meldung))


class FalscherLeser:
    def __init__(self, ergebnis: schiri.Funde | Exception) -> None:
        self.ergebnis = ergebnis
        self.angemeldet: tuple[str, str] | None = None
        self.geschlossen = False

    def anmelden(self, benutzer: str, passwort: str) -> None:
        if isinstance(self.ergebnis, schiri.AnmeldungAbgelehnt):
            raise self.ergebnis
        self.angemeldet = (benutzer, passwort)

    def eigene_spiele(self, melden: Callable[[str, int], None]) -> schiri.Funde:
        melden("Gespann und Spielorte lesen", 35)
        if isinstance(self.ergebnis, Exception):
            raise self.ergebnis
        return self.ergebnis

    def schliessen(self) -> None:
        self.geschlossen = True


AUFTRAG = {"id": "A1", "konto": "K1", "zustand": "angefordert"}


def lauf(gateway: FalschesGateway, leser: FalscherLeser) -> SchiriLauf:
    return SchiriLauf(gateway, lambda: leser)  # type: ignore[arg-type]


class TestRunde:
    def test_ohne_auftrag_nichts_zu_tun(self) -> None:
        g = FalschesGateway()
        assert lauf(g, FalscherLeser(funde())).runde(warten=20) is False
        assert g.gewartet == [20]

    def test_holt_liest_und_spielt_ein(self) -> None:
        g, leser = FalschesGateway(AUFTRAG), FalscherLeser(funde())
        assert lauf(g, leser).runde() is True

        assert g.konto == "K1"
        assert leser.angemeldet == ("sr-123", "geheim")
        assert leser.geschlossen
        assert g.eingespielt is not None
        assert [s["kennung"] for s in g.eingespielt] == ["M1"]
        assert g.abschluesse == [("fertig", "1 Spiel geholt")]

    def test_schritte_passen_zur_oberflaeche(self) -> None:
        g = FalschesGateway(AUFTRAG)
        lauf(g, FalscherLeser(funde())).runde()
        assert [s for s, _ in g.schritte] == [
            "Bei DFBnet anmelden",
            "Eigene Daten öffnen",
            "Gespann und Spielorte lesen",
            "Spiele übernehmen",
        ]
        prozente = [p for _, p in g.schritte]
        assert prozente == sorted(prozente)

    def test_mehrzahl_in_der_meldung(self) -> None:
        g = FalschesGateway(AUFTRAG)
        lauf(g, FalscherLeser(schiri.Funde(termine_gesehen=True))).runde()
        assert g.abschluesse == [("fertig", "0 Spiele geholt")]

    def test_abgelehnte_anmeldung_scheitert_mit_grund(self) -> None:
        g = FalschesGateway(AUFTRAG)
        leser = FalscherLeser(schiri.AnmeldungAbgelehnt("Kennung oder Passwort prüfen."))
        lauf(g, leser).runde()
        assert g.abschluesse == [("gescheitert", "Kennung oder Passwort prüfen.")]
        assert leser.geschlossen
        assert g.eingespielt is None

    def test_fehler_beim_lesen_scheitert_und_schliesst_den_browser(self) -> None:
        g, leser = FalschesGateway(AUFTRAG), FalscherLeser(RuntimeError("Seite leer"))
        lauf(g, leser).runde()
        assert g.abschluesse == [("gescheitert", "Seite leer")]
        assert leser.geschlossen

    def test_abgelehntes_einspielen_scheitert_woertlich(self) -> None:
        g = FalschesGateway(AUFTRAG)
        g.einspielen_scheitert = True
        lauf(g, FalscherLeser(funde())).runde()
        assert g.abschluesse == [("gescheitert", "Spiel 3: uhrzeit passt nicht")]


class TestBeispielLeser:
    def test_liefert_spiele_mit_gespann(self) -> None:
        leser = BeispielSchiriLeser()
        leser.anmelden("x", "y")
        schritte: list[str] = []
        spiele = schiri.spiele_aus(leser.eigene_spiele(lambda s, _: schritte.append(s)))
        leser.schliessen()
        assert len(spiele) >= 2
        assert all(s["gespann"] and s["spielstaette"]["ort"] for s in spiele)
        assert any("Landes" in s["spielklasse"] for s in spiele)


# ── Draht ─────────────────────────────────────────────────────────────────


def draht(antwort: Callable[[httpx.Request], httpx.Response]) -> tuple[SchiriGateway, list[Any]]:
    gesehen: list[httpx.Request] = []

    def handler(anfrage: httpx.Request) -> httpx.Response:
        gesehen.append(anfrage)
        return antwort(anfrage)

    g = SchiriGateway("http://artefakt", "dienst", "geheim")
    g._client = httpx.Client(base_url="http://artefakt", transport=httpx.MockTransport(handler))
    return g, gesehen


class TestSchiriGateway:
    def test_wartet_beim_artefakt_auf_arbeit(self) -> None:
        g, gesehen = draht(lambda _: httpx.Response(200, json=None))
        assert g.offener_auftrag(warten=20) is None
        assert gesehen[0].url.path == "/schiedsrichter/auftraege/offen"
        assert gesehen[0].url.params["warten"] == "20"
        assert "konto" not in gesehen[0].url.params

    def test_arbeitet_mit_den_augen_des_kontos(self) -> None:
        g, gesehen = draht(lambda _: httpx.Response(200, json={"benutzer": "b", "passwort": "p"}))
        assert g.fuer("K1").zugang() == ("b", "p")
        assert gesehen[0].method == "POST"
        assert gesehen[0].url.path == "/schiedsrichter/zugang/abholen"
        assert gesehen[0].url.params["konto"] == "K1"

    def test_spiele_fortschritt_und_abschluss(self) -> None:
        g, gesehen = draht(lambda _: httpx.Response(200, json=2))
        k = g.fuer("K1")
        assert k.spiele_einspielen("A1", [{"kennung": "M1"}]) == 2
        k.fortschritt("A1", schritt="x", fortschritt=10)
        k.abschluss("A1", "fertig", "2 Spiele geholt")
        assert [(a.method, a.url.path) for a in gesehen] == [
            ("PUT", "/schiedsrichter/spiele"),
            ("POST", "/schiedsrichter/auftraege/A1/fortschritt"),
            ("POST", "/schiedsrichter/auftraege/A1/abschluss"),
        ]
        assert b'"auftrag_id":"A1"' in gesehen[0].content.replace(b" ", b"")

    def test_fehler_kommt_als_satz(self) -> None:
        g, _ = draht(lambda _: httpx.Response(403, json={"detail": "Nur für den Prüfdienst."}))
        with pytest.raises(GatewayFehler, match="Nur für den Prüfdienst"):
            g.offener_auftrag()
