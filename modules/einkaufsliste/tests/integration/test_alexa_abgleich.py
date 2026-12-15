"""Der Abgleich gegen eine echte Datenbank und ein nachgestelltes Home Assistant."""

from __future__ import annotations

import json
from collections.abc import AsyncIterator, Awaitable, Callable
from typing import Any

import httpx
import pytest
from cryptography.fernet import Fernet
from homepi_core.auth import Rolle
from homepi_core.fremddienste import speicher as fremddienste
from homepi_core.fremddienste.dienst import PruefungGescheitert
from httpx import AsyncClient

from homepi_einkaufsliste import alexa, dienst

Anmelden = Callable[[Rolle], Awaitable[AsyncClient]]

pytestmark = pytest.mark.integration

BASIS = "/einkaufsliste"
LISTE = "todo.einkauf"


class HaAttrappe:
    """Eine Alexa-Liste, wie Home Assistant sie herausgibt."""

    def __init__(self) -> None:
        self.artikel: dict[str, dict[str, str]] = {}
        self.status = 200
        self.schreiben_geht = True

    def sage(self, text: str) -> str:
        uid = f"u{len(self.artikel)}"
        self.artikel[uid] = {"uid": uid, "summary": text, "status": "needs_action"}
        return uid

    def __call__(self, anfrage: httpx.Request) -> httpx.Response:
        daten = json.loads(anfrage.content)
        if self.status != 200:
            return httpx.Response(self.status)
        if anfrage.url.path.endswith("update_item"):
            if not self.schreiben_geht:
                return httpx.Response(500)
            self.artikel[daten["item"]]["status"] = daten["status"]
            return httpx.Response(200, json=[])
        return httpx.Response(
            200, json={"service_response": {LISTE: {"items": list(self.artikel.values())}}}
        )


@pytest.fixture
async def ha(monkeypatch: pytest.MonkeyPatch) -> AsyncIterator[HaAttrappe]:
    monkeypatch.setenv(dienst.HA_URL, "http://ha:8123")
    monkeypatch.setenv(dienst.HA_TOKEN, "geheim")
    monkeypatch.setenv(dienst.HA_LISTE, LISTE)
    attrappe = HaAttrappe()
    monkeypatch.setattr(
        alexa,
        "neuer_client",
        lambda: httpx.AsyncClient(transport=httpx.MockTransport(attrappe)),
    )
    yield attrappe


async def abgleich(client: AsyncClient) -> dict[str, Any]:
    antwort = await client.post(f"{BASIS}/alexa/abgleich")
    assert antwort.status_code == 200, antwort.text
    return antwort.json()


async def liste(client: AsyncClient) -> dict[str, tuple[int, bool]]:
    eintraege = (await client.get(f"{BASIS}/eintraege")).json()
    return {e["text"]: (e["anzahl"], e["erledigt"]) for e in eintraege}


async def eintrag_id(client: AsyncClient, text: str) -> str:
    eintraege = (await client.get(f"{BASIS}/eintraege")).json()
    return next(e["id"] for e in eintraege if e["text"] == text)


async def test_ohne_einrichtung_zeigt_der_stand_nichts(client: AsyncClient) -> None:
    assert (await client.get(f"{BASIS}/stand")).json()["alexa"] is None
    assert (await client.post(f"{BASIS}/alexa/abgleich")).status_code == 409


async def test_angesagtes_steht_auf_der_liste_einmal(client: AsyncClient, ha: HaAttrappe) -> None:
    ha.sage("zwei Milch")
    ha.sage("K lachs")

    ergebnis = await abgleich(client)
    await abgleich(client)

    assert ergebnis["fehler"] is None
    assert ergebnis["letzter_erfolg"]
    assert await liste(client) == {"Milch": (2, False), "K lachs": (1, False)}
    stand = (await client.get(f"{BASIS}/stand")).json()
    assert stand["alexa"]["gestoert"] is False


async def test_abhaken_hier_kommt_in_alexa_an(client: AsyncClient, ha: HaAttrappe) -> None:
    uid = ha.sage("Milch")
    await abgleich(client)
    adresse = f"{BASIS}/eintraege/{await eintrag_id(client, 'Milch')}"

    await client.patch(adresse, json={"erledigt": True})
    await abgleich(client)
    assert ha.artikel[uid]["status"] == "completed"

    await client.patch(adresse, json={"erledigt": False})
    await abgleich(client)
    assert ha.artikel[uid]["status"] == "needs_action"
    assert await liste(client) == {"Milch": (1, False)}


async def test_loeschen_hier_hakt_in_alexa_ab_und_kommt_nicht_wieder(
    client: AsyncClient, ha: HaAttrappe
) -> None:
    uid = ha.sage("Milch")
    await abgleich(client)

    await client.delete(f"{BASIS}/eintraege/{await eintrag_id(client, 'Milch')}")
    for _ in range(3):
        await abgleich(client)

    assert ha.artikel[uid]["status"] == "completed"
    assert await liste(client) == {}


async def test_abhaken_und_wieder_ansagen_in_alexa(client: AsyncClient, ha: HaAttrappe) -> None:
    uid = ha.sage("Milch")
    await abgleich(client)

    ha.artikel[uid]["status"] = "completed"
    await abgleich(client)
    assert await liste(client) == {"Milch": (1, True)}

    ha.artikel[uid]["status"] = "needs_action"
    await abgleich(client)
    assert await liste(client) == {"Milch": (1, False)}


async def test_scheitert_das_lesen_bleibt_die_liste_und_der_grund_steht_da(
    client: AsyncClient, ha: HaAttrappe
) -> None:
    ha.sage("Milch")
    erfolg = (await abgleich(client))["letzter_erfolg"]
    ha.status = 500

    ergebnis = await abgleich(client)

    assert "500" in ergebnis["fehler"]
    assert ergebnis["letzter_erfolg"] == erfolg
    assert await liste(client) == {"Milch": (1, False)}


async def test_scheitert_das_abhaken_wird_es_nachgeholt(
    client: AsyncClient, ha: HaAttrappe
) -> None:
    uid = ha.sage("Milch")
    ha.sage("Brot")
    await abgleich(client)
    await client.delete(f"{BASIS}/eintraege/{await eintrag_id(client, 'Milch')}")
    ha.schreiben_geht = False
    ha.sage("Butter")

    ergebnis = await abgleich(client)

    assert "1 Artikel" in ergebnis["fehler"]
    assert "Butter" in await liste(client)

    ha.schreiben_geht = True
    assert (await abgleich(client))["fehler"] is None
    assert ha.artikel[uid]["status"] == "completed"


async def test_die_aufgabe_des_zeitplaners_gleicht_ab(
    app: Any, client: AsyncClient, ha: HaAttrappe
) -> None:
    ha.sage("Milch")

    await alexa.REGELMAESSIG.ausfuehren(app.state.homepi)

    assert await liste(client) == {"Milch": (1, False)}


async def test_die_aufgabe_tut_ohne_einrichtung_nichts(app: Any) -> None:
    await alexa.REGELMAESSIG.ausfuehren(app.state.homepi)


async def test_halb_eingerichtet_steht_der_grund_da(
    client: AsyncClient, ha: HaAttrappe, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delenv(dienst.HA_LISTE)

    assert "Liste" in (await abgleich(client))["fehler"]


# --- Verwaltung: Schluessel & Dienste ------------------------------------------


async def test_die_anbindung_laesst_sich_im_betrieb_eintragen(
    app: Any, client: AsyncClient, ha: HaAttrappe, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delenv(dienst.HA_TOKEN)
    monkeypatch.setenv("HOMEPI_SCHLUESSEL", Fernet.generate_key().decode())
    assert (await client.get(f"{BASIS}/stand")).json()["alexa"] is None

    async with app.state.homepi.db.session() as sitzung:
        await fremddienste.setze(sitzung, dienst.HA_TOKEN, "neu", von="chefin")

    ha.sage("Milch")
    await alexa.REGELMAESSIG.ausfuehren(app.state.homepi)
    assert await liste(client) == {"Milch": (1, False)}


async def test_pruefen_liest_die_liste(ha: HaAttrappe) -> None:
    ha.sage("Milch")
    werte = {dienst.HA_URL: "http://ha", dienst.HA_TOKEN: "t", dienst.HA_LISTE: LISTE}

    assert "1 Artikel" in await alexa.HOME_ASSISTANT.pruefen(werte)

    ha.status = 401
    with pytest.raises(PruefungGescheitert, match="lehnt das Token ab"):
        await alexa.HOME_ASSISTANT.pruefen(werte)


async def test_ein_leser_gleicht_nicht_ab(anmelden: Anmelden, ha: HaAttrappe) -> None:
    leser = await anmelden(Rolle.LESER)

    assert (await leser.post(f"{BASIS}/alexa/abgleich")).status_code == 403
    assert (await leser.get(f"{BASIS}/stand")).json()["alexa"]["fehler"] is None
