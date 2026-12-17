"""Naehrwerte: BLS lesen, Zutaten zuordnen, Open Food Facts verstehen."""

from __future__ import annotations

import gzip
import io

import pytest

from homepi_vorkochen import naehrstoffe
from homepi_vorkochen.dienst import Naehrwerte

KANDIDATEN = [
    ("V416100", "Hähnchen Brustfilet, roh"),
    ("V416162", "Hähnchen Brustfilet, gebraten ohne Fett (Ofen)"),
    ("V4A5100", "Hähnchen Oberschenkel, mit Haut, roh"),
    ("Y5A1000", "Hähnchenbrustfilet mit Cornflakes paniert, gebraten"),
    ("C411000", "Reis parboiled, roh"),
    ("C412000", "Reis Basmati, roh"),
    ("G312100", "Broccoli roh"),
]


def test_bls_datei_wird_gelesen() -> None:
    text = (
        "code,name,kcal,eiweiss,fett,kh,ballaststoffe,zucker,salz\n"
        'V416100,"Hähnchen Brustfilet, roh",109,23.25,1.81,0,0,0,0.12\n'
        "X1,Unbekannt,,,,,,,\n"
    )
    roh = io.BytesIO()
    with gzip.open(roh, "wt", encoding="utf-8") as datei:
        datei.write(text)
    zeilen = list(naehrstoffe.lies_bls(roh.getvalue()))
    assert zeilen[0].code == "V416100"
    assert zeilen[0].naehrwerte == Naehrwerte(109, 23.25, 1.81, 0)
    assert zeilen[1].naehrwerte is None


def test_beigelegte_bls_datei_ist_vollstaendig() -> None:
    zeilen = list(naehrstoffe.lies_bls(naehrstoffe.bls_datei()))
    assert len(zeilen) == 7140
    huhn = next(z for z in zeilen if z.code == "V416100")
    assert huhn.name == "Hähnchen Brustfilet, roh"
    assert huhn.naehrwerte is not None and huhn.naehrwerte.eiweiss == pytest.approx(23.25)


@pytest.mark.parametrize(
    ("suche", "erwartet"),
    [
        ("Hähnchen Brustfilet, roh", "V416100"),
        ("Hähnchenbrust", "V416100"),
        ("Haehnchen Oberschenkel roh", "V4A5100"),
        ("Basmatireis", "C412000"),
        ("Reis Basmati", "C412000"),
        ("Brokkoli", "G312100"),
    ],
)
def test_bester_treffer(suche: str, erwartet: str) -> None:
    assert naehrstoffe.bester_treffer(suche, KANDIDATEN) == erwartet


@pytest.mark.parametrize(
    ("suche", "erwartet"),
    [
        ("Wasser", "Trinkwasser"),
        ("Leitungswasser", "Trinkwasser"),
        ("Rote Linsen", "Linse rot reif"),
        ("Linsen", "Linse reif"),
        ("Hähnchenschenkel", "Hähnchen Oberschenkel, mit Haut, roh"),
        ("Spaghetti", "Teigwaren eifrei, roh"),
        ("Lasagneplatten", "Teigwaren eifrei, roh"),
        ("Chilipulver", None),
        ("Garam Masala", None),
    ],
)
def test_bester_treffer_im_echten_bls(suche: str, erwartet: str | None) -> None:
    """Gerichte und Getraenke mit Wasser sind keine Zutat. Lieber keine
    Zuordnung als eine falsche - die faellt in der Zutatenliste auf."""
    bls = naehrstoffe.bls()
    kandidaten = [(c, lm.name) for c, lm in bls.items()]
    code = naehrstoffe.bester_treffer(suche, kandidaten)
    assert (bls[code].name if code else None) == erwartet


def test_kein_treffer_ohne_gemeinsames_wort() -> None:
    assert naehrstoffe.bester_treffer("Tofu", KANDIDATEN) is None


def test_suchwoerter_fuer_die_datenbank() -> None:
    assert naehrstoffe.suchwoerter("Hähnchen-Brustfilet, roh (TK)") == [
        "hähnchen",
        "brustfilet",
        "tk",
    ]


def test_schluessel_einer_zutat() -> None:
    assert naehrstoffe.schluessel("  Hähnchen-Brust ") == naehrstoffe.schluessel("hähnchen brust")


def test_open_food_facts_produkt() -> None:
    antwort = {
        "status": 1,
        "product": {
            "product_name": "Skyr Natur",
            "brands": "Milbona",
            "quantity": "450 g",
            "nutriments": {
                "energy-kcal_100g": 63,
                "proteins_100g": 11,
                "fat_100g": 0.2,
                "carbohydrates_100g": 4,
            },
        },
    }
    produkt = naehrstoffe.aus_open_food_facts("4056489000001", antwort)
    assert produkt is not None
    assert produkt.code == "off:4056489000001"
    assert produkt.name == "Skyr Natur (Milbona)"
    assert produkt.naehrwerte == Naehrwerte(63, 11, 0.2, 4)
    assert produkt.packung_g == 450


def test_open_food_facts_ohne_produkt() -> None:
    assert naehrstoffe.aus_open_food_facts("1", {"status": 0}) is None


def test_open_food_facts_kcal_aus_kilojoule() -> None:
    antwort = {
        "status": 1,
        "product": {
            "product_name": "Haferflocken",
            "nutriments": {"energy_100g": 1555, "proteins_100g": 13},
        },
    }
    produkt = naehrstoffe.aus_open_food_facts("2", antwort)
    assert produkt is not None and produkt.naehrwerte is not None
    assert produkt.naehrwerte.kcal == pytest.approx(1555 / 4.184)


@pytest.mark.parametrize(
    ("menge", "gramm"),
    [
        ("450 g", 450),
        ("1 kg", 1000),
        ("1,5 kg", 1500),
        ("500ml", 500),
        ("6 x 125 g", None),
        ("", None),
    ],
)
def test_packung_aus_mengenangabe(menge: str, gramm: int | None) -> None:
    assert naehrstoffe.packung_g(menge) == gramm


def test_ean_wird_geprueft() -> None:
    assert naehrstoffe.ist_ean("4056489000001")
    assert not naehrstoffe.ist_ean("40564890")
    assert not naehrstoffe.ist_ean("abc")
