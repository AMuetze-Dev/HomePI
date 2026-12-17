"""Ein Druckauftrag per IPP - ohne Treiber, ohne CUPS."""

from __future__ import annotations

import struct

import pytest

from homepi_vorkochen import ipp


def _attr(tag: int, name: str, wert: bytes) -> bytes:
    return (
        bytes([tag])
        + struct.pack(">H", len(name))
        + name.encode()
        + struct.pack(">H", len(wert))
        + wert
    )


def test_anfrage_beginnt_mit_version_operation_und_nummer() -> None:
    daten = ipp.anfrage(
        ipp.PRINT_JOB, 7, "ipp://drucker/ipp/print", dokument=b"%PDF", name="Etiketten"
    )

    assert daten[:8] == b"\x02\x00\x00\x02\x00\x00\x00\x07"
    assert daten[8] == 0x01  # Operationsattribute
    assert _attr(0x47, "attributes-charset", b"utf-8") in daten
    assert _attr(0x45, "printer-uri", b"ipp://drucker/ipp/print") in daten
    assert _attr(0x49, "document-format", b"application/pdf") in daten
    assert daten.endswith(b"\x03%PDF")


def test_antwort_mit_mehreren_werten_wird_gelesen() -> None:
    antwort = (
        b"\x02\x00\x00\x00\x00\x00\x00\x07"
        + b"\x01"
        + _attr(0x47, "attributes-charset", b"utf-8")
        + b"\x04"
        + _attr(0x41, "printer-make-and-model", b"Brother HL-L2350DW")
        + _attr(0x49, "document-format-supported", b"application/pdf")
        + _attr(0x49, "", b"image/urf")
        + b"\x03"
    )

    gelesen = ipp.lies(antwort)

    assert gelesen.status == 0
    assert gelesen.erfolg
    assert gelesen.werte["printer-make-and-model"] == ["Brother HL-L2350DW"]
    assert gelesen.werte["document-format-supported"] == ["application/pdf", "image/urf"]


def test_fehlerstatus_ist_kein_erfolg() -> None:
    assert not ipp.lies(b"\x02\x00\x04\x0a\x00\x00\x00\x01\x03").erfolg


@pytest.mark.parametrize(
    ("eingabe", "uri", "url"),
    [
        ("192.168.178.40", "ipp://192.168.178.40/ipp/print", "http://192.168.178.40:631/ipp/print"),
        (
            "drucker.fritz.box",
            "ipp://drucker.fritz.box/ipp/print",
            "http://drucker.fritz.box:631/ipp/print",
        ),
        (
            "ipp://10.0.0.5:8631/printers/x",
            "ipp://10.0.0.5:8631/printers/x",
            "http://10.0.0.5:8631/printers/x",
        ),
        (
            "ipps://10.0.0.5/ipp/print",
            "ipps://10.0.0.5/ipp/print",
            "https://10.0.0.5:631/ipp/print",
        ),
    ],
)
def test_adresse_des_druckers(eingabe: str, uri: str, url: str) -> None:
    assert ipp.adresse(eingabe) == (uri, url)


@pytest.mark.parametrize("eingabe", ["", "http://x/", "ipp://", "mit leerzeichen"])
def test_unbrauchbare_adresse(eingabe: str) -> None:
    with pytest.raises(ValueError):
        ipp.adresse(eingabe)


def test_anfrage_nennt_das_format_des_dokuments() -> None:
    daten = ipp.anfrage(ipp.PRINT_JOB, 1, "ipp://d/ipp/print", dokument=b"RaS2", format=ipp.RASTER)

    assert _attr(0x49, "document-format", b"image/pwg-raster") in daten


@pytest.mark.parametrize(
    ("formate", "erwartet"),
    [
        (("application/pdf", "image/pwg-raster"), ipp.PDF),
        (("application/vnd.hp-PCL", "image/jpeg", "image/pwg-raster"), ipp.RASTER),
        (("application/vnd.hp-PCL", "image/jpeg"), None),
        ((), None),
    ],
)
def test_pdf_vor_raster(formate: tuple[str, ...], erwartet: str | None) -> None:
    assert ipp.Drucker("HP", formate).format == erwartet
