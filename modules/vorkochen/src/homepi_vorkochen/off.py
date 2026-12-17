"""Open Food Facts: Naehrwerte von Markenprodukten ueber ihre EAN. Nur Netz.

Frei nutzbar (Open Database License), ohne Schluessel. Gefragt wird nur nach
der EAN; nichts ueber die Familie. Die Kennung im User-Agent erbittet Open Food
Facts von Programmen, die die Schnittstelle benutzen.
"""

from __future__ import annotations

import httpx
from homepi_core import ServiceError

from . import naehrstoffe
from .naehrstoffe import Lebensmittel

URL = "https://world.openfoodfacts.org/api/v2/product/{ean}.json"
FELDER = "product_name,brands,quantity,nutriments"
KENNUNG = "HomePI-Vorkochen/0.1 (selbst gehostet)"


class NichtErreichbar(ServiceError):
    status = 502
    title = "Open Food Facts antwortet nicht"


async def produkt(
    ean: str, *, transport: httpx.AsyncBaseTransport | None = None
) -> Lebensmittel | None:
    async with httpx.AsyncClient(
        headers={"User-Agent": KENNUNG}, timeout=15, transport=transport
    ) as client:
        try:
            antwort = await client.get(URL.format(ean=ean), params={"fields": FELDER})
        except httpx.HTTPError:
            raise NichtErreichbar("Open Food Facts ist gerade nicht erreichbar.") from None
    if antwort.status_code == 404:
        return None
    if antwort.is_error:
        raise NichtErreichbar(f"Open Food Facts meldet {antwort.status_code}.")
    try:
        daten = antwort.json()
    except ValueError:
        raise NichtErreichbar("Open Food Facts hat Unlesbares geschickt.") from None
    return naehrstoffe.aus_open_food_facts(ean, daten if isinstance(daten, dict) else {})
