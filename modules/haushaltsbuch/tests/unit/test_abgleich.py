"""Buchungen zuordnen und den Monat gegen den Plan stellen - ohne Datenbank."""

from __future__ import annotations

import datetime as dt
import uuid
from decimal import Decimal

import pytest

from homepi_haushaltsbuch import abgleich
from homepi_haushaltsbuch.abgleich import Art, BuchungSicht, RegelSicht
from homepi_haushaltsbuch.dienst import KategorieSicht, PostenSicht
from homepi_haushaltsbuch.einlesen import RoheBuchung

KONTO = uuid.uuid4()
BANK = uuid.uuid4()
ESSEN = KategorieSicht(uuid.uuid4(), "Essen", False)
FREIZEIT = KategorieSicht(uuid.uuid4(), "Freizeit", False)
WOHNEN = KategorieSicht(uuid.uuid4(), "Wohnen", False)
SPAREN = KategorieSicht(uuid.uuid4(), "Sparen", True)
KATEGORIEN = (ESSEN, FREIZEIT, WOHNEN, SPAREN)


def posten(
    name: str,
    betrag: str,
    *,
    art: str = "ausgabe",
    tag: int | None = None,
    kategorie: KategorieSicht = WOHNEN,
    intervall: int = 1,
    monat: int = 1,
) -> PostenSicht:
    return PostenSicht(
        id=uuid.uuid4(),
        name=name,
        art=art,
        betrag=Decimal(betrag),
        intervall_monate=intervall,
        faelligkeitsmonat=monat,
        abbuchungstag=tag,
        konto_id=KONTO,
        kategorie_id=kategorie.id,
        variabel=False,
        aktiv=True,
    )


MIETE = posten("Miete", "1240.00", tag=1)
GEHALT = posten("Gehalt", "5800.00", art="einnahme", tag=16)
SPARPLAN = posten("Sparplan", "500.00", tag=2, kategorie=SPAREN)
VERSICHERUNG = posten("Kfz", "486.20", intervall=12, monat=1)
POSTEN = (MIETE, GEHALT, SPARPLAN, VERSICHERUNG)


def roh(betrag: str, name: str = "", **weiter: object) -> RoheBuchung:
    tag = weiter.pop("tag", dt.date(2026, 12, 5))
    return RoheBuchung(tag=tag, betrag=Decimal(betrag), name=name, **weiter)  # type: ignore[arg-type]


def zuordnen(
    buchung: RoheBuchung, regeln: tuple[RegelSicht, ...] = (), eigene: frozenset[str] = frozenset()
) -> abgleich.Zuordnung:
    return abgleich.zuordnen(buchung, regeln, POSTEN, KATEGORIEN, eigene)


# ------------------------------------------------------------- Zuordnung


def test_glaeubiger_id_schlaegt_alles_andere() -> None:
    regel = RegelSicht(uuid.uuid4(), "glaeubiger", "DE98ZZZ1", "", posten_id=MIETE.id)
    ergebnis = zuordnen(roh("-1240.00", "REWE", glaeubiger_id="DE98ZZZ1"), (regel,))

    assert ergebnis == abgleich.Zuordnung(Art.GLAEUBIGER, MIETE.kategorie_id, MIETE.id)


def test_glaeubiger_regel_mit_mandat_greift_nur_beim_passenden_mandat() -> None:
    regel = RegelSicht(uuid.uuid4(), "glaeubiger", "DE98ZZZ1", "M-1", posten_id=MIETE.id)

    assert zuordnen(roh("-5", glaeubiger_id="DE98ZZZ1", mandat="M-2"), (regel,)).art is Art.OFFEN
    assert (
        zuordnen(roh("-5", glaeubiger_id="DE98ZZZ1", mandat="M-1"), (regel,)).art is Art.GLAEUBIGER
    )


def test_textregel_unabhaengig_von_gross_und_kleinschreibung() -> None:
    regel = RegelSicht(uuid.uuid4(), "text", "kino am", "", kategorie_id=FREIZEIT.id)

    ergebnis = zuordnen(roh("-38", "KINO AM MARKT"), (regel,))

    assert ergebnis == abgleich.Zuordnung(Art.REGEL, FREIZEIT.id, None)


def test_ibanregel() -> None:
    regel = RegelSicht(uuid.uuid4(), "iban", "DE11", "", kategorie_id=FREIZEIT.id)

    assert zuordnen(roh("-10", iban="DE11"), (regel,)).art is Art.REGEL


def test_ueberweisung_auf_eigenes_konto_ist_umbuchung() -> None:
    ergebnis = zuordnen(
        roh("-300", "Ich selbst", iban="DE02EIGEN"), eigene=frozenset({"DE02EIGEN"})
    )

    assert ergebnis == abgleich.Zuordnung(Art.UMBUCHUNG, None, None)


def test_betrag_und_tag_eines_postens_ergeben_vermutlich() -> None:
    ergebnis = zuordnen(roh("-1240.00", "Hausverwaltung Nord", tag=dt.date(2026, 12, 2)))

    assert ergebnis == abgleich.Zuordnung(Art.VERMUTLICH, WOHNEN.id, MIETE.id)


def test_einnahme_passt_nicht_auf_ausgabeposten_gleicher_hoehe() -> None:
    ergebnis = zuordnen(roh("1240.00", "Erstattung", tag=dt.date(2026, 12, 1)))

    assert ergebnis.posten_id is None


def test_betrag_ausserhalb_der_toleranz_passt_nicht() -> None:
    assert zuordnen(roh("-1300.00", tag=dt.date(2026, 12, 1))).art is Art.OFFEN


def test_tag_zu_weit_weg_passt_nicht() -> None:
    assert zuordnen(roh("-1240.00", tag=dt.date(2026, 12, 15))).art is Art.OFFEN


def test_haendlerliste_findet_die_kategorie_mit_passendem_namen() -> None:
    ergebnis = zuordnen(roh("-63.40", "REWE Markt GmbH"))

    assert ergebnis == abgleich.Zuordnung(Art.HAENDLER, ESSEN.id, None)


def test_haendlerliste_ohne_passende_kategorie_bleibt_offen() -> None:
    # Es gibt keine Kategorie "Mobilität" in diesem Haushalt.
    assert zuordnen(roh("-71.20", "ARAL Tankstelle")).art is Art.OFFEN


def test_haendler_trifft_nur_ganze_woerter() -> None:
    # "dm" steckt in "Admiral", ist dort aber keine Drogerie.
    assert abgleich.haendler_kategorie("Admiral Versand", ("Konsum",)) is None
    assert abgleich.haendler_kategorie("DM-Drogerie Markt", ("Konsum",)) == "Konsum"


# -------------------------------------------------------------- Monat


def buchung(
    betrag: str,
    tag: int,
    *,
    art: Art = Art.OFFEN,
    kategorie: KategorieSicht | None = None,
    p: PostenSicht | None = None,
) -> BuchungSicht:
    return BuchungSicht(
        id=uuid.uuid4(),
        bankkonto_id=BANK,
        tag=dt.date(2026, 12, tag),
        betrag=Decimal(betrag),
        name="x",
        zuordnung=art,
        kategorie_id=kategorie.id if kategorie else (p.kategorie_id if p else None),
        posten_id=p.id if p else None,
    )


BUCHUNGEN = (
    buchung("5800.00", 16, art=Art.VERMUTLICH, p=GEHALT),
    buchung("-1240.00", 1, art=Art.GLAEUBIGER, p=MIETE),
    buchung("-452.00", 10, art=Art.HAENDLER, kategorie=ESSEN),
    buchung("-236.00", 12, art=Art.REGEL, kategorie=FREIZEIT),
    buchung("-20.00", 13),
    buchung("-300.00", 14, art=Art.UMBUCHUNG),
)
BUDGETS = {ESSEN.id: Decimal("700"), FREIZEIT.id: Decimal("200")}


def stand(
    heute: dt.date = dt.date(2026, 12, 17), buchungen: tuple[BuchungSicht, ...] = BUCHUNGEN
) -> abgleich.Monatsstand:
    return abgleich.monatsstand(2026, 12, heute, buchungen, BUDGETS, KATEGORIEN, POSTEN)


def test_fortschritt_des_laufenden_monats() -> None:
    s = stand()
    assert (s.tag, s.tage, s.fortschritt) == (17, 31, 55)


def test_vergangener_monat_ist_ganz_vorbei() -> None:
    assert stand(heute=dt.date(2027, 2, 1)).fortschritt == 100


def test_einnahmen_ohne_umbuchung() -> None:
    s = stand()
    assert s.einnahmen_ist == Decimal("5800.00")
    assert s.einnahmen_plan == Decimal("5800.00")


def test_alltag_ohne_feste_posten_und_ohne_umbuchung() -> None:
    s = stand()
    # 452 Essen + 236 Freizeit + 20 offen - Miete und Umbuchung zählen nicht.
    assert s.alltag_ist == Decimal("708.00")
    assert s.alltag_budget == Decimal("900")


def test_kategorie_ueber_budget_ist_drueber() -> None:
    freizeit = next(k for k in stand().kategorien if k.name == "Freizeit")
    assert freizeit.status == "drueber"
    assert freizeit.anteil == 118


def test_kategorie_schneller_als_der_monat_ist_zuegig() -> None:
    essen = next(k for k in stand().kategorien if k.name == "Essen")
    # 452 / 700 = 65 % bei 55 % Monat.
    assert essen.status == "zuegig"
    assert essen.prognose == Decimal("824.24")


def test_offene_buchungen_stehen_unter_ohne_kategorie() -> None:
    s = stand()
    ohne = next(k for k in s.kategorien if k.kategorie_id is None)
    assert ohne.ist == Decimal("20.00")
    assert ohne.status == "ohne_budget"
    assert s.offene_buchungen == 1


def test_kategorie_mit_budget_erscheint_auch_ohne_ausgaben() -> None:
    s = stand(buchungen=())
    assert {k.name for k in s.kategorien} == {"Essen", "Freizeit"}
    assert not s.hat_buchungen


def test_feste_posten_des_monats_mit_status() -> None:
    feste = {f.name: f for f in stand().feste}

    assert feste["Miete"].status == "gebucht"
    assert feste["Sparplan"].status == "offen"
    assert feste["Sparplan"].tag == 2
    # Jährlich im Januar - im Dezember nicht fällig.
    assert "Kfz" not in feste
    # Einnahmen gehören nicht zu den festen Ausgaben.
    assert "Gehalt" not in feste


def test_abweichender_betrag_wird_markiert() -> None:
    teurer = (buchung("-1300.00", 1, art=Art.HAND, p=MIETE),)
    assert (
        next(f for f in stand(buchungen=teurer).feste if f.name == "Miete").status == "abweichend"
    )


def test_frei_am_monatsende() -> None:
    s = stand()
    # 5800 - (1240 + 500) - 900 Budget
    assert s.frei_plan == Decimal("3160.00")
    assert s.sparquote == Decimal("8.6")


def test_ohne_zahlen_entfernt_jeden_eurobetrag_und_behaelt_anteile() -> None:
    leer = abgleich.ohne_zahlen(stand())

    assert leer.einnahmen_ist is None
    assert leer.frei_plan is None
    assert all(k.ist is None and k.budget is None and k.prognose is None for k in leer.kategorien)
    assert all(f.plan is None and f.gebucht is None for f in leer.feste)
    assert next(k for k in leer.kategorien if k.name == "Freizeit").anteil == 118
    text = leer.model_dump_json()
    assert "1240" not in text and "5800" not in text


@pytest.mark.parametrize(("monat", "tage"), [(2, 28), (12, 31), (4, 30)])
def test_monatslaenge(monat: int, tage: int) -> None:
    s = abgleich.monatsstand(2026, monat, dt.date(2030, 1, 1), (), {}, KATEGORIEN, POSTEN)
    assert s.tage == tage


# -------------------------------------------------------- Import-Entscheide

A, B = uuid.uuid4(), uuid.uuid4()
VORHANDEN = ((A, "DE02AAA"), (B, ""))


def test_gewaehltes_konto_gewinnt() -> None:
    assert abgleich.kontowahl(B, "DE02AAA", VORHANDEN) == B


def test_konto_wird_an_der_iban_erkannt() -> None:
    assert abgleich.kontowahl(None, "DE02AAA", VORHANDEN) == A


def test_unbekannte_iban_heisst_neues_konto() -> None:
    assert abgleich.kontowahl(None, "DE99NEU", VORHANDEN) is None


def test_ohne_iban_und_ohne_wahl_ist_ein_fehler() -> None:
    with pytest.raises(abgleich.KontoNichtErkannt, match="IBAN"):
        abgleich.kontowahl(None, None, VORHANDEN)


def test_gewaehltes_konto_muss_es_geben() -> None:
    with pytest.raises(abgleich.KontoNichtErkannt):
        abgleich.kontowahl(uuid.uuid4(), None, VORHANDEN)


def test_neuerer_kontostand_ersetzt_den_alten() -> None:
    assert abgleich.saldo_uebernehmen(dt.date(2026, 12, 1), dt.date(2026, 12, 17))
    assert abgleich.saldo_uebernehmen(None, dt.date(2026, 12, 17))
    assert not abgleich.saldo_uebernehmen(dt.date(2026, 12, 17), dt.date(2026, 12, 1))
    assert not abgleich.saldo_uebernehmen(dt.date(2026, 12, 17), None)


def test_regel_aus_glaeubiger_nimmt_das_mandat_mit() -> None:
    b = BuchungSicht(
        uuid.uuid4(),
        BANK,
        dt.date(2026, 12, 1),
        Decimal("-5"),
        "Telekom",
        Art.OFFEN,
        glaeubiger_id="DE98",
        mandat="M1",
    )

    regel = abgleich.regel_aus(b, "glaeubiger")

    assert (regel.feld, regel.muster, regel.mandat) == ("glaeubiger", "DE98", "M1")


def test_regel_aus_text_nimmt_den_namen() -> None:
    b = BuchungSicht(
        uuid.uuid4(), BANK, dt.date(2026, 12, 1), Decimal("-5"), "  Kino am Markt ", Art.OFFEN
    )

    assert abgleich.regel_aus(b, "text").muster == "Kino am Markt"


def test_regel_ohne_merkmal_ist_ein_fehler() -> None:
    b = BuchungSicht(uuid.uuid4(), BANK, dt.date(2026, 12, 1), Decimal("-5"), "Bar", Art.OFFEN)

    with pytest.raises(abgleich.RegelOhneMerkmal, match="Gläubiger-ID"):
        abgleich.regel_aus(b, "glaeubiger")


def test_kontoname_aus_der_iban_und_eindeutig() -> None:
    assert abgleich.kontoname("DE02120300000000202051", []) == "Konto …2051"
    assert abgleich.kontoname("DE02120300000000202051", ["Konto …2051"]) == "Konto …2051 (2)"


def test_von_hand_mit_posten_bringt_dessen_kategorie() -> None:
    assert abgleich.von_hand(None, MIETE.id, KATEGORIEN, POSTEN) == abgleich.Zuordnung(
        Art.HAND, WOHNEN.id, MIETE.id
    )


def test_von_hand_ohne_alles_heisst_automatik() -> None:
    assert abgleich.von_hand(None, None, KATEGORIEN, POSTEN) is None


def test_von_hand_mit_unbekannter_kategorie() -> None:
    from homepi_haushaltsbuch.dienst import KategorieUnbekannt

    with pytest.raises(KategorieUnbekannt):
        abgleich.von_hand(uuid.uuid4(), None, KATEGORIEN, POSTEN)
