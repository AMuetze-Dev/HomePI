"""Der Vordruck: jedes Feld an der richtigen Stelle, keines verloren."""

from __future__ import annotations

import datetime as dt
import io
from decimal import Decimal as D

from pypdf import PdfReader

from homepi_schiedsrichter import dienst, pdf


def _abrechnung() -> dienst.Abrechnung:
    return dienst.abrechnen(
        [
            dienst.Fahrt("SR", "kfz", km_selbst=D(200), spesen=D(25)),
            dienst.Fahrt("SRA1", "mitfahrer", mitfahrt_bei="SR", km_mit=D(150), spesen=D(20)),
            dienst.Fahrt(
                "SRA2",
                "oepnv",
                oepnv_betrag=D("7.20"),
                oepnv_text="2 × Einzelfahrt TZ Dresden",
                spesen=D(20),
            ),
        ],
        dienst.Saetze(),
    )


def _werte() -> dict[str, str]:
    return pdf.felder(
        {
            "spielort": "SpA Wittgensdorfer Str.",
            "heim": "SG Gebergrund Goppeln",
            "gast": "Dresdner SC 1898 2",
            "ort_und_datum": "Dresden, 06.12.2026",
        },
        dt.date(2026, 12, 6),
        {"SR": {"name": "Max Muster", "strasse": "Hauptstr. 1", "wohnort": "01067 Dresden"}},
        _abrechnung(),
    )


def test_kopf_und_summen() -> None:
    werte = _werte()
    assert werte[pdf.KOPF["tag"]] == "06"
    assert werte[pdf.KOPF["monat"]] == "12"
    assert werte[pdf.KOPF["jahr"]] == "2026"
    assert werte[pdf.KOPF["heim"]] == "SG Gebergrund Goppeln"
    # SR 60,00 + 4,50 + 25 = 89,50; SRA1 20; SRA2 27,20
    assert werte[pdf.KOPF["gesamt"]] == "136,70"


def test_zeile_des_schiedsrichters() -> None:
    werte = _werte()
    name, _, wohnort, mittel, menge, satz, fahrt, spesen, gesamt = pdf.PERSON["SR"]
    assert werte[name] == "Max Muster"
    assert werte[wohnort] == "01067 Dresden"
    assert (werte[mittel], werte[menge], werte[satz]) == ("Pkw", "200 km", "× 0,30 €")
    assert werte[pdf.ZWEITE_ZEILE["SR"][0]] == "+ 150 km Mitf. × 0,03 €"
    assert (werte[fahrt], werte[spesen], werte[gesamt]) == ("64,50", "25,00", "89,50")


def test_das_pdf_traegt_die_werte() -> None:
    inhalt = pdf.als_pdf(_werte())
    felder = PdfReader(io.BytesIO(inhalt)).get_fields() or {}
    assert felder[pdf.KOPF["gesamt"]]["/V"] == "136,70"
    _, _, _, _, menge, satz, *_ = pdf.PERSON["SRA2"]
    assert (felder[menge]["/V"], felder[satz]["/V"]) == ("2x 3,60 €", "7,20 €")
    assert felder[pdf.PERSON["SRA1"][3]]["/V"] == "Mitfahrer"


def test_das_pdf_traegt_nicht_die_metadaten_der_vorlage() -> None:
    """Die Vorlage nennt in Titel und Autor den, der sie einmal angelegt hat.
    Auf der Quittung eines anderen gehoert das nicht hin."""
    info = PdfReader(io.BytesIO(pdf.als_pdf(_werte()))).metadata or {}
    assert info.get("/Title") == "Spesenquittung Schiedsrichter"
    assert "/Author" not in info
