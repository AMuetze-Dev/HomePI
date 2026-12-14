"""Die Leser der Angebotsseiten - gegen gekuerzte, aber echte Seiten.

Die Dateien in tests/daten sind am 14.12.2026 abgerufene Seiten, auf wenige
Angebote zusammengeschnitten. Aendert eine Kette ihren Seitenaufbau, faellt
das hier nicht auf - dafuer gibt es den Abrufstatus je Kette. Hier faellt auf,
wenn ein Leser bei bekanntem Aufbau falsch liest.
"""

from __future__ import annotations

from datetime import date
from decimal import Decimal
from pathlib import Path

import pytest

from homepi_einkaufsliste import quellen
from homepi_einkaufsliste.dienst import Angebot, Kette

DATEN = Path(__file__).parents[1] / "daten"


def lies(name: str) -> str:
    return (DATEN / name).read_text(encoding="utf-8")


def nach_titel(angebote: list[Angebot]) -> dict[str, Angebot]:
    return {a.titel: a for a in angebote}


# --- Grundpreis und Menge ----------------------------------------------------


@pytest.mark.parametrize(
    ("text", "erwartet"),
    [
        ("je 500 g (1 kg = 9.54)", (Decimal("9.54"), "kg")),
        ("(1 kg = 11.10)*", (Decimal("11.10"), "kg")),
        ("1 Liter = 0.71", (Decimal("0.71"), "l")),
        ("1 l = 15.70", (Decimal("15.70"), "l")),
        ("1 kg = 1.-", (Decimal("1.00"), "kg")),
        ("1 kg = 7.97 – 6.98", (Decimal("6.98"), "kg")),  # noqa: RUF001
        ("100 g = 1.20", (Decimal("12.00"), "kg")),
        ("100 ml = 0.50", (Decimal("5.00"), "l")),
        ("je 18 St. = 0.13 je St.", None),
    ],
)
def test_grundpreis_wird_erkannt(text: str, erwartet: tuple[Decimal, str] | None) -> None:
    assert quellen.grundpreis(text) == erwartet


def test_kein_grundpreis_ohne_angabe() -> None:
    assert quellen.grundpreis("versch. Sorten") is None


@pytest.mark.parametrize(
    ("text", "erwartet"),
    [
        ("1.69", Decimal("1.69")),
        ("19.-", Decimal("19.00")),
        ("Ab 1.49", Decimal("1.49")),
        ("0.99*", Decimal("0.99")),
    ],
)
def test_preis_wird_gelesen(text: str, erwartet: Decimal) -> None:
    assert quellen.preis(text) == erwartet


def test_kein_preis_ist_ein_fehler() -> None:
    with pytest.raises(ValueError, match="Preis"):
        quellen.preis("Aktion")


# --- Penny -------------------------------------------------------------------


def test_penny_liest_die_angebote_aus_den_strukturdaten() -> None:
    angebote = nach_titel(quellen.penny(lies("penny.html")))

    kaffee = angebote["MELITTA Kaffee"]
    assert kaffee.kette is Kette.PENNY
    assert kaffee.preis == Decimal("4.77")
    assert kaffee.menge == "je 500 g"
    assert kaffee.grundpreis == Decimal("9.54")
    assert kaffee.grundeinheit == "kg"
    assert kaffee.gueltig_von == date(2026, 12, 14)
    assert kaffee.gueltig_bis == date(2026, 12, 19)
    assert kaffee.link == "https://www.penny.de/angebote/top-angebote/melitta-kaffee"
    assert kaffee.bild and kaffee.bild.startswith("https://cdn.penny.de/")


def test_penny_hat_keinen_streichpreis() -> None:
    """Penny nennt keinen - deshalb steht Penny ausserhalb der Rangliste."""
    assert all(a.streichpreis is None for a in quellen.penny(lies("penny.html")))


def test_penny_app_preis_ist_als_bedingung_vermerkt() -> None:
    angebote = nach_titel(quellen.penny(lies("penny.html")))

    assert angebote["LEERDAMMER Käsescheiben Original"].bedingung == "Penny App"
    assert angebote["MELITTA Kaffee"].bedingung is None


def test_penny_ware_je_kg_hat_den_preis_als_grundpreis() -> None:
    bananen = nach_titel(quellen.penny(lies("penny.html")))["Chiquita Bananen"]

    assert (bananen.grundpreis, bananen.grundeinheit) == (Decimal("1.99"), "kg")


def test_penny_doppelte_angebote_kommen_einmal() -> None:
    """Dasselbe Angebot steht in mehreren Kategorien."""
    angebote = quellen.penny(lies("penny.html"))

    assert len(angebote) == len({a.kennung for a in angebote})
    assert sum(a.titel == "LEERDAMMER Käsescheiben Original" for a in angebote) == 1


def test_penny_ohne_strukturdaten_ist_ein_fehler() -> None:
    with pytest.raises(quellen.SeiteUnlesbar, match="Penny"):
        quellen.penny("<html><body>Wartung</body></html>")


# --- Aldi Nord ---------------------------------------------------------------


def test_aldi_liest_preis_streichpreis_und_grundpreis() -> None:
    mentos = nach_titel(quellen.aldi_nord(lies("aldi_nord.html")))["Mentos"]

    assert mentos.kette is Kette.ALDI_NORD
    assert mentos.preis == Decimal("1.99")
    assert mentos.streichpreis == Decimal("2.89")
    assert mentos.streichpreis_art == "UVP"
    # Zwei Grundpreise (verschiedene Gewichte) - es zaehlt der niedrigere.
    assert (mentos.grundpreis, mentos.grundeinheit) == (Decimal("10.47"), "kg")
    assert mentos.gueltig_von == date(2026, 12, 14)
    assert mentos.gueltig_bis == date(2026, 12, 19)
    assert mentos.link == "https://www.aldi-nord.de/produkt/mentos-138.html"


def test_aldi_titel_enthaelt_die_marke() -> None:
    angebote = nach_titel(quellen.aldi_nord(lies("aldi_nord.html")))

    butter = angebote["PRÉSIDENT Meersalzbutter"]
    assert butter.menge == "250-g-Becher"
    assert butter.streichpreis is None
    assert (butter.grundpreis, butter.grundeinheit) == (Decimal("9.96"), "kg")
    assert butter.gueltig_von == date(2026, 12, 17)


def test_aldi_liter_heisst_l() -> None:
    scheuermilch = nach_titel(quellen.aldi_nord(lies("aldi_nord.html")))["MOC Scheuermilch"]

    assert scheuermilch.grundeinheit == "l"


def _aldi_mit_einheit(skala: str) -> quellen.Angebot:
    return quellen._aldi_produkt(
        {
            "objectID": "1",
            "name": "Thunfisch",
            "currentPrice": {
                "priceValue": 1.49,
                "validFrom": 1797206400,
                "validUntil": 1797638400,
                "basePrice": [{"basePriceScale": skala, "basePriceValue": 9.31}],
            },
        }
    )


def test_aldi_einheit_mit_zusatz_heisst_nur_kg() -> None:
    """Im Live-Abruf vom 14.12.2026: "kg (Nettogewicht = ATG)" - zu lang fuer
    die Spalte, und vergleichen laesst es sich nur als kg."""
    thunfisch = _aldi_mit_einheit("kg (Nettogewicht = ATG)")

    assert (thunfisch.grundpreis, thunfisch.grundeinheit) == (Decimal("9.31"), "kg")


def test_aldi_unbekannte_einheit_zaehlt_nicht_als_grundpreis() -> None:
    """Lieber kein Grundpreis als einer, der sich mit kg und l nicht vergleichen laesst."""
    thunfisch = _aldi_mit_einheit("Stück")

    assert (thunfisch.grundpreis, thunfisch.grundeinheit) == (None, None)


def test_aldi_ohne_daten_ist_ein_fehler() -> None:
    with pytest.raises(quellen.SeiteUnlesbar, match="Aldi"):
        quellen.aldi_nord("<html></html>")


# --- Kaufland ----------------------------------------------------------------


def test_kaufland_card_preis_zaehlt() -> None:
    """Die Familie hat die Karte - also gilt der Kartenpreis."""
    pastete = nach_titel(quellen.kaufland(lies("kaufland.html")))["WILTMANN Leber-Pastete"]

    assert pastete.kette is Kette.KAUFLAND
    assert pastete.preis == Decimal("0.99")
    assert pastete.streichpreis == Decimal("1.43")
    assert pastete.bedingung == "Kaufland Card"
    assert (pastete.grundpreis, pastete.grundeinheit) == (Decimal("9.90"), "kg")
    assert pastete.menge == "je 100-g-Packg."
    assert pastete.gueltig_von == date(2026, 12, 14)
    assert pastete.gueltig_bis == date(2026, 12, 19)
    assert pastete.kennung == "ART.315991_KAV.3812508"


def test_kaufland_ohne_karte() -> None:
    kaese = nach_titel(quellen.kaufland(lies("kaufland.html")))["BONBEL Franz. Butterkäse"]

    assert kaese.preis == Decimal("1.79")
    assert kaese.streichpreis == Decimal("2.19")
    assert kaese.bedingung is None
    # "je 100 g" ist selbst die Mengenangabe des Preises.
    assert (kaese.grundpreis, kaese.grundeinheit) == (Decimal("17.90"), "kg")


def test_kaufland_ohne_marke_und_ohne_streichpreis() -> None:
    angebote = nach_titel(quellen.kaufland(lies("kaufland.html")))

    assert angebote["Amaryllis"].streichpreis is None
    gans = angebote["Ungar./poln. Gänsebrust"]
    assert (gans.grundpreis, gans.grundeinheit) == (Decimal("16.99"), "kg")


def test_kaufland_ohne_daten_ist_ein_fehler() -> None:
    with pytest.raises(quellen.SeiteUnlesbar, match="Kaufland"):
        quellen.kaufland("<html></html>")


# --- Netto -------------------------------------------------------------------


def test_netto_liest_karte_mit_streichpreis() -> None:
    rotkohl = nach_titel(quellen.netto(lies("netto.html")))["HARVEST BEST Delikatess Rotkohl"]

    assert rotkohl.kette is Kette.NETTO
    assert rotkohl.preis == Decimal("0.99")
    assert rotkohl.streichpreis == Decimal("1.19")
    assert rotkohl.streichpreis_art == "statt"
    assert (rotkohl.grundpreis, rotkohl.grundeinheit) == (Decimal("1.52"), "kg")
    assert rotkohl.gueltig_von == date(2026, 12, 14)
    assert rotkohl.gueltig_bis == date(2026, 12, 19)


def test_netto_uvp_ist_ein_streichpreis_mit_eigener_art() -> None:
    eis = nach_titel(quellen.netto(lies("netto.html")))["Mövenpick Eisschale"]

    assert eis.streichpreis == Decimal("3.99")
    assert eis.streichpreis_art == "UVP"
    assert (eis.grundpreis, eis.grundeinheit) == (Decimal("1.99"), "l")


def test_netto_pro_kg() -> None:
    braten = nach_titel(quellen.netto(lies("netto.html")))[
        "Frischer Wildschweinrollbraten natur aus der Keule"
    ]

    assert braten.preis == Decimal("14.99")
    assert (braten.grundpreis, braten.grundeinheit) == (Decimal("14.99"), "kg")


def test_netto_gilt_nur_an_einem_tag() -> None:
    ente = nach_titel(quellen.netto(lies("netto.html")))["Frische Barbarie Ente"]

    assert ente.gueltig_von == ente.gueltig_bis == date(2026, 12, 19)


def test_netto_app_preis() -> None:
    kaffee = nach_titel(quellen.netto(lies("netto.html")))["Mövenpick Kaffee"]

    assert kaffee.preis == Decimal("5.88")
    assert kaffee.bedingung == "Netto-App"
    assert kaffee.streichpreis is None
    assert (kaffee.grundpreis, kaffee.grundeinheit) == (Decimal("11.76"), "kg")


def test_netto_gleiches_angebot_auf_zwei_seiten_kommt_einmal() -> None:
    angebote = quellen.netto(lies("netto.html") + lies("netto.html"))

    assert len(angebote) == len({a.kennung for a in angebote})


def test_netto_ohne_karten_ist_ein_fehler() -> None:
    with pytest.raises(quellen.SeiteUnlesbar, match="Netto"):
        quellen.netto("<html></html>")


def test_netto_unterseiten_ohne_nonfood() -> None:
    seite = """<nav><a href="/angebote/">Angebote</a><a href="/angebote/spar-stars/">Spar</a>
    <a href="/angebote/nonfood/">Nonfood</a><a href="/angebote/hammer-freitag/">Freitag</a>
    <a href="/angebote/spar-stars/">doppelt</a><a href="/prospekte/">Prospekte</a></nav>"""

    assert quellen.netto_unterseiten(seite) == [
        "https://netto.de/angebote/spar-stars/",
        "https://netto.de/angebote/hammer-freitag/",
    ]


def test_marke_wird_getrennt_gefuehrt() -> None:
    aldi = nach_titel(quellen.aldi_nord(lies("aldi_nord.html")))
    kaufland = nach_titel(quellen.kaufland(lies("kaufland.html")))

    assert aldi["PRÉSIDENT Meersalzbutter"].marke == "PRÉSIDENT"
    assert aldi["PRÉSIDENT Meersalzbutter"].produkt == "Meersalzbutter"
    assert aldi["Mentos"].marke is None
    assert kaufland["WILTMANN Leber-Pastete"].marke == "WILTMANN"
    assert kaufland["Amaryllis"].marke is None
