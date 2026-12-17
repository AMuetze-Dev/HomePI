"""Kontoauszüge einlesen, zuordnen und den Monat lesen - gegen eine echte Datenbank."""

from __future__ import annotations

import base64
import datetime as dt
from typing import Any

import pytest
from httpx import AsyncClient

pytestmark = pytest.mark.integration

PFAD = "/haushaltsbuch"
HEUTE = dt.date.today()
TAG = f"{HEUTE.day:02d}.{HEUTE.month:02d}.{HEUTE.year}"
IBAN = "DE02120300000000202051"

AUSZUG = f"""﻿"Girokonto";"{IBAN}"
"Kontostand vom {TAG}:";"2.345,67 €"
""
"Buchungsdatum";"Wertstellung";"Status";"Zahlungspflichtige*r";"Zahlungsempfänger*in";"Verwendungszweck";"Umsatztyp";"IBAN";"Betrag (€)";"Gläubiger-ID";"Mandatsreferenz";"Kundenreferenz"
"{TAG}";"{TAG}";"Gebucht";"Ich";"REWE Markt";"Kartenzahlung";"Ausgang";"";"-63,40";"";"";""
"{TAG}";"{TAG}";"Gebucht";"Ich";"Telekom";"Festnetz";"Ausgang";"DE12500105170648489890";"-39,95";"DE98ZZZ09999999999";"MR-1";""
"{TAG}";"{TAG}";"Gebucht";"Ich";"Kino am Markt";"Film";"Ausgang";"";"-38,00";"";"";""
"""


def _datei(text: str, **weiter: Any) -> dict[str, Any]:
    return {
        "dateiname": "auszug.csv",
        "inhalt": base64.b64encode(text.encode("utf-8")).decode(),
        **weiter,
    }


async def _kategorie(client: AsyncClient, name: str) -> str:
    antwort = await client.post(f"{PFAD}/kategorien", json={"name": name})
    assert antwort.status_code == 201, antwort.text
    return str(antwort.json()["id"])


async def test_einlesen_legt_konto_an_und_ordnet_zu(client: AsyncClient) -> None:
    essen = await _kategorie(client, "Essen")

    antwort = await client.post(f"{PFAD}/buchungen/einlesen", json=_datei(AUSZUG))

    assert antwort.status_code == 200, antwort.text
    ergebnis = antwort.json()
    assert ergebnis["bankkonto"] == "Konto …2051"
    assert (ergebnis["neu"], ergebnis["doppelt"], ergebnis["zugeordnet"], ergebnis["offen"]) == (
        3,
        0,
        1,
        2,
    )

    (konto,) = (await client.get(f"{PFAD}/bankkonten")).json()
    assert konto["iban"] == IBAN
    assert konto["saldo"] == "2345.67"
    assert konto["buchungen"] == 3

    liste = (await client.get(f"{PFAD}/buchungen")).json()
    rewe = next(b for b in liste if b["name"] == "REWE Markt")
    assert rewe["kategorie_id"] == essen
    assert rewe["zuordnung"] == "haendler"


async def test_dieselbe_datei_zweimal_ergibt_keine_dubletten(client: AsyncClient) -> None:
    await client.post(f"{PFAD}/buchungen/einlesen", json=_datei(AUSZUG))
    zweites = (await client.post(f"{PFAD}/buchungen/einlesen", json=_datei(AUSZUG))).json()

    assert (zweites["neu"], zweites["doppelt"]) == (0, 3)
    assert len((await client.get(f"{PFAD}/buchungen")).json()) == 3


async def test_von_hand_zuordnen_und_als_regel_merken(client: AsyncClient) -> None:
    freizeit = await _kategorie(client, "Freizeit")
    await client.post(f"{PFAD}/buchungen/einlesen", json=_datei(AUSZUG))
    kino = next(
        b
        for b in (await client.get(f"{PFAD}/buchungen?offen=true")).json()
        if b["name"] == "Kino am Markt"
    )

    antwort = await client.patch(
        f"{PFAD}/buchungen/{kino['id']}", json={"kategorie_id": freizeit, "merken": "text"}
    )

    assert antwort.status_code == 200, antwort.text
    assert antwort.json()["zuordnung"] == "hand"
    (regel,) = (await client.get(f"{PFAD}/regeln")).json()
    assert (regel["feld"], regel["muster"]) == ("text", "Kino am Markt")

    # Ein neuer Auszug mit dem Kino geht jetzt von selbst unter Freizeit.
    spaeter = AUSZUG.replace("-38,00", "-12,00").replace('"Film"', '"Film 2"')
    await client.post(f"{PFAD}/buchungen/einlesen", json=_datei(spaeter))
    neue = [b for b in (await client.get(f"{PFAD}/buchungen")).json() if b["betrag"] == "-12.00"]
    assert neue[0]["zuordnung"] == "regel"
    assert neue[0]["kategorie_id"] == freizeit


async def test_regel_ohne_merkmal_ist_422_mit_meldung(client: AsyncClient) -> None:
    freizeit = await _kategorie(client, "Freizeit")
    await client.post(f"{PFAD}/buchungen/einlesen", json=_datei(AUSZUG))
    kino = next(
        b for b in (await client.get(f"{PFAD}/buchungen")).json() if b["name"] == "Kino am Markt"
    )

    antwort = await client.patch(
        f"{PFAD}/buchungen/{kino['id']}", json={"kategorie_id": freizeit, "merken": "glaeubiger"}
    )

    assert antwort.status_code == 422
    assert "Gläubiger-ID" in antwort.json()["detail"]


async def test_monat_mit_budget_und_ohne_zahlen(client: AsyncClient) -> None:
    essen = await _kategorie(client, "Essen")
    assert (
        await client.put(f"{PFAD}/budgets/{essen}", json={"betrag": "100.00"})
    ).status_code == 200
    await client.post(f"{PFAD}/buchungen/einlesen", json=_datei(AUSZUG))

    stand = (await client.get(f"{PFAD}/monat")).json()
    essen_stand = next(k for k in stand["kategorien"] if k["name"] == "Essen")
    assert essen_stand["ist"] == "63.40"
    assert essen_stand["anteil"] == 63
    assert stand["offene_buchungen"] == 2

    leer = (await client.get(f"{PFAD}/monat?zahlen=false")).json()
    assert leer["zahlen"] is False
    assert leer["alltag_ist"] is None
    assert "63.40" not in str(leer)
    assert next(k for k in leer["kategorien"] if k["name"] == "Essen")["anteil"] == 63

    ohne = (await client.get(f"{PFAD}/buchungen?zahlen=false")).json()
    assert all(b["betrag"] is None for b in ohne)


async def test_datei_ohne_iban_braucht_ein_gewaehltes_konto(client: AsyncClient) -> None:
    text = "Datum;Name;Betrag\n01.12.2026;Café;-3,20\n"

    ohne = await client.post(f"{PFAD}/buchungen/einlesen", json=_datei(text))
    assert ohne.status_code == 422
    assert "IBAN" in ohne.json()["detail"]

    konto = (await client.post(f"{PFAD}/bankkonten", json={"name": "Trade Republic"})).json()
    mit = await client.post(
        f"{PFAD}/buchungen/einlesen", json=_datei(text, bankkonto_id=konto["id"])
    )
    assert mit.status_code == 200, mit.text
    assert mit.json()["bankkonto"] == "Trade Republic"


async def test_kaputtes_base64_ist_eine_lesbare_meldung(client: AsyncClient) -> None:
    antwort = await client.post(
        f"{PFAD}/buchungen/einlesen", json={"dateiname": "x.csv", "inhalt": "@@@"}
    )

    assert antwort.status_code == 422
    assert "beschädigt" in antwort.json()["detail"]


async def test_ansicht_je_benutzer(client: AsyncClient, leser: AsyncClient) -> None:
    assert (await client.get(f"{PFAD}/ansicht")).json() == {"ansicht": "einfach", "zahlen": True}

    await client.put(f"{PFAD}/ansicht", json={"ansicht": "detailliert"})
    await client.put(f"{PFAD}/ansicht", json={"zahlen": False})

    assert (await client.get(f"{PFAD}/ansicht")).json() == {
        "ansicht": "detailliert",
        "zahlen": False,
    }
    # Der andere Benutzer bleibt, wo er war - und darf seine Ansicht setzen.
    assert (await leser.get(f"{PFAD}/ansicht")).json()["ansicht"] == "einfach"
    assert (await leser.put(f"{PFAD}/ansicht", json={"ansicht": "detailliert"})).status_code == 200


async def test_leser_darf_nicht_einlesen(leser: AsyncClient) -> None:
    antwort = await leser.post(f"{PFAD}/buchungen/einlesen", json=_datei(AUSZUG))

    assert antwort.status_code == 403


async def test_bankkonto_entfernen_nimmt_die_buchungen_mit(client: AsyncClient) -> None:
    ergebnis = (await client.post(f"{PFAD}/buchungen/einlesen", json=_datei(AUSZUG))).json()

    antwort = await client.delete(f"{PFAD}/bankkonten/{ergebnis['bankkonto_id']}")

    assert antwort.status_code == 204
    assert (await client.get(f"{PFAD}/buchungen")).json() == []


async def test_bankkonto_dem_plan_zuordnen_und_wieder_loesen(client: AsyncClient) -> None:
    plan = (await client.post(f"{PFAD}/konten", json={"name": "Giro", "art": "verteiler"})).json()
    konto = (
        await client.post(f"{PFAD}/bankkonten", json={"name": "DKB", "konto_id": plan["id"]})
    ).json()
    assert konto["konto_id"] == plan["id"]

    geloest = await client.patch(f"{PFAD}/bankkonten/{konto['id']}", json={"konto_id": None})

    assert geloest.json()["konto_id"] is None
