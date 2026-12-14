"""Reine Fachlogik - keine Datenbank, keine Fixtures, Millisekunden.

Zuordnung (welches Angebot gehoert zu welchem Eintrag?) und Empfehlung (wo
spart der Einkauf am meisten?).
"""

from __future__ import annotations

import dataclasses
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal

import pytest

from homepi_einkaufsliste.dienst import (
    Angebot,
    Begriff,
    Kette,
    MeldungErledigt,
    Posten,
    empfehle,
    normalisiere,
    passt,
    pruefe_entscheidbar,
    schluessel,
    suchbegriff,
    uebernimm,
    zeitpunkt,
    zusammenfuehren,
)
from homepi_einkaufsliste.grundstock import GRUNDSTOCK

TAG = date(2026, 12, 17)
MILCH = Begriff("Milch", ("Vollmilch", "H-Milch"), ("Buttermilch", "Scheuermilch"))
BIER = Begriff("Bier", ("Pils", "Pilsner", "Weizen", "Radler"))


def angebot(
    titel: str,
    preis: str,
    streichpreis: str | None = None,
    *,
    kette: Kette = Kette.ALDI_NORD,
    grundpreis: str | None = None,
    von: date = date(2026, 12, 14),
    bis: date = date(2026, 12, 19),
) -> Angebot:
    return Angebot(
        kette=kette,
        kennung=f"{kette}-{titel}-{preis}",
        titel=titel,
        menge="",
        preis=Decimal(preis),
        streichpreis=Decimal(streichpreis) if streichpreis else None,
        streichpreis_art="statt" if streichpreis else None,
        grundpreis=Decimal(grundpreis) if grundpreis else None,
        grundeinheit="kg" if grundpreis else None,
        bedingung=None,
        gueltig_von=von,
        gueltig_bis=bis,
        bild=None,
        link=None,
    )


def posten(text: str, anzahl: int = 1) -> Posten:
    return Posten(id=text, text=text, anzahl=anzahl)


# --- Text --------------------------------------------------------------------


def test_normalisiere_fasst_leerzeichen_zusammen() -> None:
    assert normalisiere("  Zwei   Woerter ") == "Zwei Woerter"


def test_schluessel_ignoriert_gross_klein_und_umlaute() -> None:
    assert schluessel(" Hähnchen  BRUST ") == schluessel("hahnchen brust")


# --- Zuordnung ---------------------------------------------------------------


@pytest.mark.parametrize(
    "produkt",
    ["Frische Vollmilch 3,5 %", "Weidemilch", "H-Milch 1,5 %", "MILCH fettarm", "Bio-Milch"],
)
def test_milch_passt(produkt: str) -> None:
    assert passt(MILCH, produkt)


@pytest.mark.parametrize(
    "produkt",
    ["Milchschokolade", "Buttermilch", "MOC Scheuermilch", "Milchreis"],
)
def test_milch_passt_nicht(produkt: str) -> None:
    """Das Grundwort entscheidet: Milchschokolade ist Schokolade."""
    assert not passt(MILCH, produkt)


@pytest.mark.parametrize(
    "produkt", ["Krombacher Pils", "Weizenbier", "Radeberger Pilsner", "Erdinger Weizen", "Bier"]
)
def test_alle_biere_passen(produkt: str) -> None:
    assert passt(BIER, produkt)


def test_bierschinken_ist_kein_bier() -> None:
    assert not passt(BIER, "Bierschinken")


def test_mehrzahl_passt() -> None:
    assert passt(Begriff("Banane"), "Chiquita Bananen")
    assert passt(Begriff("Zwiebel"), "Gemüsezwiebeln")


def test_kurze_woerter_passen_nicht_als_wortende() -> None:
    """Sonst wird 'Brei' zum 'Ei'."""
    assert not passt(Begriff("Ei"), "Grießbrei")
    assert passt(Begriff("Ei"), "Ei")


def test_mehrere_woerter_muessen_alle_vorkommen() -> None:
    cola = Begriff("Coca Cola")

    assert passt(cola, "Coca- Cola, Fanta oder Sprite")
    assert not passt(cola, "Pepsi Cola")


def test_suchbegriff_findet_bekannten_begriff() -> None:
    assert suchbegriff(" milch ", [MILCH, BIER]) is MILCH


def test_suchbegriff_ueber_unterbegriff_wird_enger() -> None:
    """Wer 'H-Milch' schreibt, will H-Milch - nicht jede Milch."""
    begriff = suchbegriff("H-Milch", [MILCH])

    assert begriff.name == "H-Milch"
    assert passt(begriff, "H-Milch 1,5 %")
    assert not passt(begriff, "Frische Vollmilch")
    assert not passt(begriff, "H-Buttermilch")


def test_freitext_ohne_begriff() -> None:
    begriff = suchbegriff("Nutella", [MILCH])

    assert begriff == Begriff("Nutella", freitext=True)
    assert passt(begriff, "NUTELLA Nuss-Nougat-Creme")


def test_grundstock_ist_eindeutig_und_gross_genug() -> None:
    namen = [schluessel(b.name) for b in GRUNDSTOCK]

    assert len(namen) >= 30
    assert len(namen) == len(set(namen))


def test_grundstock_milch_und_bier() -> None:
    begriffe = {b.name: b for b in GRUNDSTOCK}

    assert passt(begriffe["Milch"], "H-Milch")
    assert not passt(begriffe["Milch"], "Milchschokolade")
    # Das Grundwort allein reicht hier nicht - der Ausschluss faengt es.
    assert not passt(begriffe["Milch"], "MILKA Alpenmilch Schokolade")
    assert passt(begriffe["Bier"], "Krombacher Pils")


# --- Empfehlung --------------------------------------------------------------


def test_rangliste_nach_ersparnis_in_euro() -> None:
    """Ein Kasten Bier mit 10 EUR Ersparnis schlaegt fuenf Artikel mit je 1 EUR."""
    angebote = [
        angebot("Pils Kasten", "10.99", "20.99", kette=Kette.KAUFLAND),
        angebot("Vollmilch", "0.89", "1.89", kette=Kette.ALDI_NORD),
        angebot("Butter", "1.49", "2.49", kette=Kette.ALDI_NORD),
        angebot("Eier", "1.99", "2.99", kette=Kette.ALDI_NORD),
    ]
    liste = [posten("Bier"), posten("Milch"), posten("Butter"), posten("Eier")]

    ergebnis = empfehle(liste, angebote, [MILCH, BIER], set(), TAG)

    assert [w.kette for w in ergebnis.rangliste] == [Kette.KAUFLAND, Kette.ALDI_NORD]
    assert ergebnis.rangliste[0].ersparnis == Decimal("10.00")
    assert ergebnis.rangliste[1].ersparnis == Decimal("3.00")
    assert ergebnis.empfohlen is Kette.KAUFLAND


def test_anzahl_vervielfacht_die_ersparnis() -> None:
    ergebnis = empfehle(
        [posten("Milch", anzahl=3)], [angebot("Vollmilch", "0.89", "1.19")], [MILCH], set(), TAG
    )

    treffer = ergebnis.rangliste[0].treffer[0]
    assert treffer.ersparnis == Decimal("0.90")
    assert ergebnis.rangliste[0].ersparnis == Decimal("0.90")


def test_mehrere_angebote_einer_kette_der_niedrigste_grundpreis_zaehlt() -> None:
    angebote = [
        angebot("Vollmilch klein", "0.79", "0.99", grundpreis="1.58"),
        angebot("Vollmilch gross", "1.09", "1.59", grundpreis="1.09"),
    ]

    ergebnis = empfehle([posten("Milch")], angebote, [MILCH], set(), TAG)

    treffer = ergebnis.rangliste[0].treffer
    assert [t.angebot.titel for t in treffer] == ["Vollmilch gross"]
    assert ergebnis.rangliste[0].ersparnis == Decimal("0.50")


def test_ohne_grundpreis_zaehlt_der_niedrigere_preis() -> None:
    angebote = [angebot("Vollmilch A", "1.09", "1.59"), angebot("Vollmilch B", "0.99", "1.09")]

    ergebnis = empfehle([posten("Milch")], angebote, [MILCH], set(), TAG)

    assert ergebnis.rangliste[0].treffer[0].angebot.titel == "Vollmilch B"


def test_penny_steht_ausserhalb_der_rangliste() -> None:
    angebote = [
        angebot("Vollmilch", "0.79", kette=Kette.PENNY),
        angebot("Vollmilch", "0.99", "1.19", kette=Kette.NETTO),
    ]

    ergebnis = empfehle([posten("Milch")], angebote, [MILCH], set(), TAG)

    assert [w.kette for w in ergebnis.rangliste] == [Kette.NETTO]
    assert [w.kette for w in ergebnis.ohne_rangliste] == [Kette.PENNY]
    assert ergebnis.ohne_rangliste[0].treffer[0].angebot.preis == Decimal("0.79")


def test_treffer_ohne_streichpreis_zaehlen_ohne_ersparnis() -> None:
    angebote = [
        angebot("Vollmilch", "0.99", None, kette=Kette.NETTO),
        angebot("Pils", "0.79", "0.99", kette=Kette.NETTO),
    ]

    ergebnis = empfehle([posten("Milch"), posten("Bier")], angebote, [MILCH, BIER], set(), TAG)

    wertung = ergebnis.rangliste[0]
    assert wertung.ersparnis == Decimal("0.20")
    assert wertung.ohne_ersparnis == 1
    milch = next(t for t in wertung.treffer if t.posten_text == "Milch")
    assert milch.ersparnis is None


def test_nur_angebote_des_einkaufstags_zaehlen() -> None:
    """Am Montag fuer Donnerstag planen: dann gelten die Donnerstagspreise."""
    angebote = [
        angebot("Vollmilch Montag", "0.79", "1.19", bis=date(2026, 12, 16)),
        angebot("Vollmilch Donnerstag", "0.99", "1.19", von=date(2026, 12, 17)),
    ]

    ergebnis = empfehle([posten("Milch")], angebote, [MILCH], set(), date(2026, 12, 17))

    assert [t.angebot.titel for t in ergebnis.rangliste[0].treffer] == ["Vollmilch Donnerstag"]


def test_bestaetigt_falsche_zuordnung_ist_ausgeschlossen() -> None:
    angebote = [angebot("Vollmilch Joghurt", "0.49", "0.99")]
    falsch = {(schluessel("Milch"), schluessel("Vollmilch Joghurt"))}

    ergebnis = empfehle([posten("Milch")], angebote, [MILCH], falsch, TAG)

    assert ergebnis.rangliste == ()
    assert ergebnis.ohne_treffer == ("Milch",)


def test_ohne_ersparnis_keine_empfehlung() -> None:
    ergebnis = empfehle([posten("Milch")], [angebot("Vollmilch", "0.99")], [MILCH], set(), TAG)

    assert ergebnis.empfohlen is None
    assert ergebnis.rangliste[0].ersparnis == Decimal("0")


def test_leere_liste() -> None:
    ergebnis = empfehle([], [angebot("Vollmilch", "0.99", "1.19")], [MILCH], set(), TAG)

    assert ergebnis.rangliste == ()
    assert ergebnis.ohne_rangliste == ()
    assert ergebnis.empfohlen is None


def test_treffer_nennen_den_begriff_fuer_die_meldung() -> None:
    ergebnis = empfehle(
        [posten("milch")], [angebot("Vollmilch", "0.99", "1.19")], [MILCH], set(), TAG
    )

    assert ergebnis.rangliste[0].treffer[0].begriff == "Milch"


def test_gleichstand_mehr_treffer_vorne() -> None:
    angebote = [
        angebot("Vollmilch", "0.99", "1.19", kette=Kette.ALDI_NORD),
        angebot("Vollmilch", "0.99", "1.09", kette=Kette.NETTO),
        angebot("Pils", "0.89", "0.99", kette=Kette.NETTO),
    ]

    ergebnis = empfehle([posten("Milch"), posten("Bier")], angebote, [MILCH, BIER], set(), TAG)

    assert [w.kette for w in ergebnis.rangliste] == [Kette.NETTO, Kette.ALDI_NORD]


# --- Offline: wer gewinnt? ---------------------------------------------------

JETZT = datetime(2026, 12, 17, 10, 0, tzinfo=UTC)


def test_juengere_aenderung_gewinnt() -> None:
    assert uebernimm(JETZT - timedelta(minutes=5), JETZT)
    assert not uebernimm(JETZT, JETZT - timedelta(minutes=5))


def test_erste_aenderung_gewinnt_immer() -> None:
    assert uebernimm(None, JETZT)


def test_gleichzeitig_gewinnt_der_bestand() -> None:
    assert not uebernimm(JETZT, JETZT)


def test_uhr_aus_der_zukunft_wird_gekappt() -> None:
    """Ein Geraet mit vorgehender Uhr wuerde sonst jede spaetere Aenderung schlagen."""
    assert zeitpunkt(JETZT + timedelta(days=1), JETZT) == JETZT
    assert zeitpunkt(JETZT - timedelta(hours=1), JETZT) == JETZT - timedelta(hours=1)


def test_zeitpunkt_ohne_zone_ist_utc() -> None:
    assert zeitpunkt(datetime(2026, 12, 17, 9, 0), JETZT) == datetime(
        2026, 12, 17, 9, 0, tzinfo=UTC
    )


def test_zusammenfuehren_je_feld() -> None:
    """Offline abgehakt, inzwischen hat jemand die Anzahl geaendert: beides bleibt."""
    frueher, spaeter = JETZT - timedelta(minutes=10), JETZT - timedelta(minutes=1)
    bestand = {"anzahl": spaeter, "erledigt": frueher}

    felder = zusammenfuehren(bestand, {"anzahl": 2, "erledigt": True}, JETZT - timedelta(minutes=5))

    assert felder == {"erledigt": True, "erledigt_stand": JETZT - timedelta(minutes=5)}


def test_zusammenfuehren_ohne_felder() -> None:
    assert zusammenfuehren({}, {}, JETZT) == {}


def test_nur_offene_meldungen_werden_entschieden() -> None:
    pruefe_entscheidbar("offen")
    with pytest.raises(MeldungErledigt):
        pruefe_entscheidbar("bestaetigt")


def test_marke_zaehlt_nicht_mit() -> None:
    """SALZBURGMILCH Bergkaese ist Kaese, nicht Milch."""
    kaese = angebot("SALZBURGMILCH Bergkäse", "1.99", "2.99")
    kaese = dataclasses.replace(kaese, marke="SALZBURGMILCH")

    ergebnis = empfehle([posten("Milch")], [kaese], [MILCH], set(), TAG)

    assert ergebnis.ohne_treffer == ("Milch",)
    assert kaese.produkt == "Bergkäse"


def test_freitext_findet_auch_die_marke() -> None:
    """Kaufland nennt "NUTELLA" als Marke und "Nuss-Nugat-Creme" als Produkt.
    Wer "Nutella" eintraegt, meint die Marke - am 14.12.2026 fehlte der
    Treffer deshalb."""
    nutella = angebot("NUTELLA Nuss-Nugat-Creme", "3.33", "5.79", kette=Kette.KAUFLAND)
    nutella = dataclasses.replace(nutella, marke="NUTELLA")

    ergebnis = empfehle([posten("Nutella")], [nutella], GRUNDSTOCK, set(), TAG)

    assert ergebnis.ohne_treffer == ()
    assert ergebnis.rangliste[0].treffer[0].angebot is nutella


def test_freitext_markenname_wie_bei_aldi() -> None:
    radeberger = angebot("RADEBERGER Pilsner", "9.99", "17.49")
    radeberger = dataclasses.replace(radeberger, marke="RADEBERGER")

    ergebnis = empfehle([posten("Radeberger")], [radeberger], GRUNDSTOCK, set(), TAG)

    assert ergebnis.ohne_treffer == ()


def test_unterbegriff_bleibt_beim_produkt() -> None:
    """Ein Unterbegriff ist ein Begriff, kein Freitext - die Marke zaehlt nicht."""
    kaese = angebot("SALZBURGMILCH Bergkäse", "1.99", "2.99")
    kaese = dataclasses.replace(kaese, marke="SALZBURGMILCH")

    ergebnis = empfehle([posten("Vollmilch")], [kaese], [MILCH], set(), TAG)

    assert ergebnis.ohne_treffer == ("Vollmilch",)


def test_suchbegriff_kennzeichnet_freitext() -> None:
    assert suchbegriff("Nutella", [MILCH]).freitext
    assert not suchbegriff("Milch", [MILCH]).freitext
    assert not suchbegriff("H-Milch", [MILCH]).freitext


def test_bei_bindestrich_zaehlt_der_letzte_teil() -> None:
    assert not passt(MILCH, "FERRERO Milch-Schnitte")
    assert passt(MILCH, "Bio-Milch")
    assert not passt(Begriff("Kaffee"), "Kaffee-Milch")


def test_weiches_trennzeichen_stoert_nicht() -> None:
    assert not passt(Begriff("Butter"), "BEST MOMENTS Butter\xadcroissants")
    assert normalisiere("Butter\xadcroissants") == "Buttercroissants"
