"""Vorschläge annehmen und ignorieren, Jahr und Statistik - gegen eine echte Datenbank."""

from __future__ import annotations

import base64
import datetime as dt
from typing import Any

import pytest
from httpx import AsyncClient

pytestmark = pytest.mark.integration

PFAD = "/haushaltsbuch"
IBAN = "DE02120300000000202051"
KOPF = (
    '"Buchungsdatum";"Wertstellung";"Status";"Zahlungspflichtige*r";"Zahlungsempfänger*in";'
    '"Verwendungszweck";"Umsatztyp";"IBAN";"Betrag (€)";"Gläubiger-ID";"Mandatsreferenz";'
    '"Kundenreferenz"'
)


def _monat_zurueck(schritte: int, tag: int = 3) -> dt.date:
    heute = dt.date.today()
    index = heute.year * 12 + heute.month - 1 - schritte
    return dt.date(index // 12, index % 12 + 1, tag)


def _zeile(tag: dt.date, name: str, betrag: str, glaeubiger: str = "") -> str:
    t = tag.strftime("%d.%m.%Y")
    return f'"{t}";"{t}";"Gebucht";"Ich";"{name}";"";"Ausgang";"";"{betrag}";"{glaeubiger}";"";""'


def _auszug(*zeilen: str) -> dict[str, Any]:
    text = "\n".join([f'﻿"Girokonto";"{IBAN}"', '""', KOPF, *zeilen, ""])
    return {"dateiname": "auszug.csv", "inhalt": base64.b64encode(text.encode()).decode()}


TELEKOM = [
    _zeile(_monat_zurueck(s), "Telekom", "-39,95", "DE98ZZZ09999999999") for s in (4, 3, 2, 1)
]


async def _einlesen(client: AsyncClient, *zeilen: str) -> None:
    antwort = await client.post(f"{PFAD}/buchungen/einlesen", json=_auszug(*zeilen))
    assert antwort.status_code == 200, antwort.text


async def _konto(client: AsyncClient) -> str:
    antwort = await client.post(f"{PFAD}/konten", json={"name": "Gemeinsam"})
    assert antwort.status_code == 201, antwort.text
    return str(antwort.json()["id"])


async def test_wiederkehrende_lastschrift_wird_vorgeschlagen(client: AsyncClient) -> None:
    await _einlesen(client, *TELEKOM)

    (v,) = (await client.get(f"{PFAD}/vorschlaege")).json()

    assert (v["art"], v["name"], v["intervall_monate"], v["betrag"]) == (
        "neu",
        "Telekom",
        1,
        "39.95",
    )
    assert len(v["belege"]) == 4
    assert "merkmal" not in v

    (ohne,) = (await client.get(f"{PFAD}/vorschlaege?zahlen=false")).json()
    assert ohne["betrag"] is None
    assert all(b["betrag"] is None for b in ohne["belege"])


async def test_annehmen_legt_posten_und_regel_an(client: AsyncClient) -> None:
    await _einlesen(client, *TELEKOM)
    (v,) = (await client.get(f"{PFAD}/vorschlaege")).json()

    ohne_konto = await client.post(
        f"{PFAD}/vorschlaege/annehmen", json={"schluessel": v["schluessel"]}
    )
    assert ohne_konto.status_code == 422
    assert ohne_konto.json()["title"] == "Konto fehlt"

    konto = await _konto(client)
    antwort = await client.post(
        f"{PFAD}/vorschlaege/annehmen",
        json={"schluessel": v["schluessel"], "konto_id": konto, "name": "Festnetz"},
    )

    assert antwort.status_code == 200, antwort.text
    ergebnis = antwort.json()
    assert (ergebnis["art"], ergebnis["neu_zugeordnet"]) == ("neu", 4)
    (posten,) = (await client.get(f"{PFAD}/posten")).json()
    assert (posten["name"], posten["betrag"], posten["konto_id"]) == ("Festnetz", "39.95", konto)
    (regel,) = (await client.get(f"{PFAD}/regeln")).json()
    assert (regel["feld"], regel["posten_id"]) == ("glaeubiger", posten["id"])
    assert (await client.get(f"{PFAD}/vorschlaege")).json() == []


async def test_konto_kommt_vom_bankkonto(client: AsyncClient) -> None:
    await _einlesen(client, *TELEKOM)
    konto = await _konto(client)
    (bank,) = (await client.get(f"{PFAD}/bankkonten")).json()
    await client.patch(f"{PFAD}/bankkonten/{bank['id']}", json={"konto_id": konto})
    (v,) = (await client.get(f"{PFAD}/vorschlaege")).json()

    antwort = await client.post(
        f"{PFAD}/vorschlaege/annehmen", json={"schluessel": v["schluessel"]}
    )

    assert antwort.status_code == 200, antwort.text
    (posten,) = (await client.get(f"{PFAD}/posten")).json()
    assert posten["konto_id"] == konto


async def test_geaenderter_betrag_wird_uebernommen(client: AsyncClient) -> None:
    await _einlesen(client, *TELEKOM)
    konto = await _konto(client)
    (v,) = (await client.get(f"{PFAD}/vorschlaege")).json()
    await client.post(
        f"{PFAD}/vorschlaege/annehmen", json={"schluessel": v["schluessel"], "konto_id": konto}
    )

    await _einlesen(client, _zeile(_monat_zurueck(0), "Telekom", "-44,95", "DE98ZZZ09999999999"))
    (geaendert,) = (await client.get(f"{PFAD}/vorschlaege")).json()
    assert (geaendert["art"], geaendert["betrag"], geaendert["bisher"]) == (
        "geaendert",
        "44.95",
        "39.95",
    )

    antwort = await client.post(
        f"{PFAD}/vorschlaege/annehmen", json={"schluessel": geaendert["schluessel"]}
    )

    assert antwort.status_code == 200, antwort.text
    (posten,) = (await client.get(f"{PFAD}/posten")).json()
    assert posten["betrag"] == "44.95"


async def test_ignorieren_und_unbekannter_vorschlag(client: AsyncClient) -> None:
    await _einlesen(client, *TELEKOM)
    (v,) = (await client.get(f"{PFAD}/vorschlaege")).json()

    antwort = await client.post(
        f"{PFAD}/vorschlaege/ignorieren", json={"schluessel": v["schluessel"]}
    )
    assert antwort.status_code == 204
    assert (await client.get(f"{PFAD}/vorschlaege")).json() == []
    # zweimal ist kein Fehler
    zweimal = await client.post(
        f"{PFAD}/vorschlaege/ignorieren", json={"schluessel": v["schluessel"]}
    )
    assert zweimal.status_code == 204

    weg = await client.post(f"{PFAD}/vorschlaege/annehmen", json={"schluessel": v["schluessel"]})
    assert weg.status_code == 404
    assert "nicht mehr" in weg.json()["detail"]


async def test_jahr_und_statistik(client: AsyncClient) -> None:
    await _einlesen(client, *TELEKOM, _zeile(_monat_zurueck(1, 5), "Arbeitgeber", "2.000,00"))
    stichtag = dt.date.today()

    jahr = (await client.get(f"{PFAD}/jahr?jahr={_monat_zurueck(1).year}")).json()
    monat = jahr["monate"][_monat_zurueck(1).month - 1]
    assert (monat["hat_buchungen"], monat["einnahmen"], monat["ausgaben"]) == (
        True,
        "2000.00",
        "39.95",
    )
    ohne = (await client.get(f"{PFAD}/jahr?zahlen=false")).json()
    assert ohne["zahlen"] is False and ohne["einnahmen"] is None

    stat = (await client.get(f"{PFAD}/statistik?stichtag={stichtag}")).json()
    assert stat["monate"] == 4
    assert stat["wochentage"][0]["name"] == "Montag"
    assert (await client.get(f"{PFAD}/statistik?zahlen=false")).json()["zahlen"] is False
