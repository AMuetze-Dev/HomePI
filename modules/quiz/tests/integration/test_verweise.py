"""Fragen aus anderen Katalogen verlinken - und was passiert, wenn die
Quelle verschwindet. Dazu: welche Frage schon gespielt wurde."""

from __future__ import annotations

import io
import json
import zipfile
from collections.abc import Callable
from contextlib import AbstractAsyncContextManager
from typing import Any

import pytest
from httpx import AsyncClient

pytestmark = pytest.mark.integration

Spielerfabrik = Callable[[], AbstractAsyncContextManager[AsyncClient]]
PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 64


def _frage(text: str, loesung: str = "A") -> dict[str, Any]:
    return {"text": text, "punkte": 2, "daten": {"typ": "freitext", "loesungen": [loesung]}}


async def _katalog(client: AsyncClient, titel: str, *texte: str) -> tuple[str, list[str]]:
    katalog_id: str = (await client.post("/quiz/kataloge", json={"titel": titel})).json()["id"]
    ids = [
        (await client.post(f"/quiz/kataloge/{katalog_id}/fragen", json=_frage(t))).json()["id"]
        for t in texte
    ]
    return katalog_id, ids


async def _detail(client: AsyncClient, katalog_id: str) -> dict[str, Any]:
    antwort = await client.get(f"/quiz/kataloge/{katalog_id}")
    assert antwort.status_code == 200, antwort.text
    return dict(antwort.json())


async def _spielen(
    client: AsyncClient, spieler: Spielerfabrik, katalog_id: str, frage_id: str
) -> str:
    """Eine Runde, in der Anna die Frage richtig beantwortet und sie aufgeloest wird."""
    runde = (await client.post("/quiz/leitung", json={"katalog_id": katalog_id})).json()
    rid, code = runde["id"], runde["code"]
    async with spieler() as anna:
        await anna.post(f"/quiz/runden/{code}/beitreten", json={"name": "Anna"})
        assert (
            await client.post(f"/quiz/leitung/{rid}/frage", json={"frage_id": frage_id})
        ).status_code == 200
        await client.post(f"/quiz/leitung/{rid}/zeigen", json={"timer": False})
        await anna.put(f"/quiz/runden/{code}/antwort", json={"text": "A"})
        await client.post(f"/quiz/leitung/{rid}/aufloesen")
    return str(rid)


async def test_verlinken_ordnen_und_entfernen(client: AsyncClient, leser: AsyncClient) -> None:
    quelle, (q1, q2) = await _katalog(client, "Erdkunde", "Hauptstadt?", "Fluss?")
    ziel, (z1,) = await _katalog(client, "Abend", "Eigene?")

    assert (
        await leser.post(f"/quiz/kataloge/{ziel}/verweise", json={"fragen": [q1]})
    ).status_code == 403
    antwort = await client.post(f"/quiz/kataloge/{ziel}/verweise", json={"fragen": [q1, q2]})
    assert antwort.status_code == 200, antwort.text
    fragen = antwort.json()["fragen"]
    assert [f["id"] for f in fragen] == [z1, q1, q2]
    assert fragen[0]["verlinkt_aus"] is None
    assert fragen[1]["verlinkt_aus"] == {"katalog_id": quelle, "titel": "Erdkunde"}

    # Noch einmal dieselbe: kein Doppel. Eine eigene: abgelehnt.
    nochmal = await client.post(f"/quiz/kataloge/{ziel}/verweise", json={"fragen": [q1]})
    assert len(nochmal.json()["fragen"]) == 3
    eigene = await client.post(f"/quiz/kataloge/{ziel}/verweise", json={"fragen": [z1]})
    assert eigene.status_code == 422

    liste = {k["id"]: k["anzahl_fragen"] for k in (await client.get("/quiz/kataloge")).json()}
    assert liste[ziel] == 3

    # Umsortieren mischt eigene und verlinkte; eine neue eigene kommt ans Ende.
    sortiert = await client.put(f"/quiz/kataloge/{ziel}/reihenfolge", json={"fragen": [q2, z1, q1]})
    assert [f["id"] for f in sortiert.json()["fragen"]] == [q2, z1, q1]
    z2 = (await client.post(f"/quiz/kataloge/{ziel}/fragen", json=_frage("Neu?"))).json()["id"]
    assert [f["id"] for f in (await _detail(client, ziel))["fragen"]] == [q2, z1, q1, z2]

    # Geaendert wird an der Quelle - und gilt ueberall.
    await client.put(f"/quiz/fragen/{q1}", json=_frage("Hauptstadt von Frankreich?", "Paris"))
    verlinkt = next(f for f in (await _detail(client, ziel))["fragen"] if f["id"] == q1)
    assert verlinkt["text"] == "Hauptstadt von Frankreich?"

    # Verweis entfernen laesst die Quelle stehen.
    assert (await client.delete(f"/quiz/kataloge/{ziel}/verweise/{q1}")).status_code == 204
    assert q1 not in [f["id"] for f in (await _detail(client, ziel))["fragen"]]
    assert q1 in [f["id"] for f in (await _detail(client, quelle))["fragen"]]


async def test_runde_spielt_verlinkte_fragen_und_export_nimmt_sie_mit(
    client: AsyncClient, spieler: Spielerfabrik
) -> None:
    _, (q1,) = await _katalog(client, "Quelle", "Verlinkt?")
    ziel, _ = await _katalog(client, "Ziel", "Eigen?")
    await client.post(f"/quiz/kataloge/{ziel}/verweise", json={"fragen": [q1]})

    rid = await _spielen(client, spieler, ziel, q1)
    stand = (await client.get(f"/quiz/leitung/{rid}")).json()
    assert [f["text"] for f in stand["fragen"]] == ["Eigen?", "Verlinkt?"]
    assert stand["beantwortet"] == [q1]

    export = await client.get(f"/quiz/kataloge/{ziel}/export")
    with zipfile.ZipFile(io.BytesIO(export.content)) as paket:
        katalog = json.loads(paket.read("katalog.json"))
    assert [f["text"] for f in katalog["fragen"]] == ["Eigen?", "Verlinkt?"]


async def test_geloeschte_quelle_wird_zur_kopie_samt_bild_und_verlauf(
    client: AsyncClient, spieler: Spielerfabrik
) -> None:
    quelle, (q1, q2) = await _katalog(client, "Alte Quelle", "Mit Bild?", "Einzeln?")
    await client.put(f"/quiz/fragen/{q1}/bild", content=PNG, headers={"content-type": "image/png"})
    ziel, (z1,) = await _katalog(client, "Ziel", "Eigen?")
    await client.post(f"/quiz/kataloge/{ziel}/verweise", json={"fragen": [q1, q2]})
    await client.put(f"/quiz/kataloge/{ziel}/reihenfolge", json={"fragen": [q1, z1, q2]})
    rid = await _spielen(client, spieler, ziel, q1)
    await client.post(f"/quiz/leitung/{rid}/beenden")

    # Eine einzelne Frage der Quelle loeschen ...
    assert (await client.delete(f"/quiz/fragen/{q2}")).status_code == 204
    # ... und dann den ganzen Katalog.
    assert (await client.delete(f"/quiz/kataloge/{quelle}")).status_code == 204

    fragen = (await _detail(client, ziel))["fragen"]
    assert [f["text"] for f in fragen] == ["Mit Bild?", "Eigen?", "Einzeln?"]
    kopie = fragen[0]
    assert kopie["id"] != q1
    assert kopie["verlinkt_aus"] is None
    assert kopie["herkunft"]["quelle"] == "Alte Quelle"
    assert kopie["hat_bild"] is True
    assert fragen[2]["herkunft"]["quelle"] == "Alte Quelle"

    # Die beendete Runde behaelt ihre Antwort - jetzt an der Kopie.
    auswertung = (await client.get(f"/quiz/leitung/{rid}/auswertung")).json()
    assert [(f["text"], f["richtig"]) for f in auswertung] == [("Mit Bild?", 1)]
    assert (await client.get(f"/quiz/leitung/{rid}")).json()["beantwortet"] == [kopie["id"]]
    assert kopie["gespielt"] is not None


async def test_bereits_gespielt_mit_datum(client: AsyncClient, spieler: Spielerfabrik) -> None:
    katalog_id, (gespielt, offen) = await _katalog(client, "Abend", "Schon?", "Noch nicht?")
    fragen = (await _detail(client, katalog_id))["fragen"]
    assert [f["gespielt"] for f in fragen] == [None, None]

    erste = await _spielen(client, spieler, katalog_id, gespielt)
    fragen = {f["id"]: f for f in (await _detail(client, katalog_id))["fragen"]}
    assert fragen[gespielt]["gespielt"] is not None
    assert fragen[offen]["gespielt"] is None

    # In der Runde selbst zaehlt die eigene Runde nicht als "frueher gespielt".
    stand = {f["id"]: f for f in (await client.get(f"/quiz/leitung/{erste}")).json()["fragen"]}
    assert stand[gespielt]["gespielt"] is None

    zweite = (await client.post("/quiz/leitung", json={"katalog_id": katalog_id})).json()
    neu = {f["id"]: f for f in (await client.get(f"/quiz/leitung/{zweite['id']}")).json()["fragen"]}
    assert neu[gespielt]["gespielt"] is not None
    assert neu[offen]["gespielt"] is None


async def test_eigenes_quiz_einer_runde_ohne_konto_ist_keine_quelle(
    client: AsyncClient, spieler: Spielerfabrik
) -> None:
    ziel, _ = await _katalog(client, "Ziel", "Eigen?")
    paket = json.dumps(
        {"title": "Gast", "questions": [{"type": "text", "question": "Gastfrage?"}]}
    ).encode()
    async with spieler() as gast:
        gestartet = (await gast.post("/quiz/starten/eigenes", content=paket)).json()
        gast_rid = gestartet["runde"]["id"]
        frage = (await gast.get(f"/quiz/leitung/{gast_rid}")).json()["fragen"][0]["id"]
    antwort = await client.post(f"/quiz/kataloge/{ziel}/verweise", json={"fragen": [frage]})
    assert antwort.status_code == 422
    assert "Runde ohne Konto" in antwort.json()["detail"]
