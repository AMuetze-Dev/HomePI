"""Der Draht zu den Routendiensten. Hier faellt HTTP an, entschieden wird in
`dienst.py`.

Alle drei sind frei und ohne Schluessel:

- **Photon** (photon.komoot.io): Adresse -> Koordinaten, aus OpenStreetMap.
  Antwortet es nicht, **Nominatim** (nominatim.openstreetmap.org).
- **OSRM** (router.project-osrm.org): Kfz-Strecke zwischen zwei Koordinaten.
- **VVO-WebAPI** (webapi.vvo-online.de): OePNV-Verbindung mit Dauer und
  Tarifzonen. Inoffiziell, aber dieselbe Schnittstelle wie die DVB-App.

Hinaus geht dabei nur eine Anschrift, kein Name. Faellt ein Dienst aus,
bleibt das Feld leer und die Quittung von Hand ausfuellbar - eine Strecke ist
ein Vorschlag, keine Voraussetzung.
"""

from __future__ import annotations

import asyncio
import logging
import time
from dataclasses import dataclass
from decimal import Decimal
from typing import Any

import httpx

from . import dienst

logger = logging.getLogger(__name__)

PHOTON = "https://photon.komoot.io/api/"
#: Ersatz, wenn Photon nicht antwortet - dieselben Daten (OpenStreetMap).
NOMINATIM = "https://nominatim.openstreetmap.org/search"
#: Photon bekommt weniger Geduld als die anderen: dahinter steht ein Ersatz.
PHOTON_ZEIT_S = 5.0
#: Nominatim bittet um hoechstens eine Anfrage je Sekunde.
NOMINATIM_ABSTAND_S = 1.0
OSRM = "https://router.project-osrm.org/route/v1/driving/{a};{b}"
VVO_PUNKT = "https://webapi.vvo-online.de/tr/pointfinder"
VVO_FAHRT = "https://webapi.vvo-online.de/tr/trips"

#: Ein allgemeiner Name, kein Hinweis auf den Betreiber.
KOPF = {"User-Agent": "HomePI-Schiedsrichter/0.1"}
ZEIT_S = 12.0


#: Wie gerechnet wurde. Hochzaehlen, wenn sich die Rechnung aendert (Vorlauf,
#: Fahrzeit) - gemerkte Strecken eines aelteren Stands gelten dann nicht mehr.
RECHENSTAND = 2


def gemerkt_gueltig(daten: dict[str, Any]) -> bool:
    return daten.get("stand") == RECHENSTAND


@dataclass(frozen=True, slots=True)
class Ergebnis:
    km: Decimal | None
    oepnv: dienst.OepnvVorschlag | None
    hinweis: str

    def als_dict(self) -> dict[str, Any]:
        """Zum Ablegen in der Datenbank (JSONB)."""
        return {
            "km": str(self.km) if self.km is not None else None,
            "oepnv": (
                {
                    "zonen": self.oepnv.zonen,
                    "minuten": self.oepnv.minuten,
                }
                if self.oepnv
                else None
            ),
            "hinweis": self.hinweis,
            "stand": RECHENSTAND,
        }

    @classmethod
    def aus_dict(cls, daten: dict[str, Any]) -> Ergebnis:
        oepnv = daten.get("oepnv")
        return cls(
            km=Decimal(daten["km"]) if daten.get("km") else None,
            oepnv=(
                dienst.oepnv_vorschlag(int(oepnv["zonen"]), int(oepnv["minuten"]))
                if isinstance(oepnv, dict)
                else None
            ),
            hinweis=str(daten.get("hinweis") or ""),
        )


#: Ein ueberlasteter Dienst (503, 429) bekommt nach so vielen Sekunden einen
#: zweiten Versuch. Mehr nicht: wer dann noch wartet, wartet umsonst.
WIEDERHOLEN_NACH_S = 1.0
_UEBERLASTET = {429, 502, 503, 504}


async def _holen(
    client: httpx.AsyncClient, methode: str, url: str, **kwargs: Any
) -> httpx.Response:
    antwort = await client.request(methode, url, **kwargs)
    if antwort.status_code in _UEBERLASTET:
        await asyncio.sleep(WIEDERHOLEN_NACH_S)
        antwort = await client.request(methode, url, **kwargs)
    antwort.raise_for_status()
    return antwort


class Ortsbuch:
    """Jede Anschrift nur einmal nachschlagen, und Photon nur nacheinander.

    Drei Personen fahren zum selben Spielort. Ohne Buch fragte jede einzeln
    nach ihm, alle gleichzeitig - und Photon antwortete am 06.12.2026 darauf
    mit 503. Gleiche Fragen teilen sich hier eine laufende Antwort.
    """

    def __init__(self, client: httpx.AsyncClient) -> None:
        self._client = client
        #: Nacheinander - auch fuer Nominatim, das hoechstens eine Frage je
        #: Sekunde moechte.
        self._photon = asyncio.Lock()
        self._photon_weg = False
        self._nominatim_zuletzt = float("-inf")
        self._orte: dict[str, asyncio.Task[tuple[float, float] | None]] = {}
        self._punkte: dict[str, asyncio.Task[str | None]] = {}

    async def koordinaten(self, adresse: str) -> tuple[float, float] | None:
        if adresse not in self._orte:
            self._orte[adresse] = asyncio.ensure_future(self._koordinaten(adresse))
        return await self._orte[adresse]

    async def vvo_punkt(self, adresse: str) -> str | None:
        if adresse not in self._punkte:
            self._punkte[adresse] = asyncio.ensure_future(self._vvo_punkt(adresse))
        return await self._punkte[adresse]

    async def _koordinaten(self, adresse: str) -> tuple[float, float] | None:
        async with self._photon:
            if not self._photon_weg:
                try:
                    return await self._aus_photon(adresse)
                except (httpx.HTTPError, ValueError, KeyError, IndexError) as fehler:
                    logger.warning("Photon antwortet nicht (%r) - weiter mit Nominatim", fehler)
                    self._photon_weg = True
            return await self._aus_nominatim(adresse)

    async def _aus_photon(self, adresse: str) -> tuple[float, float] | None:
        antwort = await _holen(
            self._client,
            "GET",
            PHOTON,
            params={"q": adresse, "limit": 1, "lang": "de"},
            timeout=PHOTON_ZEIT_S,
        )
        treffer = antwort.json().get("features") or []
        if not treffer:
            return None
        lon, lat = treffer[0]["geometry"]["coordinates"][:2]
        return float(lon), float(lat)

    async def _aus_nominatim(self, adresse: str) -> tuple[float, float] | None:
        warten = self._nominatim_zuletzt + NOMINATIM_ABSTAND_S - time.monotonic()
        if warten > 0:
            await asyncio.sleep(warten)
        self._nominatim_zuletzt = time.monotonic()
        antwort = await _holen(
            self._client,
            "GET",
            NOMINATIM,
            params={"q": adresse, "format": "jsonv2", "limit": 1, "countrycodes": "de"},
        )
        treffer = antwort.json() or []
        if not treffer:
            return None
        return float(treffer[0]["lon"]), float(treffer[0]["lat"])

    async def _vvo_punkt(self, adresse: str) -> str | None:
        antwort = await _holen(
            self._client,
            "GET",
            VVO_PUNKT,
            params={"query": adresse, "stopsOnly": "false", "format": "json"},
        )
        return dienst.vvo_kennung(antwort.json().get("Points") or [])


async def _km(buch: Ortsbuch, client: httpx.AsyncClient, start: str, ziel: str) -> Decimal | None:
    a, b = await asyncio.gather(buch.koordinaten(start), buch.koordinaten(ziel))
    if a is None or b is None:
        return None
    antwort = await _holen(
        client,
        "GET",
        OSRM.format(a=f"{a[0]},{a[1]}", b=f"{b[0]},{b[1]}"),
        params={"overview": "false"},
    )
    routen = antwort.json().get("routes") or []
    if not routen:
        return None
    return dienst.km_hin_und_zurueck(float(routen[0]["distance"]))


async def _oepnv(
    buch: Ortsbuch, client: httpx.AsyncClient, start: str, ziel: str, ankunft: str
) -> dienst.OepnvVorschlag | None:
    von, nach = await asyncio.gather(buch.vvo_punkt(start), buch.vvo_punkt(ziel))
    if von is None or nach is None:
        return None
    antwort = await _holen(
        client,
        "POST",
        VVO_FAHRT,
        json={
            "origin": von,
            "destination": nach,
            "time": ankunft,
            "isarrivaltime": True,
            "shorttermchanges": True,
        },
    )
    routen = antwort.json().get("Routes") or []
    if not routen:
        return None
    return dienst.oepnv_aus_route(routen[0])


async def _eine(
    buch: Ortsbuch, client: httpx.AsyncClient, start: str, ziel: str, ankunft: str
) -> Ergebnis:
    km, oepnv = await asyncio.gather(
        _km(buch, client, start, ziel),
        _oepnv(buch, client, start, ziel, ankunft),
        return_exceptions=True,
    )
    hinweise = []
    if isinstance(km, BaseException):
        logger.warning("Kfz-Strecke nicht gerechnet: %r", km)
        km = None
    if km is None:
        hinweise.append("Kilometer bitte von Hand eintragen")
    if isinstance(oepnv, BaseException):
        logger.warning("OePNV-Verbindung nicht gefunden: %r", oepnv)
        oepnv = None
    if oepnv is None:
        hinweise.append("Fahrpreis bitte bei dvb.de nachsehen")
    return Ergebnis(km=km, oepnv=oepnv, hinweis=" · ".join(hinweise))


async def rechnen_alle(
    starts: list[str], ziel: str, ankunft: str, client: httpx.AsyncClient | None = None
) -> list[Ergebnis]:
    """Kfz-km und OePNV fuer mehrere Startorte zu einem Ziel, gleichzeitig.
    Was scheitert, wird zum Hinweis an der jeweiligen Person."""
    eigener = client is None
    client = client or httpx.AsyncClient(headers=KOPF, timeout=ZEIT_S)
    try:
        buch = Ortsbuch(client)
        return list(await asyncio.gather(*(_eine(buch, client, s, ziel, ankunft) for s in starts)))
    finally:
        if eigener:
            await client.aclose()


async def rechnen(
    start: str, ziel: str, ankunft: str, client: httpx.AsyncClient | None = None
) -> Ergebnis:
    """Eine Strecke - wie `rechnen_alle` mit einem Startort."""
    (ergebnis,) = await rechnen_alle([start], ziel, ankunft, client)
    return ergebnis
