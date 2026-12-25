"""Die Statistik gegen eine echte Datenbank. Gerechnet wird in den Unit-Tests."""

from __future__ import annotations

from typing import Any

import pytest
from httpx import AsyncClient

from .hilfen import befund, einspielen, spiel, staffel_anlegen

pytestmark = pytest.mark.integration


def karte(art: str = "Gelbe Karte", **abweichend: Any) -> dict[str, Any]:
    return {
        "datum": "2026-09-13",
        "wettbewerb": "Meisterschaft",
        "person": "Max Müller",
        "pass_nr": "P-1",
        "art": art,
        "minute": "71",
        "mannschaft": "SG Gittersee",
        **abweichend,
    }


class TestSaison:
    async def test_eine_leere_installation(self, client: AsyncClient) -> None:
        werte = (await client.get("/staffelpilot/statistik/saison")).json()

        assert werte["spiele"] == 0
        assert werte["torreichstes"] is None

    async def test_spiele_und_karten_kommen_zusammen(self, client: AsyncClient) -> None:
        staffel_id = await staffel_anlegen(client)
        await einspielen(
            client,
            staffel_id,
            spiel("M-1", karten=[karte(), karte("Gelb-Rote Karte")], befunde=[befund()]),
            spiel("M-2", ergebnis=""),
        )

        werte = (await client.get("/staffelpilot/statistik/saison")).json()

        assert (werte["spiele"], werte["tore"], werte["heimsiege"]) == (1, 3, 1)
        assert werte["abschnitte"][4] == {"wort": "61-75", "gelb": 1, "gelbrot": 1, "rot": 0}
        assert werte["monate"][0]["monat"] == "2026-09"
        assert werte["staffeln"][0]["staffel"] == "Stadtliga C"
        assert werte["staffeln"][0]["befunde"] == 1

    async def test_nach_staffel_filtern(self, client: AsyncClient) -> None:
        erste = await staffel_anlegen(client)
        zweite = await staffel_anlegen(client, name="Stadtliga D")
        await einspielen(client, erste, spiel("M-1"))
        await einspielen(client, zweite, spiel("M-2", ergebnis="4 : 4"))

        werte = (
            await client.get("/staffelpilot/statistik/saison", params={"staffel_id": zweite})
        ).json()

        assert (werte["spiele"], werte["tore"]) == (1, 8)


class TestKarten:
    async def test_je_mannschaft_mit_spielen_und_fairness(self, client: AsyncClient) -> None:
        staffel_id = await staffel_anlegen(client)
        await einspielen(
            client, staffel_id, spiel("M-1", karten=[karte(), karte("Gelb-Rote Karte")])
        )

        zeilen = (await client.get("/staffelpilot/statistik/karten")).json()

        assert [(z["mannschaft"], z["spiele"], z["fairness"]) for z in zeilen] == [
            ("SG Gittersee", 1, 3),
            ("SV Fortschritt", 1, 0),
        ]
        # Die Gelbe steckt in der Gelb-Roten: der Zaehler steht auf null.
        assert zeilen[0]["spieler"][0]["verwarnungen"] == 0
