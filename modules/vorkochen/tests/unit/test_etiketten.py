"""QR-Etiketten fuer die Dosen: welche, wie viele, und ein druckbares PDF."""

from __future__ import annotations

import datetime as dt
import re
import uuid

import pytest

from homepi_vorkochen import etiketten
from homepi_vorkochen.etiketten import Etikett
from homepi_vorkochen.schemas import (
    BoxAusgabe,
    GerichtAusgabe,
    NaehrwerteAusgabe,
    PlanAusgabe,
    RezeptAusgabe,
    TeilAusgabe,
)

BASIS = "https://haus.example"
PLAN = uuid.UUID("11111111-1111-4111-8111-111111111111")
LINSEN = uuid.UUID("22222222-2222-4222-8222-222222222222")
HUHN = uuid.UUID("33333333-3333-4333-8333-333333333333")
NW = NaehrwerteAusgabe(kcal=1298.4, eiweiss=65.2, fett=30, kh=150)


def _box(nummer: int, *, probe: bool = False) -> BoxAusgabe:
    return BoxAusgabe(
        nummer=nummer,
        tag=(nummer + 1) // 2,
        person="Ich",
        probe=probe,
        teile=[TeilAusgabe(art="eiweiss", rezept_id=HUHN, name="Tandoori-Hähnchen", gramm=180)],
        naehrwerte=NW,
        kosten=2.1,
        preise_fehlen=False,
    )


def _plan() -> PlanAusgabe:
    return PlanAusgabe(
        id=PLAN,
        kochtag=dt.date(2026, 12, 20),
        status="einkauf",
        boxen=[_box(1), _box(2, probe=True)],
        gerichte=[
            GerichtAusgabe(
                person="Sie",
                rezept_id=LINSEN,
                name="Linsen-Dal",
                portionen=3,
                probe=False,
                naehrwerte=NaehrwerteAusgabe(kcal=662, eiweiss=35, fett=20, kh=80),
                kosten=1.2,
                preise_fehlen=False,
            )
        ],
        luecken=[],
        einkauf=[],
        kosten_einkauf=0,
        preise_fehlen=False,
        budget_woche=138,
        dauer_min=90,
        zeit_max_min=120,
        schritt=0,
    )


def test_je_box_und_je_portion_ein_etikett() -> None:
    liste = etiketten.fuer_plan(_plan(), BASIS)

    assert len(liste) == 5
    assert liste[0].adresse == f"{BASIS}/modul/vorkochen/woche/box/{PLAN}/1"
    assert liste[1].adresse == f"{BASIS}/modul/vorkochen/woche/box/{PLAN}/2"
    assert {e.adresse for e in liste[2:]} == {f"{BASIS}/modul/vorkochen/rezepte/{LINSEN}"}


def test_das_etikett_sagt_was_drin_ist_ohne_scannen() -> None:
    box, probe, dal = etiketten.fuer_plan(_plan(), BASIS)[:3]

    assert box.titel == "Ich · Tag 1"
    assert "1298 kcal · 65 g Eiweiß" in box.zeilen
    assert "Tandoori-Hähnchen" in box.zeilen
    assert "gekocht 20.12." in box.zeilen
    assert probe.titel.endswith("Probe")
    assert dal.titel == "Linsen-Dal"
    assert "662 kcal · 35 g Eiweiß" in dal.zeilen


def test_rezept_einzeln_in_gewuenschter_anzahl() -> None:
    rezept = RezeptAusgabe(
        id=HUHN,
        name="Tandoori-Hähnchen",
        art="eiweiss",
        kueche="indisch",
        beschreibung="",
        status="bewaehrt",
        portionen=1,
        ertrag_faktor=0.75,
        herkunft="hand",
        zutaten=[],
        schritte=[],
        naehrwerte=NaehrwerteAusgabe(kcal=165, eiweiss=31, fett=4, kh=2),
        kosten=None,
        dauer_min=30,
        gut=0,
        schlecht=0,
    )

    liste = etiketten.fuer_rezept(rezept, BASIS, 3)

    assert len(liste) == 3
    assert liste[0].adresse == f"{BASIS}/modul/vorkochen/rezepte/{HUHN}"
    assert "165 kcal · 31 g Eiweiß je 100 g" in liste[0].zeilen


def test_basis_ohne_schraegstrich_am_ende() -> None:
    assert etiketten.fuer_plan(_plan(), BASIS + "/")[0].adresse.startswith(BASIS + "/modul/")


def test_qr_code_hat_die_suchmuster_in_den_ecken() -> None:
    feld = etiketten.qr_feld(f"{BASIS}/modul/vorkochen/rezepte/{LINSEN}")
    n = len(feld)

    assert all(len(z) == n for z in feld)
    for y, x in ((0, 0), (0, n - 7), (n - 7, 0)):
        assert all(feld[y][x + i] and feld[y + 6][x + i] for i in range(7))
        assert all(feld[y + i][x] and feld[y + i][x + 6] for i in range(7))


def test_lange_texte_werden_umgebrochen_und_gekuerzt() -> None:
    zeilen = etiketten.umbrechen(
        "Chili-Hack, Ofenkartoffeln, Ofenpaprika, Pesto, Joghurt-Kräuter", 80, 7, hoechstens=2
    )

    assert len(zeilen) == 2
    assert zeilen[-1].endswith("…")
    assert all(etiketten.breite(z, 7) <= 80 for z in zeilen)


def _pdf(anzahl: int) -> bytes:
    liste = [
        Etikett("Ich · Tag 1", ("Hähnchen", "1298 kcal"), f"{BASIS}/x/{i}") for i in range(anzahl)
    ]
    return etiketten.pdf(liste)


def test_pdf_ist_gueltig_und_hat_ein_blatt_je_24_etiketten() -> None:
    daten = _pdf(25)

    assert daten.startswith(b"%PDF-1.4")
    assert daten.rstrip().endswith(b"%%EOF")
    assert len(re.findall(rb"/Type /Page\b", daten)) == 2
    # Der Verweis auf die Tabelle muss stimmen, sonst oeffnet es kein Drucker.
    start = int(re.findall(rb"startxref\s+(\d+)", daten)[-1])
    assert daten[start : start + 4] == b"xref"


def test_pdf_schreibt_umlaute_lesbar() -> None:
    assert "Hähnchen".encode("cp1252") in _pdf(1)


def test_ohne_etiketten_gibt_es_kein_pdf() -> None:
    with pytest.raises(ValueError, match="Etikett"):
        etiketten.pdf([])
