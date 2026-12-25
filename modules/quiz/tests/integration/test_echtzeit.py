"""Push statt Abfragen: Jede Aenderung an einer Runde erreicht Tafel, Handys
und Leitung sofort - als Ereignis im Stream."""

from __future__ import annotations

import asyncio
import importlib
from collections.abc import Callable
from contextlib import AbstractAsyncContextManager

import pytest
from httpx import AsyncClient

quiz_router = importlib.import_module("homepi_quiz.router")

pytestmark = pytest.mark.integration

Spielerfabrik = Callable[[], AbstractAsyncContextManager[AsyncClient]]

FREITEXT = {
    "text": "Hauptstadt?",
    "punkte": 2,
    "daten": {"typ": "freitext", "loesungen": ["Paris"]},
}


@pytest.fixture(autouse=True)
def kurze_streams(monkeypatch: pytest.MonkeyPatch) -> None:
    # Im Betrieb lebt ein Stream Minuten; im Test endet er schnell, damit
    # sich sein Inhalt lesen laesst.
    monkeypatch.setattr(quiz_router, "STROM_DAUER", 0.6)
    monkeypatch.setattr(quiz_router, "LEBENSZEICHEN", 0.1)


async def _runde(client: AsyncClient) -> tuple[str, str, str]:
    katalog_id: str = (await client.post("/quiz/kataloge", json={"titel": "Abend"})).json()["id"]
    await client.post(f"/quiz/kataloge/{katalog_id}/fragen", json=FREITEXT)
    runde = (await client.post("/quiz/leitung", json={"katalog_id": katalog_id})).json()
    frage = (await client.get(f"/quiz/leitung/{runde['id']}")).json()["fragen"][0]["id"]
    return runde["id"], runde["code"], frage


def _ereignisse(text: str) -> int:
    return text.count("event: stand")


async def test_tafel_erfaehrt_sofort_von_der_leitung(
    client: AsyncClient, spieler: Spielerfabrik
) -> None:
    rid, code, frage = await _runde(client)
    async with spieler() as tafel:

        async def leiten() -> None:
            await asyncio.sleep(0.15)
            await client.post(f"/quiz/leitung/{rid}/frage", json={"frage_id": frage})

        strom, _ = await asyncio.gather(tafel.get(f"/quiz/runden/{code}/ereignisse"), leiten())

    assert strom.status_code == 200
    assert strom.headers["content-type"].startswith("text/event-stream")
    assert strom.headers["cache-control"] == "no-cache"
    assert "retry:" in strom.text
    # Eines gleich zu Beginn (damit holt sich das Geraet den Stand nach
    # einem Wiederverbinden), eines fuer die gewaehlte Frage.
    assert _ereignisse(strom.text) == 2
    assert ": lebenszeichen" in strom.text


async def test_leitung_erfaehrt_sofort_vom_buzzer(
    client: AsyncClient, spieler: Spielerfabrik
) -> None:
    katalog_id: str = (await client.post("/quiz/kataloge", json={"titel": "Buzz"})).json()["id"]
    await client.post(
        f"/quiz/kataloge/{katalog_id}/fragen",
        json={"text": "Wer?", "punkte": 1, "daten": {"typ": "buzzer", "loesung": "Ich"}},
    )
    runde = (await client.post("/quiz/leitung", json={"katalog_id": katalog_id})).json()
    rid, code = runde["id"], runde["code"]
    frage = (await client.get(f"/quiz/leitung/{rid}")).json()["fragen"][0]["id"]
    async with spieler() as anna:
        await anna.post(f"/quiz/runden/{code}/beitreten", json={"name": "Anna"})
        await client.post(f"/quiz/leitung/{rid}/frage", json={"frage_id": frage})
        await client.post(f"/quiz/leitung/{rid}/zeigen", json={"timer": False})
        await client.post(f"/quiz/leitung/{rid}/buzzer/freigeben", json={"timer": False})

        async def buzzern() -> None:
            await asyncio.sleep(0.15)
            assert (await anna.post(f"/quiz/runden/{code}/buzzer")).status_code == 200

        strom, _ = await asyncio.gather(client.get(f"/quiz/leitung/{rid}/ereignisse"), buzzern())

    assert strom.status_code == 200
    assert _ereignisse(strom.text) == 2


async def test_abgelehnte_aktion_meldet_nichts(client: AsyncClient, spieler: Spielerfabrik) -> None:
    rid, code, _ = await _runde(client)
    async with spieler() as tafel:

        async def falsch() -> None:
            await asyncio.sleep(0.15)
            # Noch keine Frage gewaehlt: Zeigen geht nicht.
            assert (await client.post(f"/quiz/leitung/{rid}/zeigen", json={})).status_code == 409

        strom, _ = await asyncio.gather(tafel.get(f"/quiz/runden/{code}/ereignisse"), falsch())

    assert _ereignisse(strom.text) == 1


async def test_unbekannte_runde_und_fremde_leitung(
    client: AsyncClient, spieler: Spielerfabrik
) -> None:
    rid, _, _ = await _runde(client)
    async with spieler() as fremd:
        assert (await fremd.get("/quiz/runden/ZZZ999/ereignisse")).status_code == 404
        assert (await fremd.get(f"/quiz/leitung/{rid}/ereignisse")).status_code == 401


async def test_geloeschte_runde_beendet_den_stream_mit_einer_letzten_meldung(
    client: AsyncClient, spieler: Spielerfabrik
) -> None:
    rid, code, _ = await _runde(client)
    async with spieler() as tafel:

        async def loeschen() -> None:
            await asyncio.sleep(0.15)
            await client.delete(f"/quiz/leitung/{rid}")

        strom, _ = await asyncio.gather(tafel.get(f"/quiz/runden/{code}/ereignisse"), loeschen())

    # Die letzte Meldung laesst das Geraet nachfragen - und dort erfaehrt es,
    # dass es die Runde nicht mehr gibt.
    assert _ereignisse(strom.text) == 2
