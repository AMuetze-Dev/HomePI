"""Umsätze aus Enable Banking übersetzen - ohne Netz und ohne Datenbank.

Die Beispiele folgen der Enable-Banking-Referenz: Beträge ohne Vorzeichen,
die Richtung steht in ``credit_debit_indicator``. Namen sind erfunden.
"""

from __future__ import annotations

import datetime as dt
from decimal import Decimal

import pytest

from homepi_haushaltsbuch import psd2
from homepi_haushaltsbuch.einlesen import RoheBuchung

UTC = dt.UTC


def umsatz(**ueber: object) -> dict[str, object]:
    roh: dict[str, object] = {
        "entry_reference": "2026121200001",
        "transaction_amount": {"currency": "EUR", "amount": "39.95"},
        "credit_debit_indicator": "DBIT",
        "status": "BOOK",
        "booking_date": "2026-12-12",
        "value_date": "2026-12-12",
        "creditor": {"name": "Telekom Deutschland GmbH"},
        "creditor_account": {"iban": "DE12 5001 0517 0648 4898 90"},
        "debtor": {"name": "Erika Beispiel"},
        "debtor_account": {"iban": "DE02120300000000202051"},
        "remittance_information": [
            "Festnetz 12/26",
            "EREF+123 MREF+MR-4711 CRED+DE98ZZZ09999999999",
        ],
    }
    roh.update(ueber)
    return roh


# ------------------------------------------------------------- ein Umsatz


def test_ausgabe_wird_negativ_und_nennt_den_empfaenger():
    b = psd2.umsatz(umsatz())
    assert b is not None
    assert b.tag == dt.date(2026, 12, 12)
    assert b.betrag == Decimal("-39.95")
    assert b.name == "Telekom Deutschland GmbH"
    assert b.iban == "DE12500105170648489890"
    assert b.zweck.startswith("Festnetz 12/26")


def test_eingang_nennt_den_absender():
    b = psd2.umsatz(
        umsatz(
            credit_debit_indicator="CRDT",
            transaction_amount={"currency": "EUR", "amount": "3420.00"},
            debtor={"name": "Muster GmbH"},
            debtor_account={"iban": "DE89370400440532013000"},
            creditor={"name": "Erika Beispiel"},
            remittance_information=["Lohn Dezember"],
        )
    )
    assert b is not None
    assert b.betrag == Decimal("3420.00")
    assert (b.name, b.iban) == ("Muster GmbH", "DE89370400440532013000")


def test_ein_vorzeichen_im_betrag_zaehlt_nicht_doppelt():
    # Die Referenz zeigt Beträge ohne Vorzeichen; kommt doch eins, gilt die Richtung.
    b = psd2.umsatz(umsatz(transaction_amount={"currency": "EUR", "amount": "-39.95"}))
    assert b is not None and b.betrag == Decimal("-39.95")


def test_vorgemerktes_wird_nicht_uebernommen():
    assert psd2.umsatz(umsatz(status="PDNG")) is None


def test_ohne_buchungstag_gilt_die_wertstellung():
    b = psd2.umsatz(umsatz(booking_date=None, value_date="2026-12-13"))
    assert b is not None and b.tag == dt.date(2026, 12, 13)


def test_ohne_jeden_tag_kein_umsatz():
    assert psd2.umsatz(umsatz(booking_date=None, value_date=None)) is None


def test_glaeubiger_und_mandat_aus_dem_verwendungszweck():
    b = psd2.umsatz(umsatz())
    assert b is not None
    assert b.glaeubiger_id == "DE98ZZZ09999999999"
    assert b.mandat == "MR-4711"


def test_mandat_aus_der_referenznummer():
    b = psd2.umsatz(
        umsatz(
            remittance_information=["Beitrag"],
            reference_number="FIT-2211",
            reference_number_schema="SDDM",
        )
    )
    assert b is not None and b.mandat == "FIT-2211"


def test_glaeubiger_id_steht_auch_frei_im_text():
    b = psd2.umsatz(umsatz(remittance_information=["Abschlag DE77ZZZ00000123456 Strom"]))
    assert b is not None and b.glaeubiger_id == "DE77ZZZ00000123456"


def test_trade_republic_liefert_nur_betrag_und_tag():
    # Laut Enable Banking (08/2026): nur Betrag, Währung und Buchungstag.
    b = psd2.umsatz(
        {
            "transaction_amount": {"currency": "EUR", "amount": "25.00"},
            "credit_debit_indicator": "DBIT",
            "status": "BOOK",
            "booking_date": "2026-12-01",
        }
    )
    assert b == RoheBuchung(tag=dt.date(2026, 12, 1), betrag=Decimal("-25.00"))


# ---------------------------------------------------------- viele Umsätze


def test_fingerabdruck_aus_der_bankreferenz_bleibt_ueber_sitzungen_gleich():
    erst, _ = psd2.umsaetze([umsatz()])
    dann, _ = psd2.umsaetze([umsatz(remittance_information=["anders formatiert"])])
    assert erst[0].fingerabdruck == dann[0].fingerabdruck


def test_ohne_bankreferenz_zaehlen_gleiche_zeilen_durch():
    ohne = umsatz(entry_reference=None)
    fertig, _ = psd2.umsaetze([ohne, ohne])
    assert len({b.fingerabdruck for b in fertig}) == 2


def test_umsaetze_zaehlt_uebersprungene():
    fertig, uebersprungen = psd2.umsaetze([umsatz(), umsatz(status="PDNG"), {"kaputt": True}])
    assert (len(fertig), uebersprungen) == (1, 2)


# ------------------------------------------------------- Datei und Abruf


def test_doppelte_aus_der_anderen_quelle_fallen_weg():
    neu = [
        RoheBuchung(tag=dt.date(2026, 12, 12), betrag=Decimal("-39.95"), fingerabdruck="a"),
        RoheBuchung(tag=dt.date(2026, 12, 12), betrag=Decimal("-3.50"), fingerabdruck="b"),
        RoheBuchung(tag=dt.date(2026, 12, 12), betrag=Decimal("-3.50"), fingerabdruck="c"),
        RoheBuchung(tag=dt.date(2026, 12, 13), betrag=Decimal("-3.50"), fingerabdruck="d"),
    ]
    vorhanden = [
        (dt.date(2026, 12, 12), Decimal("-39.95")),
        (dt.date(2026, 12, 12), Decimal("-3.50")),
    ]
    # Zwei Kaffee am 12., einer stand schon da: einer bleibt.
    assert [b.fingerabdruck for b in psd2.ohne_doppelte(neu, vorhanden)] == ["c", "d"]


def test_erster_abruf_holt_zwoelf_monate():
    assert psd2.abrufbeginn(dt.date(2026, 12, 18), None, None) == dt.date(2025, 12, 18)


def test_nach_einer_datei_beginnt_der_abruf_an_ihrem_letzten_tag():
    assert psd2.abrufbeginn(dt.date(2026, 12, 18), None, dt.date(2026, 12, 10)) == dt.date(
        2026, 12, 10
    )


def test_danach_eine_woche_ueberlappung_fuer_spaet_gebuchtes():
    beginn = psd2.abrufbeginn(dt.date(2026, 12, 18), dt.date(2026, 12, 17), dt.date(2026, 12, 1))
    assert beginn == dt.date(2026, 12, 10)


# ------------------------------------------------------------------ Saldo


def test_saldo_nimmt_den_gebuchten_stand():
    stand = psd2.saldo(
        [
            {"balance_amount": {"currency": "EUR", "amount": "2400.00"}, "balance_type": "ITAV"},
            {
                "balance_amount": {"currency": "EUR", "amount": "2345.67"},
                "balance_type": "CLBD",
                "reference_date": "2026-12-17",
            },
        ],
        heute=dt.date(2026, 12, 18),
    )
    assert stand == (Decimal("2345.67"), dt.date(2026, 12, 17))


def test_saldo_ohne_stichtag_gilt_heute():
    stand = psd2.saldo(
        [{"balance_amount": {"currency": "EUR", "amount": "-12.00"}, "balance_type": "XPCD"}],
        heute=dt.date(2026, 12, 18),
    )
    assert stand == (Decimal("-12.00"), dt.date(2026, 12, 18))


def test_saldo_ohne_angaben():
    assert psd2.saldo([], heute=dt.date(2026, 12, 18)) is None


# ------------------------------------------------------------- Freigabe


JETZT = dt.datetime(2026, 12, 18, 12, 0, tzinfo=UTC)


@pytest.mark.parametrize(
    ("bis", "erwartet"),
    [
        (JETZT + dt.timedelta(days=60), "aktiv"),
        (JETZT + dt.timedelta(days=6), "laeuft_ab"),
        (JETZT - dt.timedelta(minutes=1), "abgelaufen"),
        (None, "wartet"),
    ],
)
def test_freigabe_zustand(bis, erwartet):
    assert psd2.freigabe(bis, JETZT) == erwartet


def test_freigabe_dauer_hoechstens_was_die_bank_erlaubt():
    assert psd2.freigabe_bis(JETZT, 90 * 86400) == JETZT + dt.timedelta(days=90)
    assert psd2.freigabe_bis(JETZT, 400 * 86400) == JETZT + dt.timedelta(days=180)
    assert psd2.freigabe_bis(JETZT, None) == JETZT + dt.timedelta(days=90)


# ------------------------------------------------------------- Rückkehr


@pytest.mark.parametrize(
    "herkunft",
    [
        "https://homelab.taildf47f7.ts.net",
        "https://app.homelab",
        "http://localhost:5173",
        "http://127.0.0.1:5181",
    ],
)
def test_rueckkehr_zur_eigenen_seite(herkunft):
    assert psd2.rueckkehr(herkunft) == f"{herkunft}/modul/haushaltsbuch/buchungen"


@pytest.mark.parametrize(
    "herkunft",
    ["http://homelab.example", "https://a.b/pfad", "javascript:alert(1)", "https://x?y", ""],
)
def test_rueckkehr_nur_ohne_pfad_und_verschluesselt(herkunft):
    with pytest.raises(psd2.RueckkehrUngueltig):
        psd2.rueckkehr(herkunft)


# ---------------------------------------------------------------- Banken


def test_banken_nur_fuer_privatleute_und_sortiert():
    liste = psd2.banken(
        {
            "aspsps": [
                {
                    "name": "DKB",
                    "country": "DE",
                    "psu_types": ["personal", "business"],
                    "maximum_consent_validity": 15552000,
                },
                {"name": "Firmenbank", "country": "DE", "psu_types": ["business"]},
                {"name": "C24 Bank", "country": "DE", "psu_types": ["personal"], "beta": True},
            ]
        }
    )
    assert [(b.name, b.beta) for b in liste] == [("C24 Bank", True), ("DKB", False)]
    assert liste[1].hoechstdauer == 15552000


# ------------------------------------------------------------- Zustand


def test_zustandswert_wird_nur_als_hash_gespeichert():
    roh = psd2.neuer_zustand()
    assert len(roh) >= 32
    assert psd2.zustand_hash(roh) != roh
    assert psd2.zustand_hash(roh) == psd2.zustand_hash(roh)


# ------------------------------------------------------------ Kontoname


def test_kontoname_aus_bank_und_iban():
    assert psd2.kontoname("DKB", "DE02120300000000202051", "", []) == "DKB …2051"


def test_kontoname_nimmt_das_produkt_der_bank():
    assert psd2.kontoname("DKB", "DE02120300000000202051", "Girokonto", []) == "DKB Girokonto …2051"


def test_kontoname_bleibt_eindeutig():
    assert psd2.kontoname("DKB", "DE02120300000000202051", "", ["DKB …2051"]) == "DKB …2051 (2)"


def test_kontoname_ohne_iban():
    assert psd2.kontoname("Trade Republic", "", "", []) == "Trade Republic"
