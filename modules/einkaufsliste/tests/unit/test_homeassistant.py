"""Die Anfragen an Home Assistant - gegen ein nachgestelltes."""

from __future__ import annotations

import json
from typing import Any

import httpx
import pytest

from homepi_einkaufsliste.dienst import AlexaArtikel, AlexaZugang
from homepi_einkaufsliste.homeassistant import HaFehler, HomeAssistant

ZUGANG = AlexaZugang("http://ha:8123", "geheim", "todo.jemand_example_com_einkaufsliste")


class Attrappe:
    def __init__(self, antwort: Any = None, status: int = 200) -> None:
        self.antwort = antwort
        self.status = status
        self.anfragen: list[httpx.Request] = []

    def __call__(self, anfrage: httpx.Request) -> httpx.Response:
        self.anfragen.append(anfrage)
        return httpx.Response(self.status, json=self.antwort)


def ha(attrappe: Any) -> HomeAssistant:
    return HomeAssistant(ZUGANG, httpx.AsyncClient(transport=httpx.MockTransport(attrappe)))


async def test_erst_neu_laden_dann_lesen() -> None:
    attrappe = Attrappe(
        {
            "changed_states": [],
            "service_response": {
                ZUGANG.liste: {
                    "items": [
                        {"summary": "Milch", "uid": "a", "status": "needs_action"},
                        {"summary": "Brot", "uid": "b", "status": "completed"},
                    ]
                }
            },
        }
    )

    artikel = await ha(attrappe).artikel()

    assert artikel == [AlexaArtikel("a", "Milch", True), AlexaArtikel("b", "Brot", False)]
    erste, zweite = attrappe.anfragen
    assert erste.url.path == "/api/services/todo/remove_item"
    assert json.loads(erste.content)["item"] == []
    assert zweite.url.path == "/api/services/todo/get_items"
    assert json.loads(zweite.content)["status"] == ["needs_action", "completed"]
    assert erste.headers["authorization"] == "Bearer geheim"


async def test_der_name_der_liste_steht_in_keiner_adresse() -> None:
    """Er enthaelt die Mailadresse des Amazon-Kontos, und httpx protokolliert Adressen."""
    attrappe = Attrappe({"service_response": {ZUGANG.liste: {"items": []}}})
    zugriff = ha(attrappe)

    await zugriff.artikel()
    await zugriff.setze("a", offen=False)

    assert all("example" not in str(a.url) for a in attrappe.anfragen)


@pytest.mark.parametrize(("offen", "status"), [(False, "completed"), (True, "needs_action")])
async def test_abhaken_und_wieder_oeffnen(offen: bool, status: str) -> None:
    attrappe = Attrappe([])

    await ha(attrappe).setze("a", offen=offen)

    assert attrappe.anfragen[0].url.path == "/api/services/todo/update_item"
    assert json.loads(attrappe.anfragen[0].content) == {
        "entity_id": ZUGANG.liste,
        "item": "a",
        "status": status,
    }


async def test_ein_falsches_token_sagt_das() -> None:
    with pytest.raises(HaFehler, match="Token"):
        await ha(Attrappe({}, 401)).artikel()


async def test_andere_fehler_nennen_den_status_aber_nicht_die_liste() -> None:
    with pytest.raises(HaFehler, match="500") as fehler:
        await ha(Attrappe({"message": ZUGANG.liste}, 500)).artikel()

    assert "example" not in str(fehler.value)


@pytest.mark.parametrize("antwort", [{"service_response": {}}, {"service_response": None}, []])
async def test_eine_nicht_verfuegbare_liste_ist_ein_fehler_und_keine_leere(antwort: Any) -> None:
    """Sonst hakte ein HA ohne Amazon die ganze Liste ab."""
    with pytest.raises(HaFehler, match="nicht verfügbar"):
        await ha(Attrappe(antwort)).artikel()


async def test_nicht_erreichbar() -> None:
    def weg(_: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("nein")

    with pytest.raises(HaFehler, match="nicht erreichbar"):
        await ha(weg).artikel()


async def test_keine_json_antwort() -> None:
    with pytest.raises(HaFehler, match="unverständlich"):
        await ha(lambda _: httpx.Response(200, text="<html>")).artikel()
