"""Der Draht zu den Routendiensten - mit nachgestellten Antworten.

Hier wird nur geprueft, dass die Antworten richtig gelesen und Ausfaelle zu
Hinweisen werden. Ob die Dienste wirklich so antworten, zeigt der Browser.
"""

from __future__ import annotations

from decimal import Decimal

import httpx
import pytest

from homepi_schiedsrichter import strecke


@pytest.fixture(autouse=True)
def nicht_warten(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(strecke, "WIEDERHOLEN_NACH_S", 0.0)
    monkeypatch.setattr(strecke, "NOMINATIM_ABSTAND_S", 0.0)


ROUTE = {
    "Duration": 38,
    "NumberOfFareZones": "1 Tarifzone",
    "PartialRoutes": [
        {"Mot": {"Type": "Tram"}, "Duration": 7},
        {"Mot": {"Type": "Bus"}, "Duration": 20},
        {"Mot": {"Type": "Footpath"}, "Duration": 9},
    ],
}


def _antworten(anfrage: httpx.Request) -> httpx.Response:
    url = str(anfrage.url)
    if url.startswith(strecke.PHOTON):
        return httpx.Response(200, json={"features": [{"geometry": {"coordinates": [13.7, 51.0]}}]})
    if "project-osrm" in url:
        return httpx.Response(200, json={"code": "Ok", "routes": [{"distance": 10270}]})
    if url.startswith(strecke.VVO_PUNKT):
        return httpx.Response(200, json={"Points": ["33000037|||Postplatz|1|2|0||"]})
    if url.startswith(strecke.VVO_FAHRT):
        return httpx.Response(200, json={"Routes": [ROUTE]})
    return httpx.Response(404)


async def test_km_und_oepnv() -> None:
    async with httpx.AsyncClient(transport=httpx.MockTransport(_antworten)) as client:
        ergebnis = await strecke.rechnen("A", "B", "2026-12-06T10:15:00", client)
    assert ergebnis.km == Decimal(21)
    assert ergebnis.oepnv is not None
    assert ergebnis.oepnv.minuten == 29
    assert ergebnis.hinweis == ""


async def test_ausfall_wird_zum_hinweis() -> None:
    def kaputt(anfrage: httpx.Request) -> httpx.Response:
        return httpx.Response(503)

    async with httpx.AsyncClient(transport=httpx.MockTransport(kaputt)) as client:
        ergebnis = await strecke.rechnen("A", "B", "2026-12-06T10:15:00", client)
    assert ergebnis.km is None
    assert ergebnis.oepnv is None
    assert (
        ergebnis.hinweis
        == "Kilometer bitte von Hand eintragen · Fahrpreis bitte bei dvb.de nachsehen"
    )


async def test_nichts_gefunden() -> None:
    def leer(anfrage: httpx.Request) -> httpx.Response:
        url = str(anfrage.url)
        if url.startswith(strecke.PHOTON):
            return httpx.Response(200, json={"features": []})
        if url.startswith(strecke.VVO_PUNKT):
            return httpx.Response(200, json={"Points": []})
        return httpx.Response(404)

    async with httpx.AsyncClient(transport=httpx.MockTransport(leer)) as client:
        ergebnis = await strecke.rechnen("A", "B", "2026-12-06T10:15:00", client)
    assert (ergebnis.km, ergebnis.oepnv) == (None, None)


async def test_keine_route() -> None:
    def ohne_route(anfrage: httpx.Request) -> httpx.Response:
        url = str(anfrage.url)
        if "project-osrm" in url:
            return httpx.Response(200, json={"code": "NoRoute", "routes": []})
        if url.startswith(strecke.VVO_FAHRT):
            return httpx.Response(200, json={"Routes": []})
        return _antworten(anfrage)

    async with httpx.AsyncClient(transport=httpx.MockTransport(ohne_route)) as client:
        ergebnis = await strecke.rechnen("A", "B", "2026-12-06T10:15:00", client)
    assert (ergebnis.km, ergebnis.oepnv) == (None, None)


def test_ergebnis_hin_und_zurueck_durch_die_datenbank() -> None:
    ergebnis = strecke.Ergebnis(
        km=Decimal(21), oepnv=strecke.dienst.oepnv_vorschlag(zonen=2, minuten=40), hinweis=""
    )
    zurueck = strecke.Ergebnis.aus_dict(ergebnis.als_dict())
    assert zurueck == ergebnis
    assert strecke.Ergebnis.aus_dict({"km": None, "oepnv": None}).km is None


async def test_eigener_client_wenn_keiner_kommt(monkeypatch) -> None:
    urspruenglich = httpx.AsyncClient

    def mit_attrappe(*args, **kwargs):
        kwargs["transport"] = httpx.MockTransport(_antworten)
        return urspruenglich(*args, **kwargs)

    monkeypatch.setattr(strecke.httpx, "AsyncClient", mit_attrappe)
    ergebnis = await strecke.rechnen("A", "B", "2026-12-06T10:15:00")
    assert ergebnis.km == Decimal(21)


async def test_der_spielort_wird_fuer_alle_nur_einmal_nachgeschlagen() -> None:
    """Drei Personen, ein Spielort. Photon antwortete am 06.12.2026 auf drei
    gleichzeitige Fragen nach derselben Anschrift mit 503."""
    gesehen: list[httpx.Request] = []

    def zaehlen(anfrage: httpx.Request) -> httpx.Response:
        gesehen.append(anfrage)
        return _antworten(anfrage)

    async with httpx.AsyncClient(transport=httpx.MockTransport(zaehlen)) as client:
        ergebnisse = await strecke.rechnen_alle(
            ["A", "B", "C"], "Platz", "2026-12-06T10:15:00", client
        )

    assert [e.km for e in ergebnisse] == [Decimal(21)] * 3
    photon = [a.url.params["q"] for a in gesehen if str(a.url).startswith(strecke.PHOTON)]
    vvo = [a.url.params["query"] for a in gesehen if str(a.url).startswith(strecke.VVO_PUNKT)]
    assert sorted(photon) == ["A", "B", "C", "Platz"]
    assert sorted(vvo) == ["A", "B", "C", "Platz"]


async def test_ein_ueberlasteter_dienst_bekommt_einen_zweiten_versuch() -> None:
    versuche: dict[str, int] = {}

    def erst_beim_zweiten(anfrage: httpx.Request) -> httpx.Response:
        url = str(anfrage.url)
        if url.startswith(strecke.PHOTON):
            q = anfrage.url.params["q"]
            versuche[q] = versuche.get(q, 0) + 1
            if versuche[q] == 1:
                return httpx.Response(503)
        return _antworten(anfrage)

    async with httpx.AsyncClient(transport=httpx.MockTransport(erst_beim_zweiten)) as client:
        ergebnis = await strecke.rechnen("A", "B", "2026-12-06T10:15:00", client)

    assert ergebnis.km == Decimal(21)
    assert versuche == {"A": 2, "B": 2}


def _ohne_photon(gesehen: list[httpx.Request]):  # type: ignore[no-untyped-def]
    def handler(anfrage: httpx.Request) -> httpx.Response:
        gesehen.append(anfrage)
        url = str(anfrage.url)
        if url.startswith(strecke.PHOTON):
            return httpx.Response(503)
        if url.startswith(strecke.NOMINATIM):
            return httpx.Response(200, json=[{"lat": "51.05", "lon": "13.74"}])
        return _antworten(anfrage)

    return handler


async def test_faellt_photon_aus_hilft_nominatim() -> None:
    """Am 06.12.2026 war Photon eine Stunde lang nicht erreichbar."""
    gesehen: list[httpx.Request] = []
    async with httpx.AsyncClient(transport=httpx.MockTransport(_ohne_photon(gesehen))) as client:
        ergebnis = await strecke.rechnen("A", "B", "2026-12-06T10:15:00", client)
    assert ergebnis.km == Decimal(21)
    assert ergebnis.hinweis == ""


async def test_nach_einem_photon_ausfall_wird_es_nicht_mehr_gefragt() -> None:
    gesehen: list[httpx.Request] = []
    async with httpx.AsyncClient(transport=httpx.MockTransport(_ohne_photon(gesehen))) as client:
        await strecke.rechnen_alle(["A", "B", "C"], "Platz", "2026-12-06T10:15:00", client)
    photon = [a for a in gesehen if str(a.url).startswith(strecke.PHOTON)]
    nominatim = [a for a in gesehen if str(a.url).startswith(strecke.NOMINATIM)]
    assert len(photon) == 2  # einmal und der zweite Versuch
    assert len(nominatim) == 4
