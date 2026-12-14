"""Der Router gegen eine echte Datenbank.

make dev
uv run pytest -m 'not smoke'
"""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from datetime import date
from decimal import Decimal
from pathlib import Path
from typing import Any

import httpx
import pytest
from homepi_core.auth import Rolle
from httpx import AsyncClient

from homepi_einkaufsliste import abruf, speicher
from homepi_einkaufsliste.dienst import Angebot, Kette

Anmelden = Callable[[Rolle], Awaitable[AsyncClient]]

pytestmark = pytest.mark.integration

BASIS = "/einkaufsliste"
DATEN = Path(__file__).parents[1] / "daten"
TAG = "2026-12-17"


def angebot(titel: str, preis: str, streichpreis: str | None, kette: Kette) -> Angebot:
    return Angebot(
        kette=kette,
        kennung=f"{kette}-{titel}",
        titel=titel,
        menge="je 1 l",
        preis=Decimal(preis),
        streichpreis=Decimal(streichpreis) if streichpreis else None,
        streichpreis_art="statt" if streichpreis else None,
        grundpreis=None,
        grundeinheit=None,
        bedingung=None,
        gueltig_von=date(2026, 12, 14),
        gueltig_bis=date(2026, 12, 19),
        bild=None,
        link=None,
    )


async def angebote_einspielen(app: Any, *angebote: Angebot) -> None:
    from datetime import UTC, datetime

    async with app.state.homepi.db.session() as sitzung:
        for kette in {a.kette for a in angebote}:
            await speicher.angebote_ersetzen(
                sitzung, kette, [a for a in angebote if a.kette is kette], datetime.now(UTC), None
            )


async def anlegen(client: AsyncClient, text: str, anzahl: int = 1) -> dict[str, Any]:
    antwort = await client.post(f"{BASIS}/eintraege", json={"text": text, "anzahl": anzahl})
    assert antwort.status_code == 201, antwort.text
    return antwort.json()


# --- Liste -------------------------------------------------------------------


async def test_leere_liste_mit_allen_ketten_im_abrufstatus(client: AsyncClient) -> None:
    stand = (await client.get(f"{BASIS}/stand", params={"tag": TAG})).json()

    assert stand["eintraege"] == []
    assert stand["empfehlung"]["rangliste"] == []
    assert [a["kette"] for a in stand["abrufe"]] == ["penny", "aldi_nord", "kaufland", "netto"]
    assert all(a["letzter_erfolg"] is None for a in stand["abrufe"])


async def test_stand_ohne_tag_nimmt_heute(client: AsyncClient) -> None:
    antwort = await client.get(f"{BASIS}/stand")

    assert antwort.status_code == 200
    assert antwort.json()["tag"]


async def test_eintragen_mit_anzahl(client: AsyncClient) -> None:
    eintrag = await anlegen(client, "  Milch  ", 2)

    assert (eintrag["text"], eintrag["anzahl"], eintrag["erledigt"]) == ("Milch", 2, False)
    liste = (await client.get(f"{BASIS}/eintraege")).json()
    assert [e["text"] for e in liste] == ["Milch"]


async def test_leerer_text_wird_abgelehnt(client: AsyncClient) -> None:
    antwort = await client.post(f"{BASIS}/eintraege", json={"text": "   "})

    assert antwort.status_code == 422


async def test_abhaken_und_erledigte_entfernen(client: AsyncClient) -> None:
    milch = await anlegen(client, "Milch")
    await anlegen(client, "Brot")

    antwort = await client.patch(f"{BASIS}/eintraege/{milch['id']}", json={"erledigt": True})
    assert antwort.json()["erledigt"] is True

    entfernt = await client.post(f"{BASIS}/eintraege/erledigte-entfernen")
    assert entfernt.json() == {"entfernt": 1}
    assert [e["text"] for e in (await client.get(f"{BASIS}/eintraege")).json()] == ["Brot"]


async def test_aeltere_offline_aenderung_verliert(client: AsyncClient) -> None:
    """Je Feld gilt die juengste Aenderung - auch wenn die aeltere spaeter ankommt."""
    milch = await anlegen(client, "Milch")
    pfad = f"{BASIS}/eintraege/{milch['id']}"

    await client.patch(pfad, json={"erledigt": True, "geaendert_am": "2030-01-01T10:00:00Z"})
    await client.patch(pfad, json={"anzahl": 3})
    spaet = await client.patch(
        pfad, json={"erledigt": False, "geaendert_am": "2020-01-01T09:00:00Z"}
    )

    assert spaet.json()["erledigt"] is True
    assert spaet.json()["anzahl"] == 3


async def test_entfernter_eintrag_gewinnt(client: AsyncClient) -> None:
    milch = await anlegen(client, "Milch")
    pfad = f"{BASIS}/eintraege/{milch['id']}"

    assert (await client.delete(pfad)).status_code == 204
    assert (await client.delete(pfad)).status_code == 204
    antwort = await client.patch(pfad, json={"erledigt": True})
    assert antwort.status_code == 404
    assert "entfernt" in antwort.json()["detail"]


# --- Empfehlung --------------------------------------------------------------


async def test_empfehlung_nach_ersparnis(app: Any, client: AsyncClient) -> None:
    await angebote_einspielen(
        app,
        angebot("Krombacher Pils 20x0,5 l", "10.99", "16.99", Kette.KAUFLAND),
        angebot("Vollmilch", "0.89", "1.09", Kette.ALDI_NORD),
        angebot("Frische Vollmilch", "0.79", None, Kette.PENNY),
    )
    await anlegen(client, "Bier")
    await anlegen(client, "Milch", 2)
    await anlegen(client, "Nutella")

    empfehlung = (await client.get(f"{BASIS}/stand", params={"tag": TAG})).json()["empfehlung"]

    assert empfehlung["empfohlen"] == "kaufland"
    assert [(k["kette"], k["ersparnis"]) for k in empfehlung["rangliste"]] == [
        ("kaufland", 6.0),
        ("aldi_nord", 0.4),
    ]
    assert [k["kette"] for k in empfehlung["ohne_rangliste"]] == ["penny"]
    assert empfehlung["ohne_treffer"] == ["Nutella"]
    treffer = empfehlung["rangliste"][0]["treffer"][0]
    assert treffer["begriff"] == "Bier"
    assert treffer["angebot"]["preis"] == 10.99


async def test_erledigte_zaehlen_nicht(app: Any, client: AsyncClient) -> None:
    await angebote_einspielen(app, angebot("Vollmilch", "0.89", "1.09", Kette.ALDI_NORD))
    milch = await anlegen(client, "Milch")
    await client.patch(f"{BASIS}/eintraege/{milch['id']}", json={"erledigt": True})

    empfehlung = (await client.get(f"{BASIS}/stand", params={"tag": TAG})).json()["empfehlung"]

    assert empfehlung["rangliste"] == []


async def test_falschmeldung_zaehlt_bis_zur_bestaetigung(
    app: Any, client: AsyncClient, anmelden: Anmelden
) -> None:
    await angebote_einspielen(app, angebot("Vollmilch Joghurt", "0.49", "0.99", Kette.ALDI_NORD))
    await anlegen(client, "Milch")
    nutzer = await anmelden(Rolle.NUTZER)
    meldung_daten = {"begriff": "Milch", "produkt": "Vollmilch Joghurt", "kette": "aldi_nord"}

    gemeldet = await nutzer.post(f"{BASIS}/meldungen", json=meldung_daten)
    assert gemeldet.status_code == 201
    nochmal = await nutzer.post(f"{BASIS}/meldungen", json=meldung_daten)
    assert nochmal.json()["id"] == gemeldet.json()["id"]

    stand = (await client.get(f"{BASIS}/stand", params={"tag": TAG})).json()
    assert stand["offene_meldungen"] == 1
    treffer = stand["empfehlung"]["rangliste"][0]["treffer"][0]
    assert treffer["gemeldet"] is True

    # Der Nutzer darf nicht selbst entscheiden.
    verboten = await nutzer.post(f"{BASIS}/meldungen/{gemeldet.json()['id']}/bestaetigen")
    assert verboten.status_code == 403

    bestaetigt = await client.post(f"{BASIS}/meldungen/{gemeldet.json()['id']}/bestaetigen")
    assert bestaetigt.json()["status"] == "bestaetigt"
    assert bestaetigt.json()["entschieden_von"] == "Verwalter0"

    stand = (await client.get(f"{BASIS}/stand", params={"tag": TAG})).json()
    assert stand["empfehlung"]["rangliste"] == []
    assert stand["offene_meldungen"] == 0

    zweimal = await client.post(f"{BASIS}/meldungen/{gemeldet.json()['id']}/ablehnen")
    assert zweimal.status_code == 409
    alle = (await client.get(f"{BASIS}/meldungen", params={"status": "bestaetigt"})).json()
    assert [m["produkt"] for m in alle] == ["Vollmilch Joghurt"]


async def test_meldung_ablehnen_laesst_die_zuordnung(app: Any, client: AsyncClient) -> None:
    gemeldet = await client.post(
        f"{BASIS}/meldungen", json={"begriff": "Milch", "produkt": "H-Milch", "kette": "netto"}
    )

    abgelehnt = await client.post(f"{BASIS}/meldungen/{gemeldet.json()['id']}/ablehnen")

    assert abgelehnt.json()["status"] == "abgelehnt"
    assert (await client.get(f"{BASIS}/meldungen")).json() == []


async def test_unbekannte_meldung(client: AsyncClient) -> None:
    antwort = await client.post(
        f"{BASIS}/meldungen/00000000-0000-0000-0000-000000000000/bestaetigen"
    )

    assert antwort.status_code == 404


# --- Begriffe ----------------------------------------------------------------


async def test_grundstock_ist_da(client: AsyncClient) -> None:
    begriffe = (await client.get(f"{BASIS}/begriffe")).json()

    assert len(begriffe) >= 30
    milch = next(b for b in begriffe if b["name"] == "Milch")
    assert "H-Milch" in milch["unterbegriffe"]


async def test_begriff_anlegen_aendern_entfernen(client: AsyncClient) -> None:
    angelegt = await client.post(
        f"{BASIS}/begriffe",
        json={
            "name": " Senf ",
            "unterbegriffe": ["Dijonsenf", "", "dijonsenf"],
            "ausschluesse": [],
        },
    )
    assert angelegt.status_code == 201
    assert angelegt.json()["unterbegriffe"] == ["Dijonsenf"]
    pfad = f"{BASIS}/begriffe/{angelegt.json()['id']}"

    doppelt = await client.post(f"{BASIS}/begriffe", json={"name": "senf"})
    assert doppelt.status_code == 409

    geaendert = await client.put(pfad, json={"name": "Senf", "unterbegriffe": ["Mostrich"]})
    assert geaendert.json()["unterbegriffe"] == ["Mostrich"]

    assert (await client.delete(pfad)).status_code == 204
    assert (await client.put(pfad, json={"name": "Senf"})).status_code == 404

    wieder = await client.post(f"{BASIS}/begriffe", json={"name": "Senf"})
    assert wieder.status_code == 201
    assert wieder.json()["id"] == angelegt.json()["id"]


async def test_umbenennen_auf_vorhandenen_namen(client: AsyncClient) -> None:
    senf = (await client.post(f"{BASIS}/begriffe", json={"name": "Senf"})).json()

    antwort = await client.put(f"{BASIS}/begriffe/{senf['id']}", json={"name": "Milch"})

    assert antwort.status_code == 409


# --- Rechte ------------------------------------------------------------------


async def test_leser_sieht_darf_aber_nichts_aendern(
    client: AsyncClient, anmelden: Anmelden
) -> None:
    milch = await anlegen(client, "Milch")
    leser = await anmelden(Rolle.LESER)

    assert (await leser.get(f"{BASIS}/stand")).status_code == 200
    assert (await leser.get(f"{BASIS}/begriffe")).status_code == 200
    verboten = [
        await leser.post(f"{BASIS}/eintraege", json={"text": "Brot"}),
        await leser.patch(f"{BASIS}/eintraege/{milch['id']}", json={"erledigt": True}),
        await leser.delete(f"{BASIS}/eintraege/{milch['id']}"),
        await leser.post(f"{BASIS}/eintraege/erledigte-entfernen"),
        await leser.post(
            f"{BASIS}/meldungen", json={"begriff": "Milch", "produkt": "X", "kette": "netto"}
        ),
        await leser.post(f"{BASIS}/abruf"),
    ]
    assert [a.status_code for a in verboten] == [403] * len(verboten)


async def test_nutzer_pflegt_keine_begriffe(anmelden: Anmelden) -> None:
    nutzer = await anmelden(Rolle.NUTZER)

    assert (await nutzer.post(f"{BASIS}/eintraege", json={"text": "Brot"})).status_code == 201
    assert (await nutzer.post(f"{BASIS}/begriffe", json={"name": "Senf"})).status_code == 403


# --- Abruf -------------------------------------------------------------------


def _seiten(anfrage: httpx.Request) -> httpx.Response:
    """Die gekuerzten echten Seiten statt des Netzes."""
    adresse = str(anfrage.url)
    if "penny.de" in adresse:
        return httpx.Response(200, text=(DATEN / "penny.html").read_text(encoding="utf-8"))
    if "aldi-nord.de/angebote.html" in adresse:
        return httpx.Response(200, text=(DATEN / "aldi_nord.html").read_text(encoding="utf-8"))
    if "kaufland.de" in adresse:
        assert anfrage.headers["cookie"] == f"x-aem-variant={abruf.KAUFLAND_FILIALE}"
        if "next" in adresse:
            return httpx.Response(200, text="<html>noch nichts</html>")
        return httpx.Response(200, text=(DATEN / "kaufland.html").read_text(encoding="utf-8"))
    if adresse == "https://netto.de/angebote/":
        links = '<a href="/angebote/spar-stars/">x</a><a href="/angebote/fehlt/">y</a>'
        return httpx.Response(200, text=links + (DATEN / "netto.html").read_text(encoding="utf-8"))
    if adresse == "https://netto.de/angebote/spar-stars/":
        return httpx.Response(200, text=(DATEN / "netto.html").read_text(encoding="utf-8"))
    return httpx.Response(404)


async def test_abruf_speichert_angebote_und_status(app: Any, client: AsyncClient) -> None:
    transport = httpx.MockTransport(_seiten)
    async with (
        httpx.AsyncClient(transport=transport) as netz,
        app.state.homepi.db.session() as sitzung,
    ):
        await abruf.aktualisiere(sitzung, client=netz)

    stand = (await client.get(f"{BASIS}/stand", params={"tag": TAG})).json()
    abrufe = {a["kette"]: a for a in stand["abrufe"]}
    # Penny: die Hauptseite reicht. Aldi: Vorschau fehlt (404) - kein Fehler.
    assert abrufe["penny"]["anzahl"] == 7
    assert abrufe["aldi_nord"]["anzahl"] == 4
    assert abrufe["kaufland"]["anzahl"] == 4
    # Netto: Uebersicht und Unterseite zeigen dieselben Karten - einmal gezaehlt;
    # die fehlende Unterseite (404) ist kein Fehler der Kette.
    assert abrufe["netto"]["anzahl"] == 7
    assert all(a["fehler"] is None for a in abrufe.values())


async def test_gescheiterter_abruf_behaelt_die_alten_angebote(
    app: Any, client: AsyncClient
) -> None:
    await angebote_einspielen(app, angebot("Vollmilch", "0.89", "1.09", Kette.ALDI_NORD))
    await anlegen(client, "Milch")
    transport = httpx.MockTransport(lambda _: httpx.Response(503))
    async with (
        httpx.AsyncClient(transport=transport) as netz,
        app.state.homepi.db.session() as sitzung,
    ):
        await abruf.aktualisiere(sitzung, client=netz)

    stand = (await client.get(f"{BASIS}/stand", params={"tag": TAG})).json()
    aldi = next(a for a in stand["abrufe"] if a["kette"] == "aldi_nord")
    assert "503" in aldi["fehler"]
    assert aldi["letzter_erfolg"] is not None
    assert stand["empfehlung"]["rangliste"][0]["kette"] == "aldi_nord"
