"""Der Bestellzettel als PDF - zum Vorlesen am Telefon.

Gross gesetzt, Kundennummer oben, nur was bestellt wird. Farben und Schrift
sind dem Auftritt des Landgasthofs nachempfunden. Die Standardschriften
brauchen keine Schriftdatei, kennen aber nur Latin-1; ``latin1`` ersetzt den
Rest, statt am Ausdruck zu scheitern.
"""

from __future__ import annotations

import datetime as dt
from dataclasses import dataclass

from fpdf import FPDF
from fpdf.fonts import FontFace

from .dienst import menge_text

_PFLAUME = (82, 69, 76)
_GOLD = (150, 113, 2)
_SALBEI = (219, 222, 215)

_RAND = 15
_KOPFHOEHE = 32

_ERSATZ = {
    "\u201e": '"',  # Anfuehrung unten
    "\u201c": '"',  # Anfuehrung oben
    "\u201d": '"',
    "\u201a": "'",  # einfach unten
    "\u2018": "'",  # einfach oben
    "\u2019": "'",  # Apostroph
    "\u2013": "-",  # Halbgeviert
    "\u2014": "-",  # Geviert
    "\u2026": "...",  # Auslassung
    "\u20ac": "EUR",  # Euro
    "\u00a0": " ",  # geschuetztes Leerzeichen
}


@dataclass(frozen=True, slots=True)
class Posten:
    menge: float
    packung: str
    name: str


@dataclass(frozen=True, slots=True)
class Zettel:
    verkaeufer: str
    datum: dt.date
    kundennummer: str
    telefon: str
    posten: tuple[Posten, ...]


def latin1(text: str) -> str:
    for zeichen, ersatz in _ERSATZ.items():
        text = text.replace(zeichen, ersatz)
    return text.encode("latin-1", "replace").decode("latin-1")


class _Pdf(FPDF):
    def normalize_text(self, text: str) -> str:
        return super().normalize_text(latin1(text))

    def footer(self) -> None:
        self.set_y(-12)
        self.set_font("Helvetica", "", 10)
        self.set_text_color(*_PFLAUME)
        self.cell(0, 6, f"Seite {self.page_no()} von {{nb}}", align="C")


def _kopf(pdf: FPDF) -> None:
    pdf.set_fill_color(*_PFLAUME)
    pdf.rect(0, 0, pdf.w, _KOPFHOEHE, style="F")
    pdf.set_fill_color(*_GOLD)
    pdf.rect(0, _KOPFHOEHE, pdf.w, 1.5, style="F")
    pdf.set_text_color(*_SALBEI)
    pdf.set_xy(_RAND, 7)
    pdf.set_font("Times", "", 15)
    pdf.cell(0, 7, "Landgasthof & Hotel", new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("Times", "B", 27)
    pdf.cell(0, 12, "Zum Roß")
    pdf.set_xy(_RAND, _KOPFHOEHE + 8)


def _angaben(pdf: FPDF, zettel: Zettel) -> None:
    pdf.set_text_color(*_PFLAUME)
    pdf.set_font("Times", "", 24)
    pdf.multi_cell(
        0, 10, f"Bestellung bei {zettel.verkaeufer}", align="L", new_x="LMARGIN", new_y="NEXT"
    )
    pdf.set_font("Helvetica", "", 13)
    pdf.cell(0, 8, zettel.datum.strftime("%d.%m.%Y"), new_x="LMARGIN", new_y="NEXT")
    pdf.ln(2)

    pdf.set_fill_color(*_SALBEI)
    pdf.set_font("Helvetica", "B", 17)
    for wort, wert in (("Kundennummer", zettel.kundennummer), ("Telefon", zettel.telefon)):
        if wert:
            pdf.multi_cell(
                0,
                11,
                f"{wort}: {wert}",
                align="L",
                fill=True,
                padding=(0, 3),
                new_x="LMARGIN",
                new_y="NEXT",
            )
            pdf.ln(1.5)
    pdf.ln(3)


def _posten(pdf: FPDF, zettel: Zettel) -> None:
    pdf.set_fill_color(255)  # sonst faerbt die Tabelle wie der Kasten darueber
    pdf.set_draw_color(*_SALBEI)
    pdf.set_font("Helvetica", "", 17)
    with pdf.table(
        col_widths=(26, 52, 102),
        text_align=("RIGHT", "LEFT", "LEFT"),
        line_height=8,
        padding=(2, 3),
        borders_layout="HORIZONTAL_LINES",
        headings_style=FontFace(emphasis="", size_pt=11, color=_GOLD),
    ) as tabelle:
        kopf = tabelle.row()
        for wort in ("Menge", "Packung", "Produkt"):
            kopf.cell(wort)
        for p in zettel.posten:
            reihe = tabelle.row()
            reihe.cell(menge_text(p.menge), style=FontFace(emphasis="B", size_pt=20))
            reihe.cell(p.packung)
            reihe.cell(p.name)


def pdf_aus(zettel: Zettel) -> bytes:
    pdf = _Pdf(unit="mm", format="A4")
    pdf.set_margins(_RAND, _RAND, _RAND)
    pdf.set_auto_page_break(True, margin=18)
    pdf.set_title(latin1(f"Bestellung bei {zettel.verkaeufer}"))
    pdf.add_page()
    _kopf(pdf)
    _angaben(pdf, zettel)
    _posten(pdf, zettel)
    return bytes(pdf.output())
