"""Drucken per IPP - direkt an den Drucker im Heimnetz.

Fast jeder Netzwerkdrucker der letzten zehn Jahre spricht IPP (AirPrint und
Mopria bauen darauf). Ein Druckauftrag ist ein einziger HTTP-POST: ein paar
Bytes Kopf, dann das Dokument (PDF oder Rasterbild, siehe ``raster``).
Dafuer CUPS samt Treibern in den Container zu holen, waere ein Vielfaches
an Gewicht fuer denselben Weg.

``anfrage``, ``lies`` und ``adresse`` sind rein; nur ``sende`` macht I/O.
"""

from __future__ import annotations

import struct
from dataclasses import dataclass, field
from urllib.parse import urlsplit

import httpx
from homepi_core import ServiceError

PRINT_JOB = 0x0002
GET_PRINTER_ATTRIBUTES = 0x000B

PDF = "application/pdf"
#: Muss jeder IPP-Everywhere-Drucker annehmen - auch die ohne PDF.
RASTER = "image/pwg-raster"

_OPERATION = 0x01
_ENDE = 0x03
_TEXT = 0x41
_NAME = 0x42
_SCHLUESSELWORT = 0x44
_URI = 0x45
_ZEICHENSATZ = 0x47
_SPRACHE = 0x48
_MIME = 0x49
_GANZZAHL = 0x21
_WAHRHEIT = 0x22
_AUFZAEHLUNG = 0x23


def _attribut(tag: int, name: str, wert: bytes) -> bytes:
    roh = name.encode()
    return bytes([tag]) + struct.pack(">H", len(roh)) + roh + struct.pack(">H", len(wert)) + wert


def anfrage(
    operation: int,
    nummer: int,
    drucker: str,
    *,
    dokument: bytes = b"",
    name: str = "",
    format: str = PDF,
    gefragt: tuple[str, ...] = (),
) -> bytes:
    kopf = struct.pack(">BBHI", 2, 0, operation, nummer)
    teile = [
        bytes([_OPERATION]),
        _attribut(_ZEICHENSATZ, "attributes-charset", b"utf-8"),
        _attribut(_SPRACHE, "attributes-natural-language", b"de"),
        _attribut(_URI, "printer-uri", drucker.encode()),
        _attribut(_NAME, "requesting-user-name", b"HomePI"),
    ]
    if name:
        teile.append(_attribut(_NAME, "job-name", name.encode()))
    if dokument:
        teile.append(_attribut(_MIME, "document-format", format.encode()))
    for i, wort in enumerate(gefragt):
        teile.append(_attribut(_SCHLUESSELWORT, "" if i else "requested-attributes", wort.encode()))
    return kopf + b"".join(teile) + bytes([_ENDE]) + dokument


@dataclass
class Antwort:
    status: int
    werte: dict[str, list[str]] = field(default_factory=dict)

    @property
    def erfolg(self) -> bool:
        return self.status < 0x0100


def _wert(tag: int, roh: bytes) -> str:
    if tag in (_GANZZAHL, _AUFZAEHLUNG) and len(roh) == 4:
        return str(struct.unpack(">i", roh)[0])
    if tag == _WAHRHEIT and len(roh) == 1:
        return "ja" if roh[0] else "nein"
    return roh.decode("utf-8", errors="replace")


def lies(daten: bytes) -> Antwort:
    """Die Attribute der Antwort; mehrere Werte eines Attributs als Liste."""
    if len(daten) < 8:
        raise ValueError("Keine IPP-Antwort")
    status = struct.unpack(">H", daten[2:4])[0]
    antwort = Antwort(status)
    stelle, letzter = 8, ""
    while stelle < len(daten):
        tag = daten[stelle]
        stelle += 1
        if tag == _ENDE:
            break
        if tag < 0x10:  # Beginn einer neuen Gruppe
            continue
        laenge = struct.unpack(">H", daten[stelle : stelle + 2])[0]
        name = daten[stelle + 2 : stelle + 2 + laenge].decode("utf-8", errors="replace")
        stelle += 2 + laenge
        laenge = struct.unpack(">H", daten[stelle : stelle + 2])[0]
        roh = daten[stelle + 2 : stelle + 2 + laenge]
        stelle += 2 + laenge
        letzter = name or letzter
        antwort.werte.setdefault(letzter, []).append(_wert(tag, roh))
    return antwort


def adresse(eingabe: str) -> tuple[str, str]:
    """Aus "192.168.178.40" oder "ipp://..." die IPP-Adresse und die fuer HTTP."""
    text = eingabe.strip()
    if not text or any(z.isspace() for z in text):
        raise ValueError("Adresse des Druckers fehlt oder enthaelt Leerzeichen")
    if "://" not in text:
        text = f"ipp://{text}"
    teile = urlsplit(text)
    if teile.scheme not in ("ipp", "ipps") or not teile.hostname:
        raise ValueError("Erwartet wird ipp://drucker/... oder nur der Name bzw. die IP")
    pfad = teile.path or "/ipp/print"
    ort = teile.netloc
    uri = f"{teile.scheme}://{ort}{pfad}"
    if teile.port is None:
        ort = f"{ort}:631"
    http = "https" if teile.scheme == "ipps" else "http"
    return uri, f"{http}://{ort}{pfad}"


class DruckerFehler(ServiceError):
    """Der Drucker war nicht zu erreichen oder hat abgelehnt - mit Klartext."""

    status = 502
    title = "Drucker nicht bereit"


_GEFRAGT = ("printer-make-and-model", "printer-state", "document-format-supported")


async def _post(
    eingabe: str,
    operation: int,
    *,
    dokument: bytes = b"",
    name: str = "",
    format: str = PDF,
    gefragt: tuple[str, ...] = (),
) -> Antwort:
    uri, url = adresse(eingabe)
    daten = anfrage(operation, 1, uri, dokument=dokument, name=name, format=format, gefragt=gefragt)
    try:
        # Druckern im Heimnetz fehlt fast immer ein gueltiges Zertifikat.
        async with httpx.AsyncClient(timeout=30, verify=False) as client:
            antwort = await client.post(
                url, content=daten, headers={"Content-Type": "application/ipp"}
            )
    except httpx.HTTPError as fehler:
        raise DruckerFehler(
            f"Unter {url} antwortet kein Drucker. Ist er eingeschaltet und im selben Netz?"
        ) from fehler
    if antwort.status_code != 200:
        raise DruckerFehler(f"Drucker antwortet mit HTTP {antwort.status_code} - stimmt der Pfad?")
    try:
        return lies(antwort.content)
    except (ValueError, struct.error) as fehler:
        raise DruckerFehler("Unter dieser Adresse antwortet kein IPP-Drucker.") from fehler


@dataclass(frozen=True)
class Drucker:
    modell: str
    formate: tuple[str, ...] = ()

    @property
    def format(self) -> str | None:
        """PDF, wenn er es kann - sonst das Rasterbild, das der Pi selbst rechnet."""
        for format in (PDF, RASTER):
            if format in self.formate:
                return format
        return None


async def pruefe(eingabe: str) -> Drucker:
    antwort = await _post(eingabe, GET_PRINTER_ATTRIBUTES, gefragt=_GEFRAGT)
    if not antwort.erfolg:
        raise DruckerFehler(f"Drucker lehnt die Anfrage ab (IPP-Status {antwort.status:#06x}).")
    modell = (antwort.werte.get("printer-make-and-model") or ["unbekanntes Modell"])[0]
    return Drucker(modell, tuple(antwort.werte.get("document-format-supported", [])))


async def drucke(eingabe: str, dokument: bytes, format: str, name: str) -> None:
    antwort = await _post(eingabe, PRINT_JOB, dokument=dokument, name=name, format=format)
    if not antwort.erfolg:
        meldung = (antwort.werte.get("status-message") or [""])[0]
        raise DruckerFehler(
            f"Drucker hat den Auftrag abgelehnt (IPP-Status {antwort.status:#06x})"
            + (f": {meldung}" if meldung else ".")
            + (" Er nimmt dieses Format nicht an." if antwort.status == 0x040A else "")
        )
