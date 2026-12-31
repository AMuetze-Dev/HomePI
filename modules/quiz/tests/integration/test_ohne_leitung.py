"""Eine Runde ohne Moderator: Wer sie gestartet hat, spielt selbst mit."""

from __future__ import annotations

import asyncio
import datetime as dt
from collections.abc import AsyncIterator, Callable
from contextlib import AbstractAsyncContextManager, AsyncExitStack, asynccontextmanager
from dataclasses import dataclass
from typing import Any

import pytest
from httpx import AsyncClient

from homepi_quiz import dienst

pytestmark = pytest.mark.integration

Spielerfabrik = Callable[[], AbstractAsyncContextManager[AsyncClient]]

FARBE = {
    "text": "Welche Farbe hat Klatschmohn?",
    "punkte": 3,
    "daten": {
        "typ": "auswahl",
        "optionen": [{"text": "Rot", "richtig": True}, {"text": "Blau"}],
    },
}
BUZZER = {"text": "Wer weiß es?", "punkte": 3, "daten": {"typ": "buzzer", "loesung": "Ich"}}
TEXT = {
    "text": "Hauptstadt von Frankreich?",
    "punkte": 3,
    "daten": {"typ": "freitext", "loesungen": ["Paris"]},
}
VON_HAND = {
    "text": "Reim auf Silvester?",
    "punkte": 3,
    "daten": {"typ": "freitext", "loesungen": []},
}
ALLE = (BUZZER, FARBE, VON_HAND, TEXT)


@dataclass
class Abend:
    leitung: AsyncClient
    rid: str
    code: str
    spieler: dict[str, AsyncClient]

    async def weiter(self, nach: int | None) -> Any:
        return await self.leitung.post(f"/quiz/leitung/{self.rid}/weiter", json={"nach": nach})

    async def antwort(self, wer: str, *, fertig: bool = True, **wert: Any) -> Any:
        return await self.spieler[wer].put(
            f"/quiz/runden/{self.code}/antwort", json={"eingeloggt": fertig, **wert}
        )

    async def stand(self, wer: str) -> dict[str, Any]:
        return dict((await self.spieler[wer].get(f"/quiz/runden/{self.code}")).json())


@asynccontextmanager
async def _abend(
    client: AsyncClient,
    spieler: Spielerfabrik,
    *namen: str,
    fragen: tuple[Any, ...] = ALLE,
) -> AsyncIterator[Abend]:
    """Die Leitung spielt als "Aaron" auf demselben Geraet mit."""
    katalog_id = (await client.post("/quiz/kataloge", json={"titel": "Silvester"})).json()["id"]
    for frage in fragen:
        await client.post(f"/quiz/kataloge/{katalog_id}/fragen", json=frage)
    runde = (await client.post("/quiz/starten", json={"katalog_id": katalog_id})).json()["runde"]
    an = await client.put(f"/quiz/leitung/{runde['id']}/ohne-leitung", json={"an": True})
    assert an.status_code == 200, an.text
    async with AsyncExitStack() as stapel:
        geraete = {"Aaron": client}
        for name in namen:
            geraete[name] = await stapel.enter_async_context(spieler())
        for name, geraet in geraete.items():
            await geraet.post(f"/quiz/runden/{runde['code']}/beitreten", json={"name": name})
        yield Abend(client, runde["id"], runde["code"], geraete)


async def test_loest_auf_sobald_alle_abgegeben_haben(
    client: AsyncClient, spieler: Spielerfabrik
) -> None:
    async with _abend(client, spieler, "Oma") as abend:
        assert (await abend.weiter(None)).status_code == 200
        stand = await abend.stand("Oma")
        # Die Buzzerfrage davor faellt weg - gezaehlt wird, was gespielt wird.
        assert stand["phase"] == "offen"
        assert stand["frage"]["text"] == FARBE["text"]
        assert (stand["frage"]["laufend"], stand["frage"]["anzahl"]) == (1, 2)
        assert stand["wartet_auf"] == ["Aaron", "Oma"]

        await abend.antwort("Aaron", auswahl=[0])
        # Ein Entwurf ist noch keine Abgabe.
        await abend.antwort("Oma", fertig=False, auswahl=[1])
        stand = await abend.stand("Aaron")
        assert stand["phase"] == "offen"
        assert stand["frage"]["loesung"] is None
        assert stand["wartet_auf"] == ["Oma"]

        letzte = (await abend.antwort("Oma", auswahl=[1])).json()
        assert letzte["phase"] == "aufgeloest"
        assert letzte["frage"]["loesung"]["anzeige"] == "Rot"
        assert {p["name"]: p["punkte"] for p in letzte["rangliste"]} == {"Aaron": 3, "Oma": 0}


async def test_gleichzeitige_letzte_antworten_loesen_auf(
    client: AsyncClient, spieler: Spielerfabrik
) -> None:
    """Zwei Handys im selben Moment: Keine der beiden Anfragen saehe ohne
    Sperre die Antwort der anderen, und die Runde stuende."""
    async with _abend(client, spieler, "Ben", "Cleo", "Dora") as abend:
        await abend.weiter(None)
        antworten = await asyncio.gather(
            *(abend.antwort(wer, auswahl=[0]) for wer in abend.spieler)
        )
        # Schon die letzte Abgabe loest auf, nicht erst der naechste Blick.
        assert [a.json()["phase"] for a in antworten].count("aufgeloest") == 1
        stand = await abend.stand("Ben")
        assert stand["phase"] == "aufgeloest"
        assert {p["punkte"] for p in stand["rangliste"]} == {3}


async def test_nur_die_leitung_bekommt_die_knoepfe(
    client: AsyncClient, spieler: Spielerfabrik
) -> None:
    async with _abend(client, spieler, "Oma") as abend:
        assert (await abend.stand("Aaron"))["leitung"] == abend.rid
        assert (await abend.stand("Oma"))["leitung"] is None
        abgelehnt = await abend.spieler["Oma"].post(
            f"/quiz/leitung/{abend.rid}/weiter", json={"nach": None}
        )
        assert abgelehnt.status_code == 401
        # Auch direkt nach der eigenen Antwort bleiben sie stehen.
        await abend.weiter(None)
        assert (await abend.antwort("Aaron", auswahl=[0])).json()["leitung"] == abend.rid


async def test_wer_mitspielt_sieht_auch_als_leitung_keine_loesung(
    client: AsyncClient, spieler: Spielerfabrik
) -> None:
    async with _abend(client, spieler, "Oma") as abend:
        await abend.weiter(None)
        await abend.antwort("Oma", auswahl=[0])
        antwort = await client.get(f"/quiz/leitung/{abend.rid}")
        steuerung = antwort.json()
        assert steuerung["ohne_leitung"] is True
        assert steuerung["fragen"] == []
        assert steuerung["frage"] is None
        assert steuerung["vorlesen"] is None
        assert steuerung["antworten"] == []
        assert "Rot" not in antwort.text


async def test_doppelter_druck_ueberspringt_keine_frage(
    client: AsyncClient, spieler: Spielerfabrik
) -> None:
    async with _abend(client, spieler) as abend:
        await asyncio.gather(abend.weiter(None), abend.weiter(None))
        stand = await abend.stand("Aaron")
        assert stand["frage"]["laufend"] == 1

        mitten = await abend.weiter(stand["frage"]["nummer"])
        assert mitten.status_code == 409


async def test_bis_zum_endstand(client: AsyncClient, spieler: Spielerfabrik) -> None:
    async with _abend(client, spieler) as abend:
        await abend.weiter(None)
        await abend.antwort("Aaron", auswahl=[0])
        erste = await abend.stand("Aaron")
        assert erste["letzte_frage"] is False
        await abend.weiter(erste["frage"]["nummer"])
        zweite = await abend.stand("Aaron")
        assert zweite["frage"]["text"] == TEXT["text"]
        assert zweite["letzte_frage"] is True
        await abend.antwort("Aaron", text="Paris")
        await abend.weiter(zweite["frage"]["nummer"])

        ende = await abend.stand("Aaron")
        assert ende["status"] == "beendet"
        assert ende["ich"]["punkte"] == 6
        # Jetzt darf die Leitung alles sehen.
        steuerung = (await client.get(f"/quiz/leitung/{abend.rid}")).json()
        assert len(steuerung["fragen"]) == 4


async def test_leitung_loest_auf_wenn_jemand_fehlt(
    client: AsyncClient, spieler: Spielerfabrik
) -> None:
    async with _abend(client, spieler, "Oma") as abend:
        await abend.weiter(None)
        await abend.antwort("Aaron", auswahl=[0])
        for _ in range(2):  # Der zweite Druck kommt zu spaet und schadet nicht.
            antwort = await client.post(f"/quiz/leitung/{abend.rid}/aufloesen")
            assert antwort.status_code == 200, antwort.text
        assert (await abend.stand("Oma"))["phase"] == "aufgeloest"


async def test_wer_lange_weg_ist_haelt_niemanden_auf(
    client: AsyncClient, spieler: Spielerfabrik, monkeypatch: pytest.MonkeyPatch
) -> None:
    async with _abend(client, spieler, "Oma") as abend:
        await abend.weiter(None)
        await abend.antwort("Aaron", auswahl=[0])
        assert (await abend.stand("Aaron"))["phase"] == "offen"
        monkeypatch.setattr(dienst, "WARTEN_AUF_ABWESENDE", dt.timedelta(seconds=-60))
        # Ohne neue Antwort: Der naechste Blick auf den Stand genuegt.
        assert (await abend.stand("Aaron"))["phase"] == "aufgeloest"


async def test_wer_entfernt_wird_haelt_niemanden_auf(
    client: AsyncClient, spieler: Spielerfabrik
) -> None:
    async with _abend(client, spieler, "Oma") as abend:
        await abend.weiter(None)
        await abend.antwort("Aaron", auswahl=[0])
        steuerung = (await client.get(f"/quiz/leitung/{abend.rid}")).json()
        oma = next(s["id"] for s in steuerung["spieler"] if s["name"] == "Oma")
        await client.delete(f"/quiz/leitung/{abend.rid}/spieler/{oma}")
        assert (await abend.stand("Aaron"))["phase"] == "aufgeloest"


async def test_abgelaufene_zeit_loest_auf(
    client: AsyncClient, spieler: Spielerfabrik, monkeypatch: pytest.MonkeyPatch
) -> None:
    async with _abend(client, spieler, "Oma", fragen=({**FARBE, "zeitlimit": 5},)) as abend:
        await abend.weiter(None)
        stand = await abend.stand("Oma")
        assert stand["frist"] is not None
        assert stand["phase"] == "offen"
        monkeypatch.setattr(dienst, "KULANZ", dt.timedelta(seconds=-10))
        assert (await abend.stand("Oma"))["phase"] == "aufgeloest"


async def test_tippfehler_laesst_die_leitung_gelten(
    client: AsyncClient, spieler: Spielerfabrik
) -> None:
    async with _abend(client, spieler, "Oma", fragen=(TEXT,)) as abend:
        await abend.weiter(None)
        await abend.antwort("Aaron", text="Paris")
        await abend.antwort("Oma", text="Pariss")
        assert (await abend.stand("Oma"))["strittig"] == []
        strittig = (await abend.stand("Aaron"))["strittig"]
        assert [(s["name"], s["anzeige"]) for s in strittig] == [("Oma", "Pariss")]

        await client.put(
            f"/quiz/leitung/{abend.rid}/antworten/{strittig[0]['id']}", json={"richtig": True}
        )
        stand = await abend.stand("Oma")
        assert stand["ich"]["punkte"] == 3
        assert (await abend.stand("Aaron"))["strittig"] == []


async def test_leitende_knoepfe_ruhen(client: AsyncClient, spieler: Spielerfabrik) -> None:
    async with _abend(client, spieler) as abend:
        for methode, pfad, koerper in (
            ("POST", "zeigen", {"timer": False}),
            ("POST", "sperren", None),
            ("POST", "oeffnen", None),
            ("PUT", "joker", {"joker": ["fuenfzig"]}),
        ):
            antwort = await client.request(
                methode, f"/quiz/leitung/{abend.rid}/{pfad}", json=koerper
            )
            assert antwort.status_code == 409, pfad
            assert "ohne Moderator" in antwort.text


async def test_nur_vor_der_ersten_frage_umschaltbar(
    client: AsyncClient, spieler: Spielerfabrik
) -> None:
    async with _abend(client, spieler) as abend:
        aus = await client.put(f"/quiz/leitung/{abend.rid}/ohne-leitung", json={"an": False})
        assert aus.json()["ohne_leitung"] is False
        assert len(aus.json()["fragen"]) == 4
        await client.put(f"/quiz/leitung/{abend.rid}/ohne-leitung", json={"an": True})
        await abend.weiter(None)
        spaet = await client.put(f"/quiz/leitung/{abend.rid}/ohne-leitung", json={"an": False})
        assert spaet.status_code == 409


async def test_nur_buzzerfragen_gehen_nicht(client: AsyncClient) -> None:
    katalog_id = (await client.post("/quiz/kataloge", json={"titel": "Buzzer"})).json()["id"]
    await client.post(f"/quiz/kataloge/{katalog_id}/fragen", json=BUZZER)
    runde = (await client.post("/quiz/starten", json={"katalog_id": katalog_id})).json()["runde"]
    antwort = await client.put(f"/quiz/leitung/{runde['id']}/ohne-leitung", json={"an": True})
    assert antwort.status_code == 409


async def test_eine_moderierte_runde_loest_nicht_von_selbst_auf(
    client: AsyncClient, spieler: Spielerfabrik
) -> None:
    async with _abend(client, spieler) as abend:
        await client.put(f"/quiz/leitung/{abend.rid}/ohne-leitung", json={"an": False})
        fragen = (await client.get(f"/quiz/leitung/{abend.rid}")).json()["fragen"]
        await client.post(f"/quiz/leitung/{abend.rid}/frage", json={"frage_id": fragen[1]["id"]})
        await client.post(f"/quiz/leitung/{abend.rid}/zeigen", json={"timer": False})
        await abend.antwort("Aaron", auswahl=[0])
        stand = await abend.stand("Aaron")
        assert stand["phase"] == "offen"
        assert stand["leitung"] is None
        assert stand["wartet_auf"] == []
        assert (await abend.weiter(None)).status_code == 409
