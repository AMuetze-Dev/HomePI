"""Karten nachholen — ohne Befunde, ohne Haken.

Gewuenscht am 30.11.2026: wer mitten in der Saison umsteigt oder einen Tag
Ausfall hatte, verlor die Karten der Spiele davor, und mit ihnen den Nutzen
des Verwarnungszaehlers nach § 58. Der Pruefdienst liest sie nach; hier
kommen sie an, ohne an Befunden oder Haken etwas zu aendern.
"""

from __future__ import annotations

from typing import Any

import pytest
from httpx import AsyncClient

from .hilfen import befund, einspielen, spiel, staffel_anlegen

pytestmark = pytest.mark.integration

KARTE = {
    "person": "Müller, Max",
    "pass_nr": "P-1",
    "art": "Gelbe Karte",
    "mannschaft": "SG Gittersee",
}


async def nachtragen(client: AsyncClient, staffel_id: str, *spiele: dict[str, Any]) -> Any:
    return await client.post(
        "/staffelpilot/import",
        json={"staffel_id": staffel_id, "spiele": list(spiele), "nur_karten": True},
    )


class TestNurKarten:
    async def test_die_karten_kommen_an(self, client: AsyncClient) -> None:
        staffel_id = await staffel_anlegen(client)

        antwort = await nachtragen(client, staffel_id, spiel("M-1", karten=[KARTE]))

        assert antwort.status_code == 200, antwort.text
        gefunden = (await client.get("/staffelpilot/karten", params={"pass_nr": "P-1"})).json()
        assert [k["art"] for k in gefunden] == ["Gelbe Karte"]

    async def test_befunde_und_entscheidungen_bleiben(self, client: AsyncClient) -> None:
        staffel_id = await staffel_anlegen(client)
        await einspielen(client, staffel_id, spiel("M-1", befunde=[befund()]))

        await nachtragen(client, staffel_id, spiel("M-1", karten=[KARTE]))

        zeilen = (await client.get("/staffelpilot/")).json()
        assert zeilen[0]["offene_befunde"] == 1

    async def test_ein_haken_bleibt_stehen(self, client: AsyncClient) -> None:
        staffel_id = await staffel_anlegen(client)
        await einspielen(client, staffel_id, spiel("M-1"))
        spiel_id = (await client.get("/staffelpilot/")).json()[0]["id"]
        haken = await client.post(f"/staffelpilot/spiele/{spiel_id}/haken")
        assert haken.status_code == 200, haken.text

        await nachtragen(client, staffel_id, spiel("M-1", karten=[KARTE]))

        assert (await client.get("/staffelpilot/")).json()[0]["abgehakt"] is True

    async def test_zweimal_ist_einmal(self, client: AsyncClient) -> None:
        staffel_id = await staffel_anlegen(client)

        await nachtragen(client, staffel_id, spiel("M-1", karten=[KARTE]))
        await nachtragen(client, staffel_id, spiel("M-1", karten=[KARTE]))

        gefunden = (await client.get("/staffelpilot/karten", params={"pass_nr": "P-1"})).json()
        assert len(gefunden) == 1

    async def test_ein_in_dfbnet_freigegebenes_spiel_kommt_abgehakt(
        self, client: AsyncClient
    ) -> None:
        """Sonst stuende jedes nachgeholte Spiel der Saison als Arbeit in der
        Spielpruefung."""
        staffel_id = await staffel_anlegen(client)

        await nachtragen(
            client, staffel_id, spiel("M-1", karten=[KARTE], freigegeben=True), spiel("M-2")
        )

        zeilen = {z["dfbnet_id"]: z for z in (await client.get("/staffelpilot/")).json()}
        assert zeilen["M-1"]["abgehakt"] is True
        assert zeilen["M-2"]["abgehakt"] is False


class TestBekannteSpiele:
    async def test_die_kennungen_einer_staffel(self, client: AsyncClient) -> None:
        """Damit der Pruefdienst weiss, welche freigegebenen Spiele er noch nie
        gelesen hat -- deren Karten holt er dann nach, statt sie zu
        ueberspringen."""
        staffel_id = await staffel_anlegen(client)
        await einspielen(client, staffel_id, spiel("M-1"), spiel("M-2"))

        kennungen = (await client.get(f"/staffelpilot/staffeln/{staffel_id}/spielkennungen")).json()

        assert sorted(kennungen) == ["M-1", "M-2"]


class TestAuftrag:
    async def test_karten_nachholen_laesst_sich_anfordern(self, client: AsyncClient) -> None:
        staffel_id = await staffel_anlegen(client)

        antwort = await client.post(
            "/staffelpilot/auftraege", json={"art": "karten", "staffel_id": staffel_id}
        )

        assert antwort.status_code in (200, 201), antwort.text
        assert antwort.json()["art"] == "karten"
