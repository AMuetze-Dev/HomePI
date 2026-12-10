"""Die Excel-Datei selbst - eine echte, im Speicher gebaute Mappe."""

from __future__ import annotations

import io
import zipfile

import pytest
from openpyxl import Workbook

from homepi_bestellungen import einlesen
from homepi_bestellungen.dienst import DateiUnbrauchbar


def mappe(**blaetter: list[list[object]]) -> bytes:
    wb = Workbook()
    wb.remove(wb.active)
    for name, zeilen in blaetter.items():
        ws = wb.create_sheet(name)
        for zeile in zeilen:
            ws.append(zeile)
    puffer = io.BytesIO()
    wb.save(puffer)
    return puffer.getvalue()


def test_liest_jedes_blatt_mit_seinem_namen() -> None:
    blaetter = einlesen.blaetter_aus(mappe(Müller=[["Produkt"], ["Salz"]], Hof=[["Produkt"]]))
    assert [b.name for b in blaetter] == ["Müller", "Hof"]
    assert blaetter[0].zeilen[1][0] == "Salz"


def test_leere_blaetter_fallen_weg() -> None:
    """Excel legt von selbst "Tabelle1" an - das ist kein Verkaeufer."""
    assert [b.name for b in einlesen.blaetter_aus(mappe(Tabelle1=[], Hof=[["Produkt"]]))] == ["Hof"]


def test_formeln_kommen_nicht_als_formel_an() -> None:
    (b,) = einlesen.blaetter_aus(mappe(Hof=[["Produkt"], ["=1+1"]]))
    assert len(b.zeilen) == 1 or b.zeilen[1][0] is None


@pytest.mark.parametrize("daten", [b"", b"kein Excel", b"\xd0\xcf\x11\xe0alt"])
def test_anderes_als_xlsx_wird_erklaert(daten: bytes) -> None:
    with pytest.raises(DateiUnbrauchbar, match="Excel"):
        einlesen.blaetter_aus(daten)


def test_ein_zip_ohne_mappe_ist_kein_excel() -> None:
    puffer = io.BytesIO()
    with zipfile.ZipFile(puffer, "w") as z:
        z.writestr("liesmich.txt", "hallo")
    with pytest.raises(DateiUnbrauchbar):
        einlesen.blaetter_aus(puffer.getvalue())


def test_eine_aufgeblasene_datei_wird_nicht_entpackt(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(einlesen, "MAX_ENTPACKT", 100)
    with pytest.raises(DateiUnbrauchbar, match="groß"):
        einlesen.blaetter_aus(mappe(Hof=[["Produkt"]]))


def test_zu_grosse_dateien_werden_abgelehnt(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(einlesen, "MAX_BYTES", 10)
    with pytest.raises(DateiUnbrauchbar, match="groß"):
        einlesen.blaetter_aus(mappe(Hof=[["Produkt"]]))


def test_eine_mappe_ohne_inhalt_sagt_das() -> None:
    with pytest.raises(DateiUnbrauchbar, match="leer"):
        einlesen.blaetter_aus(mappe(Tabelle1=[]))
