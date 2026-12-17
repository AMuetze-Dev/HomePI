"""Etiketten als PWG-Raster - fuer Drucker, die kein PDF annehmen.

Viele Tintenstrahler (etwa HP OfficeJet) nennen unter IPP kein PDF, wohl aber
``image/pwg-raster``: das Format, das jeder IPP-Everywhere-Drucker annehmen
muss. Die Seite ist dann schon ein fertiges Bild, und der Drucker muss nichts
mehr rechnen. Massstabsgetreu: 300 dpi auf A4, kein "an Seite anpassen".

Gleiche Aufteilung wie das PDF (``etiketten``), Rein: Bilder rein, Bytes raus.
Spezifikation: PWG 5102.4.
"""

from __future__ import annotations

import io
import re
import struct
from collections.abc import Callable, Iterable, Sequence
from functools import cache
from importlib import resources

from PIL import Image, ImageDraw, ImageFont

from . import etiketten
from .etiketten import Etikett

DPI = 300
_PT = DPI / 72
_MM = DPI / 25.4
A4 = (round(210 * _MM), round(297 * _MM))  # 2480 x 3508

_ZELLE = (70 * _MM, 37 * _MM)
_RAND = 5 * _MM
_QR = 24 * _MM
_LUECKE = 3 * _MM
_SCHNITT = 204  # 0.8 Grau wie im PDF
_SCHWARZ = 0


@cache
def _schrift(punkte: float, *, fett: bool = False) -> ImageFont.FreeTypeFont:
    # Bitstream Vera liegt bei (Lizenz daneben): Pillows eingebaute Schrift kann
    # keine Umlaute, und auf dem Pi soll keine Systemschrift fehlen koennen.
    datei = resources.files(__package__) / "daten" / ("VeraBd.ttf" if fett else "Vera.ttf")
    return ImageFont.truetype(io.BytesIO(datei.read_bytes()), round(punkte * _PT))


def _messer(schrift: ImageFont.FreeTypeFont) -> Callable[[str], float]:
    return lambda text: float(schrift.getlength(text))


def _qr(zeichnen: ImageDraw.ImageDraw, feld: list[list[bool]], links: float, oben: float) -> None:
    m = _QR / len(feld)
    for reihe, zeile in enumerate(feld):
        y0, y1 = round(oben + reihe * m), round(oben + (reihe + 1) * m) - 1
        spalte = 0
        while spalte < len(zeile):
            if not zeile[spalte]:
                spalte += 1
                continue
            anfang = spalte
            while spalte < len(zeile) and zeile[spalte]:
                spalte += 1
            x0, x1 = round(links + anfang * m), round(links + spalte * m) - 1
            zeichnen.rectangle((x0, y0, x1, y1), fill=_SCHWARZ)


def _etikett(
    zeichnen: ImageDraw.ImageDraw, e: Etikett, links: float, oben: float, qr: list[list[bool]]
) -> None:
    _qr(zeichnen, qr, links + _RAND, oben + (_ZELLE[1] - _QR) / 2)
    x = links + _RAND + _QR + _LUECKE
    platz = links + _ZELLE[0] - _RAND - x
    titel, text = _schrift(9, fett=True), _schrift(7)

    y = oben + _RAND + 8 * _PT  # Grundlinie der ersten Zeile, wie im PDF
    kopf = etiketten.umbrechen(e.titel, platz, 9, hoechstens=2, messen=_messer(titel))
    for i, zeile in enumerate(kopf):
        zeichnen.text((x, y + i * 10.5 * _PT), zeile, font=titel, fill=_SCHWARZ, anchor="ls")
    y += (10.5 * len(kopf) + 2) * _PT
    unten = oben + _ZELLE[1] - _RAND
    for absatz in e.zeilen:
        for zeile in etiketten.umbrechen(absatz, platz, 7, hoechstens=2, messen=_messer(text)):
            if y > unten:
                return
            zeichnen.text((x, y), zeile, font=text, fill=_SCHWARZ, anchor="ls")
            y += 8.5 * _PT


def _gestrichelt(
    zeichnen: ImageDraw.ImageDraw, a: tuple[float, float], b: tuple[float, float]
) -> None:
    strich, luecke = 2 * _PT, 3 * _PT
    laenge = abs(b[0] - a[0]) + abs(b[1] - a[1])
    waagerecht = a[1] == b[1]
    pos = 0.0
    while pos < laenge:
        ende = min(pos + strich, laenge)
        if waagerecht:
            zeichnen.line((a[0] + pos, a[1], a[0] + ende, a[1]), fill=_SCHNITT, width=2)
        else:
            zeichnen.line((a[0], a[1] + pos, a[0], a[1] + ende), fill=_SCHNITT, width=2)
        pos += strich + luecke


def seiten(liste: Sequence[Etikett]) -> list[Image.Image]:
    """Ein Graustufenbild je Blatt, 3 x 8 Felder zu 70 x 37 mm."""
    qr = {e.adresse: etiketten.qr_feld(e.adresse) for e in liste}
    bilder = []
    oben = (A4[1] - etiketten.REIHEN * _ZELLE[1]) / 2
    for start in range(0, len(liste), etiketten.JE_BLATT):
        bild = Image.new("L", A4, 255)
        zeichnen = ImageDraw.Draw(bild)
        for s in range(1, etiketten.SPALTEN):
            _gestrichelt(zeichnen, (s * _ZELLE[0], 0), (s * _ZELLE[0], A4[1]))
        for r in range(etiketten.REIHEN + 1):
            _gestrichelt(zeichnen, (0, oben + r * _ZELLE[1]), (A4[0], oben + r * _ZELLE[1]))
        for i, e in enumerate(liste[start : start + etiketten.JE_BLATT]):
            reihe, spalte = divmod(i, etiketten.SPALTEN)
            _etikett(zeichnen, e, spalte * _ZELLE[0], oben + reihe * _ZELLE[1], qr[e.adresse])
        bilder.append(bild)
    return bilder


# --- PWG-Raster ------------------------------------------------------------------------

_LAEUFE = re.compile(rb"(.)\1*", re.S)


def _zeile(z: bytes) -> bytes:
    """Ein Byte je Bildpunkt: 0..127 = naechster Wert n+1-mal, 129..255 = 257-n Werte."""
    aus = bytearray()
    einzeln = bytearray()

    def leeren() -> None:
        for i in range(0, len(einzeln), 128):
            stueck = einzeln[i : i + 128]
            aus.append(0 if len(stueck) == 1 else 257 - len(stueck))
            aus.extend(stueck)
        einzeln.clear()

    for lauf in _LAEUFE.finditer(z):
        laenge = lauf.end() - lauf.start()
        if laenge == 1:
            einzeln.append(z[lauf.start()])
            continue
        leeren()
        while laenge > 0:
            n = min(laenge, 128)
            if n == 1:
                einzeln.append(z[lauf.start()])
            else:
                aus += bytes([n - 1, z[lauf.start()]])
            laenge -= n
    leeren()
    return bytes(aus)


def packe(zeilen: Iterable[bytes], breite: int) -> bytes:
    """Gleiche Zeilen hintereinander zaehlen einmal (bis 256), jede Zeile laeuft-kodiert."""
    aus = bytearray()
    vorige: bytes | None = None
    anzahl = 0
    for zeile in zeilen:
        assert len(zeile) == breite
        if zeile == vorige and anzahl < 256:
            anzahl += 1
            continue
        if vorige is not None:
            aus.append(anzahl - 1)
            aus += _zeile(vorige)
        vorige, anzahl = zeile, 1
    if vorige is not None:
        aus.append(anzahl - 1)
        aus += _zeile(vorige)
    return bytes(aus)


def _kopf(seiten_gesamt: int) -> bytes:
    kopf = bytearray(1796)

    def text(stelle: int, wert: str) -> None:
        kopf[stelle : stelle + len(wert)] = wert.encode()

    def zahl(stelle: int, wert: int) -> None:
        kopf[stelle : stelle + 4] = struct.pack(">I", wert)

    breite, hoehe = A4
    text(0, "PwgRaster")
    zahl(276, DPI)
    zahl(280, DPI)
    zahl(340, 1)  # NumCopies
    zahl(352, 595)  # PageSize in Punkten
    zahl(356, 842)
    zahl(372, breite)
    zahl(376, hoehe)
    zahl(384, 8)  # BitsPerColor
    zahl(388, 8)  # BitsPerPixel
    zahl(392, breite)  # BytesPerLine
    zahl(400, 18)  # sGray
    zahl(420, 1)  # NumColors
    zahl(452, seiten_gesamt)
    zahl(456, 1)  # CrossFeedTransform
    zahl(460, 1)  # FeedTransform
    zahl(472, breite)  # ImageBox
    zahl(476, hoehe)
    zahl(480, 0xFFFFFF)  # AlternatePrimary
    text(1732, "iso_a4_210x297mm")
    return bytes(kopf)


def pwg(liste: Sequence[Etikett]) -> bytes:
    if not liste:
        raise ValueError("Kein Etikett zum Drucken")
    bilder = seiten(liste)
    aus = bytearray(b"RaS2")
    breite = A4[0]
    for bild in bilder:
        roh = bild.tobytes()
        aus += _kopf(len(bilder))
        aus += packe((roh[i : i + breite] for i in range(0, len(roh), breite)), breite)
    return bytes(aus)
