"""Etiketten als PWG-Raster - fuer Drucker ohne PDF."""

from __future__ import annotations

import struct

import pytest

from homepi_vorkochen import etiketten, raster


def _etikett(nummer: int = 1) -> etiketten.Etikett:
    return etiketten.Etikett(
        titel=f"Aaron · Tag {nummer}",
        zeilen=("1180 kcal · 82 g Eiweiß", "Hähnchen, Reis, Brokkoli", "gekocht 17.12."),
        adresse=f"https://homelab.example/modul/vorkochen/woche/box/p/{nummer}",
    )


def _entpacke(daten: bytes, breite: int, hoehe: int) -> bytes:
    """Gegenstueck zur Kompression - so wie ein Drucker sie liest."""
    zeilen: list[bytes] = []
    i = 0
    while len(zeilen) < hoehe:
        wiederholt = daten[i] + 1
        i += 1
        zeile = bytearray()
        while len(zeile) < breite:
            b = daten[i]
            i += 1
            if b < 128:
                zeile += bytes([daten[i]]) * (b + 1)
                i += 1
            else:
                n = 257 - b
                zeile += daten[i : i + n]
                i += n
        assert len(zeile) == breite
        zeilen.extend([bytes(zeile)] * wiederholt)
    assert len(zeilen) == hoehe
    return b"".join(zeilen)


@pytest.mark.parametrize(
    "zeile",
    [
        bytes([255]) * 40,
        bytes([0, 255]) * 200,
        bytes([7]) + bytes([255]) * 300 + bytes(range(256)) + bytes([1]),
        bytes([9]),
    ],
)
def test_zeilen_kommen_unveraendert_zurueck(zeile: bytes) -> None:
    gepackt = raster.packe([zeile, zeile, zeile], len(zeile))

    assert _entpacke(gepackt, len(zeile), 3) == zeile * 3


def test_gleiche_zeilen_werden_zusammengefasst() -> None:
    weiss = bytes([255]) * 2480

    # 14 Gruppen zu 256 Zeilen, je 20 Laeufe zu 2 Bytes plus Zaehler
    assert len(raster.packe([weiss] * 3508, 2480)) == 14 * 41


def test_eine_seite_ist_a4_mit_300_dpi() -> None:
    (seite,) = raster.seiten([_etikett()])

    assert seite.size == (2480, 3508)
    assert seite.mode == "L"


def test_qr_und_text_sind_schwarz_im_ersten_feld() -> None:
    (seite,) = raster.seiten([_etikett()])
    mm = 300 / 25.4

    def dunkel(links: float, oben: float, rechts: float, unten: float) -> int:
        feld = seite.crop(
            (round(links * mm), round(oben * mm), round(rechts * mm), round(unten * mm))
        )
        return sum(1 for wert in feld.getdata() if wert < 100)

    assert dunkel(5, 7, 29, 31) > 10_000  # der QR-Code
    assert dunkel(32, 4, 65, 10) > 300  # der Titel
    assert dunkel(75, 7, 99, 31) == 0  # zweites Feld bleibt leer


def test_mehr_als_ein_blatt() -> None:
    assert len(raster.seiten([_etikett(i) for i in range(etiketten.JE_BLATT + 1)])) == 2


def test_pwg_kopf() -> None:
    daten = raster.pwg([_etikett(), _etikett(2)])

    assert daten[:4] == b"RaS2"
    kopf = daten[4 : 4 + 1796]
    assert kopf[:10] == b"PwgRaster\x00"

    def zahl(stelle: int) -> int:
        return int(struct.unpack(">I", kopf[stelle : stelle + 4])[0])

    assert (zahl(276), zahl(280)) == (300, 300)
    assert (zahl(352), zahl(356)) == (595, 842)
    assert (zahl(372), zahl(376)) == (2480, 3508)
    assert (zahl(384), zahl(388), zahl(392)) == (8, 8, 2480)
    assert zahl(400) == 18  # sGray
    assert zahl(420) == 1
    assert zahl(452) == 1  # eine Seite
    assert kopf[1732:1748] == b"iso_a4_210x297mm"


def test_pwg_ohne_etikett() -> None:
    with pytest.raises(ValueError, match="Kein Etikett"):
        raster.pwg([])
