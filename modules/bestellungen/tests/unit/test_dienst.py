"""Reine Fachlogik - keine Datenbank, keine Fixtures, Millisekunden."""

from __future__ import annotations

import datetime as dt
import uuid

import pytest
from cryptography.fernet import Fernet

from homepi_bestellungen import dienst
from homepi_bestellungen.dienst import Bestand, BestandWare, Blatt, Ware

HEUTE = dt.date(2026, 12, 10)
UMGEBUNG = {"BESTELLUNGEN_SCHLUESSEL": Fernet.generate_key().decode()}


# ── Namen und Mengen ──────────────────────────────────────────────────────


def test_namen_werden_getrimmt_und_zusammengezogen() -> None:
    assert dienst.normalisiere("  Zwei   Woerter ") == "Zwei Woerter"


def test_vergleich_uebersieht_schreibweise() -> None:
    assert dienst.vergleich(" FLEISCHEREI  Groß ") == dienst.vergleich("Fleischerei gross")


@pytest.mark.parametrize(("menge", "text"), [(3, "3"), (0.5, "0,5"), (2.25, "2,25"), (10.0, "10")])
def test_menge_als_text(menge: float, text: str) -> None:
    assert dienst.menge_text(menge) == text


def test_dateiname_ohne_zeichen_die_dateisysteme_stoeren() -> None:
    assert dienst.dateiname('Hof/Gut "Süd"', HEUTE) == "Bestellung HofGut Süd 2026-12-10.pdf"


# ── Bestellen ─────────────────────────────────────────────────────────────


def test_ohne_menge_gibt_es_keine_bestellung() -> None:
    with pytest.raises(dienst.NichtsAusgewaehlt):
        dienst.pruefe_auswahl([0, 0])
    dienst.pruefe_auswahl([0, 0.5])


def test_ein_zweites_pdf_am_selben_tag_ist_dieselbe_bestellung() -> None:
    assert dienst.ist_dieselbe_bestellung(HEUTE, offen=True, heute=HEUTE)


def test_nach_dem_zuruecksetzen_beginnt_eine_neue() -> None:
    assert not dienst.ist_dieselbe_bestellung(HEUTE, offen=False, heute=HEUTE)


def test_vergessenes_zuruecksetzen_ueberschreibt_die_alte_bestellung_nicht() -> None:
    """Sonst waere die Bestellung der Vorwoche weg."""
    gestern = HEUTE - dt.timedelta(days=1)
    assert not dienst.ist_dieselbe_bestellung(gestern, offen=True, heute=HEUTE)


# ── Verschluesseln ────────────────────────────────────────────────────────


def test_zugangsdaten_hin_und_zurueck() -> None:
    schluessel = dienst.schluessel_aus(UMGEBUNG)
    geheim = dienst.verschluesseln({"kundennummer": "4711", "passwort": "süß"}, schluessel)

    assert "4711" not in geheim
    assert dienst.entschluesseln(geheim, schluessel) == {"kundennummer": "4711", "passwort": "süß"}


def test_ohne_schluessel_wird_nichts_abgelegt() -> None:
    with pytest.raises(dienst.SchluesselFehlt, match="BESTELLUNGEN_SCHLUESSEL"):
        dienst.schluessel_aus({})


def test_unbrauchbarer_schluessel_wird_gemeldet() -> None:
    with pytest.raises(dienst.SchluesselFehlt, match="gültig"):
        dienst.verschluesseln({}, b"zu kurz")


def test_vertauschter_schluessel_sieht_nicht_wie_falsche_daten_aus() -> None:
    geheim = dienst.verschluesseln({"a": "b"}, dienst.schluessel_aus(UMGEBUNG))
    with pytest.raises(dienst.SchluesselPasstNicht):
        dienst.entschluesseln(geheim, Fernet.generate_key())


# ── Excel-Blaetter deuten ─────────────────────────────────────────────────


def blatt(*zeilen: tuple[object, ...], name: str = "Irgendein Händler") -> Blatt:
    return Blatt(name=name, zeilen=zeilen)


def test_der_verkaeufer_heisst_wie_das_blatt() -> None:
    """Kein Name ist vorgegeben - es gilt, was in der Datei steht."""
    d = dienst.deute(blatt(("Produkt",), ("Salz",), name="  Nie  gehört GmbH "))
    assert d.verkaeufer == "Nie gehört GmbH"


def test_produkt_und_verpackung_aus_den_spalten() -> None:
    d = dienst.deute(
        blatt(("Produkt", "Verpackungsgröße", "Menge"), ("Salz", "Kilo", 3), ("Dill", "Bund", None))
    )
    assert d.waren == (Ware("Salz", "Kilo"), Ware("Dill", "Bund"))
    assert d.kundennummer == ""
    assert d.hinweise == ()


def test_spalten_duerfen_anders_heissen_und_anders_stehen() -> None:
    d = dienst.deute(
        blatt(
            ("Unsere Liste", None, None, None),
            (None, None, None, None),
            ("Anzahl", "Einheit", "Artikel", None),
            (2, "Kiste", "Wasser", None),
        )
    )
    assert d.waren == (Ware("Wasser", "Kiste"),)


def test_kundennummer_rechts_neben_der_beschriftung() -> None:
    d = dienst.deute(blatt(("Produkt", "Verpackungsgröße", "Menge", "Kndr:", 12345), ("Salz",)))
    assert d.kundennummer == "12345"
    assert d.hinweise == ()


@pytest.mark.parametrize(
    "zelle", ["Kundennummer: X9", "Kd.-Nr. X9", "KdNr: X9", "Kunden-Nr.: X9", "Kundennr X9"]
)
def test_kundennummer_in_derselben_zelle(zelle: str) -> None:
    assert dienst.deute(blatt((zelle,), ("Produkt",), ("Salz",))).kundennummer == "X9"


def test_kundennummer_darunter() -> None:
    d = dienst.deute(blatt(("Produkt", "Menge", "Kundennummer"), ("Salz", 1, "A-7")))
    assert d.kundennummer == "A-7"


def test_kundennummer_unter_der_liste_wird_kein_produkt() -> None:
    d = dienst.deute(blatt(("Produkt",), ("Salz",), ("Kundennummer: 5",)))
    assert d.waren == (Ware("Salz", ""),)
    assert d.kundennummer == "5"


def test_ohne_ueberschrift_gelten_die_ersten_spalten() -> None:
    d = dienst.deute(blatt(("Salz", "Kilo"), ("Dill", "Bund")))
    assert d.waren == (Ware("Salz", "Kilo"), Ware("Dill", "Bund"))
    assert any("Überschrift" in h for h in d.hinweise)


def test_leere_und_doppelte_zeilen_fallen_weg() -> None:
    d = dienst.deute(
        blatt(
            ("Produkt", "Verpackung"), ("Salz", "Kilo"), (None, "Kilo"), (" ", ""), ("salz", "kilo")
        )
    )
    assert d.waren == (Ware("Salz", "Kilo"),)


def test_dasselbe_produkt_in_zwei_packungen_bleibt_zweimal() -> None:
    d = dienst.deute(blatt(("Produkt", "Verpackung"), ("Milch", "Kiste"), ("Milch", "Liter")))
    assert len(d.waren) == 2


def test_zahlen_und_daten_werden_lesbar() -> None:
    d = dienst.deute(
        blatt(
            ("Produkt", "Verpackung"), (4711, 2.5), ("Wein", 6.0), ("Ei", dt.datetime(2026, 5, 10))
        )
    )
    assert d.waren == (Ware("4711", "2,5"), Ware("Wein", "6"), Ware("Ei", "10.05.2026"))


def test_was_daneben_steht_wird_gemeldet_statt_verschluckt() -> None:
    d = dienst.deute(blatt(("Produkt", "Menge", "Preis"), ("Salz", 1, 2.99)))
    assert any("daneben" in h for h in d.hinweise)
    assert "2,99" not in " ".join(d.hinweise)


def test_ein_leeres_blatt_mit_ueberschrift_ist_ein_verkaeufer() -> None:
    d = dienst.deute(blatt(("Produkt", "Menge")))
    assert d.waren == ()
    assert dienst.ist_leer(blatt((None, None))) and not dienst.ist_leer(blatt(("Produkt",)))


# ── Abgleich mit dem, was schon da ist ────────────────────────────────────


def test_neuer_verkaeufer_neue_waren() -> None:
    (plan,) = dienst.abgleich([dienst.deute(blatt(("Produkt",), ("Salz",)))], [])
    assert plan.verkaeufer_id is None
    assert plan.neu == (Ware("Salz", ""),)


def test_vorhandenes_bleibt_und_wird_nicht_doppelt() -> None:
    vid = uuid.uuid4()
    bestand = Bestand(
        vid, "irgendein händler", "7", False, (BestandWare(uuid.uuid4(), Ware("SALZ", "")),)
    )
    (plan,) = dienst.abgleich(
        [dienst.deute(blatt(("Produkt", "Kndr: 5"), ("Salz",), ("Dill",)))], [bestand]
    )
    assert plan.verkaeufer_id == vid
    assert plan.neu == (Ware("Dill", ""),)
    assert plan.vorhanden == 1
    assert plan.kundennummer == "", "eine eingetragene Kundennummer wird nicht ueberschrieben"


def test_entferntes_wird_wieder_aufgenommen() -> None:
    vid, pid = uuid.uuid4(), uuid.uuid4()
    bestand = Bestand(
        vid, "Irgendein Händler", "", True, (BestandWare(pid, Ware("Salz", ""), geloescht=True),)
    )
    (plan,) = dienst.abgleich([dienst.deute(blatt(("Produkt",), ("Salz",)))], [bestand])
    assert plan.verkaeufer_id == vid
    assert plan.wieder == (pid,)
    assert plan.neu == ()


def test_der_lebende_verkaeufer_geht_dem_entfernten_vor() -> None:
    tot, lebt = uuid.uuid4(), uuid.uuid4()
    (plan,) = dienst.abgleich(
        [dienst.deute(blatt(("Produkt",)))],
        [
            Bestand(lebt, "Irgendein Händler", "", False, ()),
            Bestand(tot, "Irgendein Händler", "", True, ()),
        ],
    )
    assert plan.verkaeufer_id == lebt


def test_zwei_blaetter_gleichen_namens_sind_ein_verkaeufer() -> None:
    plaene = dienst.abgleich(
        [
            dienst.deute(blatt(("Produkt",), ("Salz",), name="Hof")),
            dienst.deute(blatt(("Produkt",), ("Dill",), ("Salz",), name="HOF ")),
        ],
        [],
    )
    assert len(plaene) == 1
    assert {w.name for w in plaene[0].neu} == {"Salz", "Dill"}


def test_dasselbe_produkt_gibt_es_nur_einmal() -> None:
    dienst.pruefe_neu(Ware("Milch", "Liter"), [Ware("Milch", "Kiste")])
    with pytest.raises(dienst.NameVergeben, match="milch"):
        dienst.pruefe_neu(Ware("milch", "kiste"), [Ware("Milch", "Kiste")])


def test_eine_bestellung_gehoert_zu_ihrem_verkaeufer() -> None:
    eine = uuid.uuid4()
    dienst.pruefe_zugehoerig(eine, eine)
    with pytest.raises(dienst.BestellungUnbekannt):
        dienst.pruefe_zugehoerig(eine, uuid.uuid4())
