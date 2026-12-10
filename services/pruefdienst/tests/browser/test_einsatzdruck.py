"""Das Blatt wird wirklich ein PDF — mit einem echten Chromium.

uv run pytest -m browser tests/browser/test_einsatzdruck.py
"""

from __future__ import annotations

import datetime as dt

import pytest

from homepi_pruefdienst.druck import als_pdf
from homepi_pruefdienst.einsatz_beispiel import kader
from homepi_pruefdienst.einsatzbild import Spielangabe, uebersicht_aus
from homepi_pruefdienst.einsatzblatt import als_html

pytestmark = pytest.mark.browser


def test_das_blatt_wird_ein_pdf() -> None:
    heute = dt.date(2026, 11, 29)
    beispiel = kader("SV Loschwitz 2", heute)
    blatt = uebersicht_aus(
        Spielangabe("SV Loschwitz 2", "Dresdner SC 1898", heute, staffel="Stadtliga C"),
        "SV Loschwitz 2",
        ["SV Loschwitz"],
        beispiel.lineup,
        beispiel.statistik,
    )

    pdf = als_pdf(als_html(blatt))

    assert pdf.startswith(b"%PDF-")
    assert len(pdf) > 20_000
