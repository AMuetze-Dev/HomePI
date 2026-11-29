"""Das Ende des Abends in einer echten Runde: Bilanz am Handy, Reaktionen
auf der Tafel - und die Leitung kann sie abschalten."""

from __future__ import annotations

import asyncio
import importlib
import re
import uuid
from collections.abc import Callable
from contextlib import AbstractAsyncContextManager

import pytest
from httpx import AsyncClient

from homepi_quiz.abschluss import REAKTIONEN
from homepi_quiz.kanal import kanal

quiz_router = importlib.import_module("homepi_quiz.router")

pytestmark = pytest.mark.integration

Spielerfabrik = Callable[[], AbstractAsyncContextManager[AsyncClient]]

KLATSCHEN = REAKTIONEN[0]


def _frage(text: str, kategorie: str, loesung: str) -> dict[str, object]:
    return {
        "text": text,
        "kategorie": kategorie,
        "punkte": 2,
        "daten": {"typ": "freitext", "loesungen": [loesung]},
    }


FRAGEN = [
    _frage("Hauptstadt Frankreich?", "Erdkunde", "Paris"),
    _frage("Hauptstadt Italien?", "Erdkunde", "Rom"),
    _frage("Wer schrieb Faust?", "Literatur", "Goethe"),
]


@pytest.fixture(autouse=True)
def kurze_streams(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(quiz_router, "STROM_DAUER", 0.6)
    monkeypatch.setattr(quiz_router, "LEBENSZEICHEN", 0.1)


async def _runde(client: AsyncClient) -> tuple[str, str, list[str]]:
    katalog_id = (await client.post("/quiz/kataloge", json={"titel": "Abend"})).json()["id"]
    for frage in FRAGEN:
        await client.post(f"/quiz/kataloge/{katalog_id}/fragen", json=frage)
    runde = (await client.post("/quiz/leitung", json={"katalog_id": katalog_id})).json()
    ids = [f["id"] for f in (await client.get(f"/quiz/leitung/{runde['id']}")).json()["fragen"]]
    return runde["id"], runde["code"], ids


async def _spielen(
    client: AsyncClient, rid: str, code: str, frage: str, antworten: dict[AsyncClient, str]
) -> None:
    await client.post(f"/quiz/leitung/{rid}/frage", json={"frage_id": frage})
    await client.post(f"/quiz/leitung/{rid}/zeigen", json={"timer": False})
    for geraet, text in antworten.items():
        antwort = await geraet.put(f"/quiz/runden/{code}/antwort", json={"text": text})
        assert antwort.status_code == 200, antwort.text
    assert (await client.post(f"/quiz/leitung/{rid}/aufloesen")).status_code == 200


async def test_bilanz_erst_am_ende(client: AsyncClient, spieler: Spielerfabrik) -> None:
    rid, code, fragen = await _runde(client)
    async with spieler() as anna, spieler() as ben:
        await anna.post(f"/quiz/runden/{code}/beitreten", json={"name": "Anna"})
        await ben.post(f"/quiz/runden/{code}/beitreten", json={"name": "Ben"})
        await _spielen(client, rid, code, fragen[0], {anna: "Paris", ben: "Lyon"})
        await _spielen(client, rid, code, fragen[1], {anna: "Rom", ben: "Rom"})
        await _spielen(client, rid, code, fragen[2], {ben: "Goethe"})

        # Waehrend der Runde gibt es noch keine Bilanz.
        assert (await anna.get(f"/quiz/runden/{code}")).json()["ich"]["zusammenfassung"] is None

        assert (await client.post(f"/quiz/leitung/{rid}/beenden")).status_code == 200
        anna_bilanz = (await anna.get(f"/quiz/runden/{code}")).json()["ich"]["zusammenfassung"]
        ben_bilanz = (await ben.get(f"/quiz/runden/{code}")).json()["ich"]["zusammenfassung"]

    assert anna_bilanz == {
        "platz": 1,
        "von": 2,
        "punkte": 4,
        "richtig": 2,
        "gespielt": 3,
        "serie": 2,
        "beste_kategorie": "Erdkunde",
        "verlauf": ["richtig", "richtig", "offen"],
        "joker": 0,
        "team": None,
    }
    assert ben_bilanz["platz"] == 1
    assert ben_bilanz["verlauf"] == ["falsch", "richtig", "richtig"]
    assert ben_bilanz["beste_kategorie"] == "Literatur"


async def test_tafel_ohne_spieler_bekommt_keine_bilanz(
    client: AsyncClient, spieler: Spielerfabrik
) -> None:
    rid, code, _ = await _runde(client)
    await client.post(f"/quiz/leitung/{rid}/beenden")
    async with spieler() as tafel:
        assert (await tafel.get(f"/quiz/runden/{code}")).json()["ich"] is None


async def test_reaktion_erreicht_die_tafel_ohne_neuen_stand(
    client: AsyncClient, spieler: Spielerfabrik
) -> None:
    _, code, _ = await _runde(client)
    async with spieler() as anna, spieler() as tafel, spieler() as handy:
        await anna.post(f"/quiz/runden/{code}/beitreten", json={"name": "Anna"})
        stand = (await anna.get(f"/quiz/runden/{code}")).json()
        assert stand["reaktionen"] == list(REAKTIONEN)
        assert stand["reaktionen_an"] is True

        async def reagieren() -> int:
            await asyncio.sleep(0.15)
            return (
                await anna.post(f"/quiz/runden/{code}/reaktion", json={"zeichen": KLATSCHEN})
            ).status_code

        strom, ohne, code_ok = await asyncio.gather(
            tafel.get(f"/quiz/runden/{code}/ereignisse", params={"reaktionen": "1"}),
            handy.get(f"/quiz/runden/{code}/ereignisse"),
            reagieren(),
        )

    assert code_ok == 204
    assert f"event: reaktion\ndata: {KLATSCHEN}\n\n" in strom.text
    # Kein neuer Stand: nur das eine Ereignis zu Beginn.
    assert strom.text.count("event: stand") == 1
    # Wer keine Reaktionen will, bekommt keine.
    assert "event: reaktion" not in ohne.text
    assert ohne.text.count("event: stand") == 1


async def test_reaktion_mit_pause_und_nur_mit_spielertoken(
    client: AsyncClient, spieler: Spielerfabrik
) -> None:
    _, code, _ = await _runde(client)
    async with spieler() as anna, spieler() as fremd:
        await anna.post(f"/quiz/runden/{code}/beitreten", json={"name": "Anna"})
        adresse = f"/quiz/runden/{code}/reaktion"
        assert (await fremd.post(adresse, json={"zeichen": KLATSCHEN})).status_code == 401
        assert (await anna.post(adresse, json={"zeichen": "x"})).status_code == 409
        assert (await anna.post(adresse, json={"zeichen": KLATSCHEN})).status_code == 204
        zweite = await anna.post(adresse, json={"zeichen": KLATSCHEN})
        assert zweite.status_code == 429
        assert "drei Sekunden" in zweite.json()["detail"]


async def test_still_waehrend_die_frage_laeuft(client: AsyncClient, spieler: Spielerfabrik) -> None:
    rid, code, fragen = await _runde(client)
    async with spieler() as anna:
        await anna.post(f"/quiz/runden/{code}/beitreten", json={"name": "Anna"})
        await client.post(f"/quiz/leitung/{rid}/frage", json={"frage_id": fragen[0]})
        await client.post(f"/quiz/leitung/{rid}/zeigen", json={"timer": False})
        antwort = await anna.post(f"/quiz/runden/{code}/reaktion", json={"zeichen": KLATSCHEN})
    assert antwort.status_code == 409


async def test_leitung_schaltet_reaktionen_ab(client: AsyncClient, spieler: Spielerfabrik) -> None:
    rid, code, _ = await _runde(client)
    async with spieler() as anna:
        await anna.post(f"/quiz/runden/{code}/beitreten", json={"name": "Anna"})
        steuerung = await client.put(f"/quiz/leitung/{rid}/reaktionen", json={"an": False})
        assert steuerung.status_code == 200
        assert steuerung.json()["reaktionen_an"] is False
        assert (await anna.get(f"/quiz/runden/{code}")).json()["reaktionen_an"] is False
        abgelehnt = await anna.post(f"/quiz/runden/{code}/reaktion", json={"zeichen": KLATSCHEN})
        assert abgelehnt.status_code == 409
        assert "ausgeschaltet" in abgelehnt.json()["detail"]

        await client.put(f"/quiz/leitung/{rid}/reaktionen", json={"an": True})
        erlaubt = await anna.post(f"/quiz/runden/{code}/reaktion", json={"zeichen": KLATSCHEN})
        assert erlaubt.status_code == 204


async def test_reaktion_loest_kein_nachladen_aus(
    client: AsyncClient, spieler: Spielerfabrik
) -> None:
    rid, code, _ = await _runde(client)
    async with spieler() as anna:
        await anna.post(f"/quiz/runden/{code}/beitreten", json={"name": "Anna"})
        runde_id = uuid.UUID(rid)
        vorher = kanal.version(runde_id)
        await anna.post(f"/quiz/runden/{code}/reaktion", json={"zeichen": KLATSCHEN})
        # Die Hintergrundaufgabe laeuft nach der Antwort - kurz Zeit lassen.
        await asyncio.sleep(0.05)
        assert kanal.version(runde_id) == vorher


async def test_urkunde_als_pdf_erst_am_ende(client: AsyncClient, spieler: Spielerfabrik) -> None:
    rid, code, fragen = await _runde(client)
    async with spieler() as anna, spieler() as ben, spieler() as fremd:
        await anna.post(f"/quiz/runden/{code}/beitreten", json={"name": "Anna"})
        await ben.post(f"/quiz/runden/{code}/beitreten", json={"name": "Ben"})
        await _spielen(client, rid, code, fragen[0], {anna: "Paris", ben: "Lyon"})

        vorher = await anna.get(f"/quiz/runden/{code}/urkunde.pdf")
        assert vorher.status_code == 409
        assert "Ende" in vorher.json()["detail"]

        await client.post(f"/quiz/leitung/{rid}/beenden")
        pdf = await anna.get(f"/quiz/runden/{code}/urkunde.pdf")
        assert pdf.status_code == 200
        assert pdf.headers["content-type"] == "application/pdf"
        assert "Urkunde-Anna.pdf" in pdf.headers["content-disposition"]
        assert pdf.content.startswith(b"%PDF-")

        # Ohne Spielertoken keine Urkunde - und die Leitung bekommt alle.
        assert (await fremd.get(f"/quiz/runden/{code}/urkunde.pdf")).status_code == 401
        alle = await client.get(f"/quiz/leitung/{rid}/urkunden.pdf")
        assert alle.status_code == 200 and alle.content.startswith(b"%PDF-")
        assert len(re.findall(rb"/Type /Page\b", alle.content)) == 2
        assert (await fremd.get(f"/quiz/leitung/{rid}/urkunden.pdf")).status_code == 401
