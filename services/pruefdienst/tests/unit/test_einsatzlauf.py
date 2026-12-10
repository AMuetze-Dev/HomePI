"""Der Auftrag "Einsatzübersicht": vom Spiel bis zum abgelegten PDF."""

from __future__ import annotations

import datetime as dt
from typing import Any

import pytest
from test_schleife import HEUTE, STAFFEL, FalschesGateway, zeile

from einsatzbeispiel import OLE, TINO, W2, aufstellung, dieses, einsatz
from homepi_pruefdienst.einsatzbild import Kader, KeineAufstellung, Spielangabe, uebersicht_aus
from homepi_pruefdienst.leser import BeispielLeser, DemoLeser
from homepi_pruefdienst.schleife import Prueflauf


class MitAblage(FalschesGateway):
    def __init__(self, referenz: str, hoehere: list[str] | None = None) -> None:
        super().__init__({"id": "a1", "art": "einsaetze", "referenz": referenz})
        self.abgelegt: list[tuple[str, str, bytes]] = []
        self.spiele_nach_id = {
            "sp1": {
                "id": "sp1",
                "staffel_id": "s1",
                "dfbnet_id": "M-1",
                "datum": (HEUTE - dt.timedelta(days=1)).isoformat(),
                "heim": "SV Dresden-Neustadt",
                "gast": "SG Weixdorf 3",
                "ergebnis": "1 : 5",
                "anstoss": "11:00",
                "spieltag": "12",
                "spielnummer": "633203082",
            }
        }
        self._hoehere = ["SG Weixdorf 2"] if hoehere is None else hoehere

    def mannschaften(self, staffel_id: str) -> list[dict[str, Any]]:
        assert staffel_id == STAFFEL["id"]
        return [
            {"name": "SV Dresden-Neustadt", "hoehere": []},
            {"name": "SG Weixdorf 3", "hoehere": self._hoehere},
        ]

    def einsatzuebersicht_ablegen(self, spiel_id: str, seite: str, pdf: bytes) -> None:
        self.abgelegt.append((spiel_id, seite, pdf))


def leser(kader: Kader | None = None) -> DemoLeser:
    demo = DemoLeser({"Stadtliga C": [zeile("M-1")]})
    demo.kader["M-1", "SG Weixdorf 3"] = kader or Kader(
        aufstellung(OLE, TINO),
        {
            "p-ole": {"appearances": [dieses(90), einsatz(W2, "11-22", 90)]},
            "p-tino": None,
        },
    )
    return demo


def drucker(gedruckt: list[str]) -> Any:
    def als_pdf(html: str) -> bytes:
        gedruckt.append(html)
        return b"%PDF-1.7 Blatt"

    return als_pdf


def gelaufen(gateway: MitAblage, quelle: Any = None) -> list[str]:
    gedruckt: list[str] = []
    Prueflauf(gateway, quelle or leser(), drucken=drucker(gedruckt)).runde()  # type: ignore[arg-type]
    return gedruckt


def test_das_pdf_liegt_am_spiel() -> None:
    gateway = MitAblage("sp1:gast")

    gelaufen(gateway)

    assert gateway.abgelegt == [("sp1", "gast", b"%PDF-1.7 Blatt")]
    assert gateway.abschluesse[0][:2] == ("a1", "fertig")


def test_auf_dem_blatt_stehen_spiel_und_die_hinterlegten_mannschaften() -> None:
    blatt = gelaufen(MitAblage("sp1:gast"))[0]

    assert "Einsatzübersicht SG Weixdorf 3" in blatt
    assert "SG Weixdorf 2" in blatt
    assert "633203082" in blatt
    assert "Stadtliga C" in blatt
    assert "Lossin, Ole" in blatt


def test_fehlende_einsatzdaten_stehen_im_ergebnis() -> None:
    """Der Staffelleiter soll wissen, dass auf dem Blatt jemand fehlt."""
    gateway = MitAblage("sp1:gast")

    gelaufen(gateway)

    assert "1 Spieler" in gateway.abschluesse[0][2]


def test_vor_dem_drucken_ist_dfbnet_zu() -> None:
    """Zwei Playwright in einem Faden vertragen sich nicht."""
    quelle = leser()
    stand: list[bool] = []

    def als_pdf(_: str) -> bytes:
        stand.append(quelle.geschlossen)
        return b"%PDF-"

    Prueflauf(MitAblage("sp1:gast"), quelle, drucken=als_pdf).runde()  # type: ignore[arg-type]

    assert stand == [True]


@pytest.mark.parametrize("referenz", ["", "sp1", "sp1:mitte", ":gast"])
def test_ohne_spiel_und_seite_wird_nichts_geholt(referenz: str) -> None:
    gateway = MitAblage(referenz)

    gelaufen(gateway)

    assert gateway.abschluesse[0][1] == "gescheitert"
    assert gateway.zugang_geholt == 0


def test_steht_das_spiel_nicht_in_der_trefferliste_scheitert_es_mit_grund() -> None:
    gateway = MitAblage("sp1:gast")

    gelaufen(gateway, DemoLeser())

    assert gateway.abgelegt == []
    assert "nicht in DFBnet" in gateway.abschluesse[0][2]


def test_ohne_aufstellung_kein_blatt() -> None:
    gateway = MitAblage("sp1:gast")

    gelaufen(gateway, leser(Kader(aufstellung(), {})))

    assert gateway.abgelegt == []
    assert gateway.abschluesse[0][1] == "gescheitert"
    assert "Aufstellung" in gateway.abschluesse[0][2]


def test_kam_gar_keine_statistik_entsteht_kein_blatt() -> None:
    """Ein Blatt, auf dem bei allen nichts steht, ist keine Auskunft."""
    gateway = MitAblage("sp1:gast")

    gelaufen(gateway, leser(Kader(aufstellung(OLE, TINO), {"p-ole": None, "p-tino": None})))

    assert gateway.abgelegt == []
    assert "Einsatzdaten" in gateway.abschluesse[0][2]


class TestBeispieldaten:
    """Damit sich der Weg lokal durchklicken lässt, ohne DFBnet."""

    def test_der_beispielleser_hat_einen_ganzen_kader(self) -> None:
        kader = BeispielLeser().einsaetze("DEMO-1", "SV Loschwitz 2", True)

        assert kader is not None
        blatt = uebersicht_aus(
            Spielangabe("SV Loschwitz 2", "Dresdner SC 1898", dt.date.today()),
            "SV Loschwitz 2",
            ["SV Loschwitz"],
            kader.lineup,
            kader.statistik,
        )
        assert len(blatt.spieler) >= 14
        assert any(s.vorher(0)[0] for s in blatt.spieler)
        assert any(s.vorher(1)[0] for s in blatt.spieler)

    def test_jedes_beispielspiel_steht_an_seinem_tag_in_der_liste(self) -> None:
        """Freigabe und Einsätze suchen das Spiel am Spieltag wieder."""
        from homepi_pruefdienst.dienst import Staffelkennung

        staffel = Staffelkennung(name="Stadtliga C", spielklasse="", altersklasse="maenner")
        quelle = BeispielLeser()
        alle = quelle.spiele(staffel, HEUTE - dt.timedelta(days=30), HEUTE)

        for spiel in alle:
            assert spiel.datum is not None
            am_tag = quelle.spiele(staffel, spiel.datum, spiel.datum)
            assert spiel.dfbnet_id in {s.dfbnet_id for s in am_tag}


def test_leerer_kader_ist_ein_eigener_fehler() -> None:
    assert issubclass(KeineAufstellung, RuntimeError)
