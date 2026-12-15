"""Die Übertragung nach DFBnet — eine Warteschlange, die stillsteht.

Hier wird nichts übertragen. Geprüft wird die Liste dessen, was einzutragen
wäre, und dass sie auf einer frischen Installation pausiert ist.
"""

from __future__ import annotations

import pytest
from httpx import AsyncClient, Response

from .hilfen import (
    UNBEKANNT,
    befund,
    einspielen,
    erster_befund,
    spiel,
    staffel_anlegen,
)

pytestmark = pytest.mark.integration


async def spiel_zu(client: AsyncClient, dfbnet_id: str) -> str:
    """Ein Spiel mit dieser Kennung -- angelegt, falls es noch keines gibt."""
    staffeln = (await client.get("/staffelpilot/staffeln")).json()
    staffel_id = staffeln[0]["id"] if staffeln else await staffel_anlegen(client)
    zeilen = {z["dfbnet_id"]: z["id"] for z in (await client.get("/staffelpilot/")).json()}
    if dfbnet_id not in zeilen:
        await einspielen(client, staffel_id, spiel(dfbnet_id, befunde=[befund(weg="sportgericht")]))
        zeilen = {z["dfbnet_id"]: z["id"] for z in (await client.get("/staffelpilot/")).json()}
    return str(zeilen[dfbnet_id])


async def einreihen(
    client: AsyncClient, aktion: str = "prueferfreigabe", dfbnet_id: str = "M-1"
) -> dict[str, object]:
    referenz = await spiel_zu(client, dfbnet_id)
    if aktion == "fallanlage":
        befund_id = (await erster_befund(client, referenz))["id"]
        vorgang = await client.post(f"/staffelpilot/befunde/{befund_id}/vorgang", json={})
        referenz = vorgang.json()["id"]
    antwort = await client.post(
        "/staffelpilot/uebertragungen", json={"aktion": aktion, "referenz": referenz}
    )
    assert antwort.status_code == 201, antwort.text
    return dict(antwort.json())


async def abhaken(client: AsyncClient, spiel_id: str) -> None:
    for b in (await client.get(f"/staffelpilot/spiele/{spiel_id}")).json()["befunde"]:
        await client.post(f"/staffelpilot/befunde/{b['id']}/entscheidung", json={"art": "kenntnis"})
    antwort = await client.post(f"/staffelpilot/spiele/{spiel_id}/haken")
    assert antwort.status_code == 200, antwort.text


async def abgehakt(client: AsyncClient, dfbnet_id: str = "M-1") -> dict[str, object]:
    """Vorgemerkt, wie es im Betrieb geschieht: durch das Abhaken."""
    await abhaken(client, await spiel_zu(client, dfbnet_id))
    return await einreihen(client, dfbnet_id=dfbnet_id)


async def naechste(client: AsyncClient) -> dict[str, object] | None:
    antwort = await client.post("/staffelpilot/uebertragungen/naechste")
    assert antwort.status_code == 200, antwort.text
    return antwort.json()  # type: ignore[no-any-return]


async def scheitern(
    client: AsyncClient, uebertragung_id: str, meldung: str = "Zeitüberschreitung"
) -> None:
    antwort = await client.post(
        f"/staffelpilot/uebertragungen/{uebertragung_id}/abschluss",
        json={"zustand": "fehler", "meldung": meldung},
    )
    assert antwort.status_code == 200, antwort.text


class TestPause:
    async def test_eine_frische_installation_ueberträgt_nichts(self, client: AsyncClient) -> None:
        """Eine Freigabe in DFBnet ist eine Handlung nach aussen. Sie soll
        nicht passieren, weil jemand die Software zum ersten Mal gestartet
        hat."""
        stand = (await client.get("/staffelpilot/uebertragungen")).json()

        assert stand["pausiert"] is True
        assert stand["offen"] == 0

    async def test_der_schalter_laesst_sie_laufen(self, client: AsyncClient) -> None:
        antwort = await client.post("/staffelpilot/uebertragungen/pause", json={"pausiert": False})

        assert antwort.json()["pausiert"] is False
        assert (await client.get("/staffelpilot/uebertragungen")).json()["pausiert"] is False

    async def test_die_pause_steht_bei_den_einstellungen(self, client: AsyncClient) -> None:
        """Ein Schalter, zwei Wege dorthin - aber nur ein Wert."""
        await client.post("/staffelpilot/uebertragungen/pause", json={"pausiert": False})

        werte = (await client.get("/staffelpilot/einstellungen")).json()

        assert werte["uebertragung_pausiert"] is False

    async def test_und_laesst_sich_auch_dort_setzen(self, client: AsyncClient) -> None:
        await client.put("/staffelpilot/einstellungen", json={"uebertragung_pausiert": False})

        assert (await client.get("/staffelpilot/uebertragungen")).json()["pausiert"] is False


class TestEinreihen:
    async def test_vorgemerkt_heisst_offen(self, client: AsyncClient) -> None:
        zeile = await einreihen(client)

        assert zeile["zustand"] == "offen"
        assert zeile["versuche"] == 0

    async def test_zweimal_dasselbe_bleibt_eine_zeile(self, client: AsyncClient) -> None:
        """Abhaken, Haken entfernen und wieder abhaken darf keine zwei
        Freigaben erzeugen."""
        erste = await einreihen(client)
        zweite = await einreihen(client)

        assert zweite["id"] == erste["id"]
        assert (await client.get("/staffelpilot/uebertragungen")).json()["offen"] == 1

    async def test_eine_andere_aktion_ist_eine_andere_zeile(self, client: AsyncClient) -> None:
        await einreihen(client)
        await einreihen(client, aktion="fallanlage")

        assert (await client.get("/staffelpilot/uebertragungen")).json()["offen"] == 2

    async def test_das_zweite_abhaken_setzt_einen_fehler_zurueck(self, client: AsyncClient) -> None:
        """Das ist der Staffelleiter, der es noch einmal versucht."""
        zeile = await einreihen(client)
        await scheitern(client, str(zeile["id"]))

        wieder = await einreihen(client)

        assert wieder["zustand"] == "offen"
        assert wieder["letzter_fehler"] == ""

    async def test_eine_fertige_bleibt_fertig(self, client: AsyncClient) -> None:
        """Dieselbe Freigabe zweimal einzutragen saehe in DFBnet aus wie zwei
        Vorgaenge zu einem Spiel."""
        zeile = await einreihen(client)
        await client.post(
            f"/staffelpilot/uebertragungen/{zeile['id']}/abschluss", json={"zustand": "fertig"}
        )

        assert (await einreihen(client))["zustand"] == "fertig"

    async def test_eine_unbekannte_aktion_wird_abgelehnt(self, client: AsyncClient) -> None:
        antwort = await client.post(
            "/staffelpilot/uebertragungen", json={"aktion": "mail", "referenz": "M-1"}
        )

        assert antwort.status_code == 422

    @pytest.mark.parametrize("referenz", ["M-1", UNBEKANNT])
    @pytest.mark.parametrize("aktion", ["prueferfreigabe", "fallanlage"])
    async def test_zu_nichts_laesst_sich_nichts_vormerken(
        self, client: AsyncClient, aktion: str, referenz: str
    ) -> None:
        antwort = await client.post(
            "/staffelpilot/uebertragungen", json={"aktion": aktion, "referenz": referenz}
        )

        assert antwort.status_code == 404


class TestAbhaken:
    async def test_abhaken_merkt_die_freigabe_vor(self, client: AsyncClient) -> None:
        staffel_id = await staffel_anlegen(client)
        await einspielen(client, staffel_id, spiel())
        spiel_id = (await client.get("/staffelpilot/")).json()[0]["id"]

        await client.post(f"/staffelpilot/spiele/{spiel_id}/haken")

        stand = (await client.get("/staffelpilot/uebertragungen")).json()
        assert stand["offen"] == 1
        assert stand["pausiert"] is True

    async def test_zweimal_abhaken_bleibt_eine_freigabe(self, client: AsyncClient) -> None:
        staffel_id = await staffel_anlegen(client)
        await einspielen(client, staffel_id, spiel())
        spiel_id = (await client.get("/staffelpilot/")).json()[0]["id"]
        await client.post(f"/staffelpilot/spiele/{spiel_id}/haken")
        await client.delete(f"/staffelpilot/spiele/{spiel_id}/haken")
        await client.post(f"/staffelpilot/spiele/{spiel_id}/haken")

        assert (await client.get("/staffelpilot/uebertragungen")).json()["offen"] == 1

    async def test_ein_blockiertes_abhaken_merkt_nichts_vor(self, client: AsyncClient) -> None:
        """Ein Bericht mit offenem Befund wird nicht abgehakt - und darf
        deshalb auch nicht in DFBnet freigegeben werden."""
        staffel_id = await staffel_anlegen(client)
        await einspielen(client, staffel_id, spiel(befunde=[befund()]))
        spiel_id = (await client.get("/staffelpilot/")).json()[0]["id"]

        assert (await client.post(f"/staffelpilot/spiele/{spiel_id}/haken")).status_code == 409
        assert (await client.get("/staffelpilot/uebertragungen")).json()["offen"] == 0


class TestAbschluss:
    async def test_fertig_haelt_den_zeitpunkt_fest(self, client: AsyncClient) -> None:
        zeile = await einreihen(client)

        antwort = await client.post(
            f"/staffelpilot/uebertragungen/{zeile['id']}/abschluss", json={"zustand": "fertig"}
        )

        assert antwort.json()["zustand"] == "fertig"
        assert antwort.json()["erledigt_am"] is not None
        assert antwort.json()["versuche"] == 1

    async def test_ein_fehler_steht_ausgeschrieben_da(self, client: AsyncClient) -> None:
        """Die gescheiterten sind das Einzige, wozu jemand etwas tun muss."""
        zeile = await einreihen(client)
        await scheitern(client, str(zeile["id"]), "DFBnet antwortet nicht")

        stand = (await client.get("/staffelpilot/uebertragungen")).json()

        assert stand["fehler"] == 1
        assert stand["fehlerhafte"][0]["letzter_fehler"] == "DFBnet antwortet nicht"

    async def test_jeder_versuch_wird_gezaehlt(self, client: AsyncClient) -> None:
        zeile = await einreihen(client)
        await scheitern(client, str(zeile["id"]))
        await client.post("/staffelpilot/uebertragungen/wiederholen")
        await scheitern(client, str(zeile["id"]))

        stand = (await client.get("/staffelpilot/uebertragungen")).json()

        assert stand["fehlerhafte"][0]["versuche"] == 2

    async def test_eine_fertige_nimmt_nichts_mehr_an(self, client: AsyncClient) -> None:
        zeile = await einreihen(client)
        pfad = f"/staffelpilot/uebertragungen/{zeile['id']}/abschluss"
        await client.post(pfad, json={"zustand": "fertig"})

        assert (await client.post(pfad, json={"zustand": "fehler"})).status_code == 409

    async def test_unbekannte_uebertragung_gibt_404(self, client: AsyncClient) -> None:
        antwort = await client.post(
            f"/staffelpilot/uebertragungen/{UNBEKANNT}/abschluss", json={"zustand": "fertig"}
        )

        assert antwort.status_code == 404


class TestWiederholen:
    async def test_alle_gescheiterten_auf_einmal(self, client: AsyncClient) -> None:
        """Nach einem Netzausfall stehen dort zwanzig Zeilen mit demselben
        Fehler. Die einzeln anzuklicken ist keine Arbeit, sondern eine
        Strafe."""
        erste = await einreihen(client, dfbnet_id="M-1")
        zweite = await einreihen(client, dfbnet_id="M-2")
        await scheitern(client, str(erste["id"]))
        await scheitern(client, str(zweite["id"]))

        stand = (await client.post("/staffelpilot/uebertragungen/wiederholen")).json()

        assert stand["fehler"] == 0
        assert stand["offen"] == 2

    async def test_eine_einzelne(self, client: AsyncClient) -> None:
        erste = await einreihen(client, dfbnet_id="M-1")
        zweite = await einreihen(client, dfbnet_id="M-2")
        await scheitern(client, str(erste["id"]))
        await scheitern(client, str(zweite["id"]))

        stand = (
            await client.post(
                f"/staffelpilot/uebertragungen/wiederholen?uebertragung_id={erste['id']}"
            )
        ).json()

        assert stand["fehler"] == 1
        assert stand["offen"] == 1

    async def test_eine_offene_wird_nicht_wiederholt(self, client: AsyncClient) -> None:
        zeile = await einreihen(client)

        antwort = await client.post(
            f"/staffelpilot/uebertragungen/wiederholen?uebertragung_id={zeile['id']}"
        )

        assert antwort.status_code == 409

    async def test_ohne_gescheiterte_passiert_nichts(self, client: AsyncClient) -> None:
        await einreihen(client)

        stand = (await client.post("/staffelpilot/uebertragungen/wiederholen")).json()

        assert stand["offen"] == 1


class TestUebernehmen:
    @pytest.fixture(autouse=True)
    async def freigegeben(self, client: AsyncClient) -> None:
        """Angehalten kommt nichts heraus -- siehe `test_router_trennung.py`."""
        await client.post("/staffelpilot/uebertragungen/pause", json={"pausiert": False})

    async def test_ohne_offene_kommt_null(self, client: AsyncClient) -> None:
        """Der Pruefdienst fragt das im Takt ab. Ein 404 waere dort ein Fehler
        und kein Ergebnis."""
        antwort = await client.post("/staffelpilot/uebertragungen/naechste")

        assert antwort.status_code == 200
        assert antwort.json() is None

    async def test_die_uebernommene_laeuft(self, client: AsyncClient) -> None:
        await abgehakt(client)

        antwort = await client.post("/staffelpilot/uebertragungen/naechste")

        assert antwort.json()["zustand"] == "laeuft"

    async def test_und_wird_kein_zweites_mal_ausgegeben(self, client: AsyncClient) -> None:
        """Sonst greifen zwei Dienste nach derselben Zeile und tragen dieselbe
        Freigabe zweimal in DFBnet ein."""
        await abgehakt(client)

        erste = (await client.post("/staffelpilot/uebertragungen/naechste")).json()
        zweite = (await client.post("/staffelpilot/uebertragungen/naechste")).json()

        assert erste is not None
        assert zweite is None

    async def test_die_aelteste_zuerst(self, client: AsyncClient) -> None:
        await abgehakt(client, "M-1")
        await abgehakt(client, "M-2")

        erste = (await client.post("/staffelpilot/uebertragungen/naechste")).json()

        assert erste["spiel_id"] == await spiel_zu(client, "M-1")

    async def test_eine_gescheiterte_wird_nicht_uebernommen(self, client: AsyncClient) -> None:
        """Erst wiederholen, dann laufen - sonst haengt der Dienst an einer
        Zeile, die gerade eben schon nicht ging."""
        zeile = await abgehakt(client)
        await scheitern(client, str(zeile["id"]))

        assert (await client.post("/staffelpilot/uebertragungen/naechste")).json() is None

    async def test_nach_dem_wiederholen_schon(self, client: AsyncClient) -> None:
        zeile = await abgehakt(client)
        await scheitern(client, str(zeile["id"]))
        await client.post("/staffelpilot/uebertragungen/wiederholen")

        assert (await client.post("/staffelpilot/uebertragungen/naechste")).json() is not None

    async def test_naechste_steht_vor_der_kennung(self, client: AsyncClient) -> None:
        """Waere es umgekehrt, versuchte FastAPI 'naechste' als UUID zu lesen."""
        assert (await client.post("/staffelpilot/uebertragungen/naechste")).status_code == 200


class TestNurAbgehakt:
    """Eine Freigabe sagt dem Verein, der Bericht sei geprueft. Ohne Haken ist
    er das nicht -- gleich, auf welchem Weg sie in die Schlange kam."""

    @pytest.fixture(autouse=True)
    async def freigegeben(self, client: AsyncClient) -> None:
        await client.post("/staffelpilot/uebertragungen/pause", json={"pausiert": False})

    async def test_vorgemerkt_ohne_haken_geht_nicht_hinaus(self, client: AsyncClient) -> None:
        await einreihen(client)

        assert await naechste(client) is None

    async def test_ist_der_haken_entfernt_wartet_sie_auf_ihn(self, client: AsyncClient) -> None:
        zeile = await abgehakt(client)
        await client.delete(f"/staffelpilot/spiele/{zeile['spiel_id']}/haken")
        assert await naechste(client) is None

        await abhaken(client, str(zeile["spiel_id"]))

        uebernommen = await naechste(client)
        assert uebernommen is not None
        assert uebernommen["id"] == zeile["id"]

    async def test_auch_nach_einer_zurueckgenommenen_entscheidung(
        self, client: AsyncClient
    ) -> None:
        zeile = await abgehakt(client)
        befund_id = (await erster_befund(client, str(zeile["spiel_id"])))["id"]

        await client.delete(f"/staffelpilot/befunde/{befund_id}/entscheidung")

        assert await naechste(client) is None

    async def test_wiederholen_bringt_sie_ohne_haken_nicht_hinaus(
        self, client: AsyncClient
    ) -> None:
        """Uebernommen, dann bringt ein Lauf einen Befund, dann scheitert sie."""
        zeile = await abgehakt(client)
        assert await naechste(client) is not None
        staffel_id = (await client.get("/staffelpilot/staffeln")).json()[0]["id"]
        await einspielen(client, staffel_id, spiel(befunde=[befund(person="Jan Klein")]))
        await scheitern(client, str(zeile["id"]))

        await client.post("/staffelpilot/uebertragungen/wiederholen")

        assert await naechste(client) is None

    async def test_sie_haelt_die_dahinter_nicht_auf(self, client: AsyncClient) -> None:
        await einreihen(client, dfbnet_id="M-1")
        zweite = await abgehakt(client, "M-2")

        uebernommen = await naechste(client)

        assert uebernommen is not None
        assert uebernommen["id"] == zweite["id"]

    async def test_der_pruefdienst_zaehlt_sie_nicht_mit(
        self, client: AsyncClient, pruefdienst: AsyncClient
    ) -> None:
        """Sonst meldete er sich in jedem Takt bei einer Schlange, aus der
        nichts kommt. Der Staffelleiter sieht sie weiter warten."""
        await einreihen(client)

        fuer_ihn = (await pruefdienst.get("/staffelpilot/uebertragungen")).json()

        assert (fuer_ihn["pausiert"], fuer_ihn["offen"]) == (True, 0)
        assert (await client.get("/staffelpilot/uebertragungen")).json()["offen"] == 1


class TestGescheitertImEinzelnen:
    async def test_die_zeile_nennt_spiel_grund_und_adresse(self, client: AsyncClient) -> None:
        """Vorher stand dort die interne Kennung des Spiels."""
        zeile = await abgehakt(client)
        await scheitern(client, str(zeile["id"]), "Kein Knopf.\nKnöpfe: Drucken")

        (gezeigt,) = (await client.get("/staffelpilot/uebertragungen")).json()["fehlerhafte"]

        assert (gezeigt["heim"], gezeigt["gast"]) == ("SG Gittersee", "SV Fortschritt")
        assert gezeigt["datum"] == "2026-09-13"
        assert gezeigt["staffel"] == "Stadtliga C"
        assert gezeigt["grund"] == "Kein Knopf."
        assert gezeigt["einzelheiten"] == "Knöpfe: Drucken"
        assert "/match-report/report/M-1" in gezeigt["dfbnet_adresse"]


class TestSelbstGeprueft:
    async def _gescheitert(self, client: AsyncClient) -> dict[str, object]:
        zeile = await abgehakt(client)
        await scheitern(client, str(zeile["id"]))
        return zeile

    async def _bestaetigen(self, client: AsyncClient, kennung: object) -> Response:
        return await client.post(f"/staffelpilot/uebertragungen/{kennung}/selbst-geprueft")

    async def test_der_fehler_ist_weg_und_das_spiel_bleibt_abgehakt(
        self, client: AsyncClient
    ) -> None:
        zeile = await self._gescheitert(client)

        antwort = await self._bestaetigen(client, zeile["id"])

        assert antwort.status_code == 200, antwort.text
        stand = antwort.json()
        assert (stand["fehler"], stand["selbst"], stand["fertig"]) == (0, 1, 0)
        assert stand["fehlerhafte"] == []
        spiel_da = (await client.get(f"/staffelpilot/spiele/{zeile['spiel_id']}")).json()
        assert spiel_da["abgehakt"] is True

    async def test_alle_wiederholen_holt_es_nicht_zurueck(self, client: AsyncClient) -> None:
        zeile = await self._gescheitert(client)
        await self._bestaetigen(client, zeile["id"])
        await client.post("/staffelpilot/uebertragungen/pause", json={"pausiert": False})

        await client.post("/staffelpilot/uebertragungen/wiederholen")

        assert await naechste(client) is None

    async def test_wer_neu_abhakt_merkt_wieder_vor(self, client: AsyncClient) -> None:
        """Der Rückweg nach einem Fehlgriff."""
        zeile = await self._gescheitert(client)
        await self._bestaetigen(client, zeile["id"])

        await client.delete(f"/staffelpilot/spiele/{zeile['spiel_id']}/haken")
        await client.post(f"/staffelpilot/spiele/{zeile['spiel_id']}/haken")

        stand = (await client.get("/staffelpilot/uebertragungen")).json()
        assert (stand["offen"], stand["selbst"]) == (1, 0)

    async def test_was_noch_laeuft_laesst_sich_nicht_bestaetigen(self, client: AsyncClient) -> None:
        zeile = await abgehakt(client)

        assert (await self._bestaetigen(client, zeile["id"])).status_code == 409

    async def test_eine_unbekannte_gibt_es_nicht(self, client: AsyncClient) -> None:
        assert (await self._bestaetigen(client, UNBEKANNT)).status_code == 404
