"""Das PDF - ohne Datenbank, nur Bytes. Gelesen wird es mit pypdf zurueck."""

from __future__ import annotations

import datetime as dt
import io

from pypdf import PdfReader

from homepi_bestellungen.zettel import Posten, Zettel, latin1, pdf_aus

ZETTEL = Zettel(
    verkaeufer="Beispiel & Söhne",
    datum=dt.date(2026, 12, 10),
    kundennummer="K-4711",
    telefon="03525 1234",
    posten=(Posten(3, "Kiste", "Äpfel"), Posten(0.5, "Kilo", "Grüne Soße")),
)


def text(pdf: bytes) -> str:
    return "\n".join(seite.extract_text() for seite in PdfReader(io.BytesIO(pdf)).pages)


def test_nennt_alles_was_am_telefon_gebraucht_wird() -> None:
    inhalt = text(pdf_aus(ZETTEL))
    for stueck in (
        "Zum Roß",
        "Beispiel & Söhne",
        "10.12.2026",
        "K-4711",
        "03525 1234",
        "Kiste",
        "Äpfel",
        "0,5",
        "Grüne Soße",
    ):
        assert stueck in inhalt, stueck


def test_ohne_kundennummer_steht_dort_nichts() -> None:
    inhalt = text(pdf_aus(Zettel("Hof", ZETTEL.datum, "", "", ZETTEL.posten)))
    assert "Kundennummer" not in inhalt
    assert "Telefon" not in inhalt


def test_lange_bestellungen_brechen_um_und_wiederholen_den_kopf() -> None:
    viele = tuple(Posten(1, "Kiste", f"Ware {i}") for i in range(60))
    pdf = pdf_aus(Zettel("Hof", ZETTEL.datum, "", "", viele))
    seiten = PdfReader(io.BytesIO(pdf)).pages
    assert len(seiten) > 1
    assert "Ware 59" in text(pdf)
    assert all("Menge" in s.extract_text() for s in seiten)
    assert f"Seite 1 von {len(seiten)}" in seiten[0].extract_text()


def test_lange_namen_bleiben_vollstaendig() -> None:
    name = "Sehr langer Produktname " * 6
    inhalt = text(pdf_aus(Zettel("Hof", ZETTEL.datum, "", "", (Posten(1, "Großgebinde", name),))))
    assert inhalt.count("Produktname") == 6


def test_fremde_zeichen_brechen_nicht() -> None:
    assert latin1("„Schön“ \u2013 5 € ✓") == '"Schön" - 5 EUR ?'
    assert pdf_aus(Zettel("Łódź ✓", ZETTEL.datum, "", "", ZETTEL.posten)).startswith(b"%PDF")
