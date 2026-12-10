"""Die Einsatzübersicht zu einem Spiel: anfordern, ablegen, herunterladen.

Gewünscht am 10.12.2026: ein Auszug der Einsätze einer Mannschaft, als PDF für
das Sportgericht oder eine Mannschaft, die nachfragt. Das Blatt entsteht im
Prüfdienst; hier liegt es am Spiel.
"""

from __future__ import annotations

import pytest
from httpx import AsyncClient

from homepi_staffelpilot import dienst

from .hilfen import UNBEKANNT, einspielen, konto_von, spiel, staffel_anlegen

pytestmark = pytest.mark.integration

PDF = b"%PDF-1.7\nein Blatt"


async def _spiel(client: AsyncClient) -> str:
    staffel_id = await staffel_anlegen(client)
    await einspielen(
        client, staffel_id, spiel("M-1", heim="SV Dresden-Neustadt", gast="SG Weixdorf 3")
    )
    return str((await client.get("/staffelpilot/?nur_faellig=false")).json()[0]["id"])


async def _ablegen(
    pruefdienst: AsyncClient, client: AsyncClient, spiel_id: str, seite: str, pdf: bytes = PDF
) -> int:
    antwort = await pruefdienst.put(
        f"/staffelpilot/spiele/{spiel_id}/einsatzuebersicht/{seite}",
        params={"konto": await konto_von(client)},
        content=pdf,
        headers={"Content-Type": "application/pdf"},
    )
    return antwort.status_code


class TestAnfordern:
    @pytest.mark.parametrize("seite", ["heim", "gast"])
    async def test_es_wird_ein_auftrag(self, client: AsyncClient, seite: str) -> None:
        spiel_id = await _spiel(client)

        antwort = await client.post(f"/staffelpilot/spiele/{spiel_id}/einsatzuebersicht/{seite}")

        assert antwort.status_code == 201, antwort.text
        assert antwort.json()["art"] == "einsaetze"
        assert antwort.json()["referenz"] == f"{spiel_id}:{seite}"

    async def test_waehrend_ein_anderer_laeuft_geht_es_nicht(self, client: AsyncClient) -> None:
        """Es gibt genau eine DFBnet-Sitzung."""
        spiel_id = await _spiel(client)
        await client.post(f"/staffelpilot/spiele/{spiel_id}/einsatzuebersicht/heim")

        zweite = await client.post(f"/staffelpilot/spiele/{spiel_id}/einsatzuebersicht/gast")

        assert zweite.status_code == 409

    async def test_nur_heim_oder_gast(self, client: AsyncClient) -> None:
        spiel_id = await _spiel(client)

        antwort = await client.post(f"/staffelpilot/spiele/{spiel_id}/einsatzuebersicht/mitte")

        assert antwort.status_code == 422

    async def test_unbekanntes_spiel(self, client: AsyncClient) -> None:
        antwort = await client.post(f"/staffelpilot/spiele/{UNBEKANNT}/einsatzuebersicht/heim")

        assert antwort.status_code == 404

    async def test_wer_nur_liest_fordert_nichts_an(
        self, client: AsyncClient, leser: AsyncClient
    ) -> None:
        spiel_id = await _spiel(client)

        antwort = await leser.post(f"/staffelpilot/spiele/{spiel_id}/einsatzuebersicht/heim")

        assert antwort.status_code == 403


class TestAblegenUndHolen:
    async def test_erst_gibt_es_keine(self, client: AsyncClient) -> None:
        spiel_id = await _spiel(client)

        liste = await client.get(f"/staffelpilot/spiele/{spiel_id}/einsatzuebersichten")
        blatt = await client.get(f"/staffelpilot/spiele/{spiel_id}/einsatzuebersicht/gast.pdf")

        assert liste.json() == []
        assert blatt.status_code == 404

    async def test_danach_steht_sie_am_spiel(
        self, client: AsyncClient, pruefdienst: AsyncClient
    ) -> None:
        spiel_id = await _spiel(client)

        assert await _ablegen(pruefdienst, client, spiel_id, "gast") == 204

        liste = (await client.get(f"/staffelpilot/spiele/{spiel_id}/einsatzuebersichten")).json()
        assert [(e["seite"], e["mannschaft"]) for e in liste] == [("gast", "SG Weixdorf 3")]
        assert liste[0]["erstellt"]

    async def test_und_laesst_sich_oeffnen(
        self, client: AsyncClient, pruefdienst: AsyncClient
    ) -> None:
        spiel_id = await _spiel(client)
        await _ablegen(pruefdienst, client, spiel_id, "gast")

        blatt = await client.get(f"/staffelpilot/spiele/{spiel_id}/einsatzuebersicht/gast.pdf")

        assert blatt.status_code == 200
        assert blatt.content == PDF
        assert blatt.headers["content-type"] == "application/pdf"
        # Im Browser ansehen, nicht gleich in den Download-Ordner. Der Name
        # gilt fuers Speichern.
        assert blatt.headers["content-disposition"] == (
            'inline; filename="Einsatzuebersicht_SG-Weixdorf-3_2026-09-13.pdf"'
        )
        # Geburtsdaten: das bleibt in keinem Zwischenspeicher liegen.
        assert "no-store" in blatt.headers["cache-control"]

    async def test_eine_neue_ersetzt_die_alte(
        self, client: AsyncClient, pruefdienst: AsyncClient
    ) -> None:
        spiel_id = await _spiel(client)
        await _ablegen(pruefdienst, client, spiel_id, "gast")
        await _ablegen(pruefdienst, client, spiel_id, "gast", PDF + b" neu")

        liste = (await client.get(f"/staffelpilot/spiele/{spiel_id}/einsatzuebersichten")).json()
        blatt = await client.get(f"/staffelpilot/spiele/{spiel_id}/einsatzuebersicht/gast.pdf")
        assert len(liste) == 1
        assert blatt.content == PDF + b" neu"

    async def test_erneut_erzeugt_traegt_sie_den_neuen_zeitpunkt(
        self, client: AsyncClient, pruefdienst: AsyncClient
    ) -> None:
        """Auch wenn das PDF Byte fuer Byte dasselbe ist."""
        spiel_id = await _spiel(client)
        adresse = f"/staffelpilot/spiele/{spiel_id}/einsatzuebersichten"
        await _ablegen(pruefdienst, client, spiel_id, "gast")
        vorher = (await client.get(adresse)).json()[0]["erstellt"]

        await _ablegen(pruefdienst, client, spiel_id, "gast")

        assert (await client.get(adresse)).json()[0]["erstellt"] > vorher

    @pytest.mark.parametrize(
        ("pdf", "erwartet"),
        [(b"", 422), (b"<html>kein PDF</html>", 422)],
        ids=["leer", "html"],
    )
    async def test_was_kein_pdf_ist_wird_abgewiesen(
        self, client: AsyncClient, pruefdienst: AsyncClient, pdf: bytes, erwartet: int
    ) -> None:
        spiel_id = await _spiel(client)

        assert await _ablegen(pruefdienst, client, spiel_id, "heim", pdf) == erwartet

    async def test_ein_zu_grosses_blatt_wird_abgewiesen(
        self, client: AsyncClient, pruefdienst: AsyncClient, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setattr(dienst, "BLATT_GRENZE", 10)
        spiel_id = await _spiel(client)

        assert await _ablegen(pruefdienst, client, spiel_id, "heim", b"%PDF-123456") == 413

    async def test_ablegen_darf_nur_der_pruefdienst(self, client: AsyncClient) -> None:
        """Ein selbst hochgeladenes Blatt sähe aus wie eine Auskunft aus DFBnet."""
        spiel_id = await _spiel(client)

        antwort = await client.put(
            f"/staffelpilot/spiele/{spiel_id}/einsatzuebersicht/heim", content=PDF
        )

        assert antwort.status_code == 403

    async def test_beim_erneuten_einspielen_bleibt_sie(
        self, client: AsyncClient, pruefdienst: AsyncClient
    ) -> None:
        spiel_id = await _spiel(client)
        await _ablegen(pruefdienst, client, spiel_id, "gast")
        staffel_id = (await client.get("/staffelpilot/staffeln")).json()[0]["id"]

        await einspielen(
            client, staffel_id, spiel("M-1", heim="SV Dresden-Neustadt", gast="SG Weixdorf 3")
        )

        blatt = await client.get(f"/staffelpilot/spiele/{spiel_id}/einsatzuebersicht/gast.pdf")
        assert blatt.status_code == 200


class TestFremdeSpiele:
    async def test_ein_anderer_staffelleiter_sieht_nichts(
        self, client: AsyncClient, zweite: AsyncClient, pruefdienst: AsyncClient
    ) -> None:
        spiel_id = await _spiel(client)
        await _ablegen(pruefdienst, client, spiel_id, "gast")
        basis = f"/staffelpilot/spiele/{spiel_id}"

        for adresse in (f"{basis}/einsatzuebersichten", f"{basis}/einsatzuebersicht/gast.pdf"):
            assert (await zweite.get(adresse)).status_code == 404
        assert (await zweite.post(f"{basis}/einsatzuebersicht/gast")).status_code == 404
