"""Themenbloecke und Statistik in einer echten Runde - und die Tafel, die
die Leitung umschaltet."""

from __future__ import annotations

from collections.abc import Callable
from contextlib import AbstractAsyncContextManager

import pytest
from httpx import AsyncClient

pytestmark = pytest.mark.integration

Spielerfabrik = Callable[[], AbstractAsyncContextManager[AsyncClient]]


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


async def _runde(client: AsyncClient) -> tuple[str, str, list[str]]:
    katalog_id = (await client.post("/quiz/kataloge", json={"titel": "Abend"})).json()["id"]
    for frage in FRAGEN:
        await client.post(f"/quiz/kataloge/{katalog_id}/fragen", json=frage)
    runde = (await client.post("/quiz/leitung", json={"katalog_id": katalog_id})).json()
    ids = [f["id"] for f in (await client.get(f"/quiz/leitung/{runde['id']}")).json()["fragen"]]
    return runde["id"], runde["code"], ids


async def _spielen(
    client: AsyncClient, rid: str, code: str, frage: str, antworten: dict[AsyncClient, str]
) -> dict[str, object]:
    await client.post(f"/quiz/leitung/{rid}/frage", json={"frage_id": frage})
    await client.post(f"/quiz/leitung/{rid}/zeigen", json={"timer": False})
    for geraet, text in antworten.items():
        await geraet.put(f"/quiz/runden/{code}/antwort", json={"text": text})
    antwort = await client.post(f"/quiz/leitung/{rid}/aufloesen")
    assert antwort.status_code == 200, antwort.text
    return dict(antwort.json())


async def test_bloecke_statistik_und_tafelansicht(
    client: AsyncClient, spieler: Spielerfabrik
) -> None:
    rid, code, fragen = await _runde(client)
    async with spieler() as anna, spieler() as ben, spieler() as tafel:
        await anna.post(f"/quiz/runden/{code}/beitreten", json={"name": "Anna"})
        await ben.post(f"/quiz/runden/{code}/beitreten", json={"name": "Ben"})

        erste = await _spielen(client, rid, code, fragen[0], {anna: "Paris", ben: "Lyon"})
        # Der Block Erdkunde ist erst halb gespielt.
        assert erste["block_ende"] is None
        zweite = await _spielen(client, rid, code, fragen[1], {anna: "Rom", ben: "Rom"})
        ende = zweite["block_ende"]
        assert ende["titel"] == "Erdkunde" and ende["fertig"] is True
        assert [(p["name"], p["punkte"], p["rang"]) for p in ende["rangliste"]] == [
            ("Anna", 4, 1),
            ("Ben", 2, 2),
        ]
        # Wer den Block gewinnt, laesst sich beschenken.
        assert ende["rangliste"][0]["spieler_id"] is not None
        assert (await anna.get(f"/quiz/runden/{code}")).json()["block_ende"]["titel"] == "Erdkunde"

        # Handys bekommen weder Bloecke noch Statistik mitgeschickt.
        handy = (await anna.get(f"/quiz/runden/{code}")).json()
        assert handy["bloecke"] == [] and handy["statistik"] is None

        stand = (await tafel.get(f"/quiz/runden/{code}", params={"tafel": "1"})).json()
        assert [(b["titel"], b["gespielt"], b["anzahl"]) for b in stand["bloecke"]] == [
            ("Erdkunde", 2, 2),
            ("Literatur", 0, 1),
        ]
        s = stand["statistik"]
        assert [(q["nummer"], q["richtig"], q["antworten"]) for q in s["je_frage"]] == [
            (1, 1, 2),
            (2, 2, 2),
        ]
        assert s["quote"] == 0.75
        assert s["schwerste"]["nummer"] == 1 and s["leichteste"]["nummer"] == 2
        assert s["verlauf"] == {"Anna": [2, 4], "Ben": [0, 2]}

        # Die Leitung schaltet um - jede Tafel sieht es.
        assert stand["tafel"] == "live"
        schalten = await client.put(f"/quiz/leitung/{rid}/tafel", json={"ansicht": "statistik"})
        assert schalten.status_code == 200 and schalten.json()["tafel"] == "statistik"
        assert (await tafel.get(f"/quiz/runden/{code}")).json()["tafel"] == "statistik"
        falsch = await client.put(f"/quiz/leitung/{rid}/tafel", json={"ansicht": "kino"})
        assert falsch.status_code == 422
        assert (
            await anna.put(f"/quiz/leitung/{rid}/tafel", json={"ansicht": "live"})
        ).status_code in (
            401,
            403,
        )


async def test_der_qr_code_der_tafel_geht_mit_der_naechsten_frage_weg(client: AsyncClient) -> None:
    """Fuer einen Nachzuegler eingeblendet, darf er die Frage nicht verdecken."""
    rid, _code, fragen = await _runde(client)

    async def stelle(ansicht: str) -> None:
        antwort = await client.put(f"/quiz/leitung/{rid}/tafel", json={"ansicht": ansicht})
        assert antwort.status_code == 200 and antwort.json()["tafel"] == ansicht

    async def tu(weg: str, daten: dict[str, object]) -> str:
        antwort = await client.post(f"/quiz/leitung/{rid}/{weg}", json=daten)
        assert antwort.status_code == 200
        return str(antwort.json()["tafel"])

    await stelle("qr")
    assert await tu("frage", {"frage_id": fragen[0]}) == "live"
    await stelle("qr")
    assert await tu("zeigen", {"timer": False}) == "live"
    # Was die Leitung sonst gewaehlt hat, bleibt.
    await tu("aufloesen", {})
    await stelle("statistik")
    assert await tu("frage", {"frage_id": fragen[1]}) == "statistik"


async def test_mit_teams_sind_die_teams_die_teilnehmer(
    client: AsyncClient, spieler: Spielerfabrik
) -> None:
    rid, code, fragen = await _runde(client)
    await client.post(f"/quiz/leitung/{rid}/teams", json={"name": "Eulen"})
    await client.post(f"/quiz/leitung/{rid}/teams", json={"name": "Füchse"})
    teams = {t["name"]: t["id"] for t in (await client.get(f"/quiz/leitung/{rid}")).json()["teams"]}
    async with spieler() as anna, spieler() as ben, spieler() as tafel:
        await anna.post(
            f"/quiz/runden/{code}/beitreten", json={"name": "Anna", "team_id": teams["Eulen"]}
        )
        await ben.post(
            f"/quiz/runden/{code}/beitreten", json={"name": "Ben", "team_id": teams["Füchse"]}
        )
        await _spielen(client, rid, code, fragen[0], {anna: "Paris", ben: "Paris"})
        ende = await _spielen(client, rid, code, fragen[1], {anna: "Rom"})
        assert [(p["name"], p["punkte"]) for p in ende["block_ende"]["rangliste"]] == [
            ("Eulen", 4),
            ("Füchse", 2),
        ]
        stand = (await tafel.get(f"/quiz/runden/{code}", params={"tafel": "1"})).json()
        assert stand["statistik"]["verlauf"] == {"Eulen": [2, 4], "Füchse": [2, 2]}
