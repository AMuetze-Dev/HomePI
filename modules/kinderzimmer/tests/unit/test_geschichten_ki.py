"""Was an Claude, Gemini und Google geht und was bei Fehlern beim Benutzer ankommt.

Gegen nachgestellte Antworten, nie gegen die echten Dienste: Jeder Aufruf
kostet Geld.
"""

from __future__ import annotations

import base64
import json
from collections.abc import Callable
from typing import Any

import httpx
import httpx2
import pytest

from homepi_kinderzimmer.geschichten import ki, zugang
from homepi_kinderzimmer.geschichten.dienst import Zugaenge

ZUGAENGE = Zugaenge(claude="schluessel-c", gemini="schluessel-g", stimmen="schluessel-s")
TEXT = {"titel": "Delfine", "text": "Es war Abend.", "botschaft": "Ruhe.", "tatsachen": []}
URTEIL = {"ok": True, "anmerkung": "Passt."}
GUTACHTEN = {
    **dict.fromkeys(("alter", "sprache", "geborgenheit", "fakten", "wert", "ausklang"), URTEIL),
    "aenderungen": [],
    "fazit": "Schön.",
}
MP3 = (b"\xff\xf3\x44\xc4" + b"\x00" * 92) * 10


def claude_antwort(text: str, stop: str = "end_turn") -> dict[str, Any]:
    return {
        "id": "msg_1",
        "type": "message",
        "role": "assistant",
        "model": "claude-opus-5-5",
        "content": [{"type": "text", "text": text}] if text else [],
        "stop_reason": stop,
        "stop_sequence": None,
        "usage": {"input_tokens": 1, "output_tokens": 1},
    }


def mit_claude(antwort: Callable[[httpx2.Request], httpx2.Response]) -> ki.Dienste:
    return ki.Dienste(ZUGAENGE, claude_transport=httpx2.MockTransport(antwort))


def mit_google(antwort: Callable[[httpx.Request], httpx.Response]) -> ki.Dienste:
    return ki.Dienste(ZUGAENGE, google_transport=httpx.MockTransport(antwort))


# --- Claude -------------------------------------------------------------------------


async def test_claude_schreibt_nach_auftrag() -> None:
    gesehen: list[httpx2.Request] = []

    def antwort(anfrage: httpx2.Request) -> httpx2.Response:
        gesehen.append(anfrage)
        return httpx2.Response(200, json=claude_antwort(json.dumps(TEXT)))

    async with mit_claude(antwort) as dienste:
        text = await dienste.schreibe("Schreibe über Delfine.")

    assert text.titel == "Delfine"
    koerper = json.loads(gesehen[0].content)
    assert koerper["model"] == ki.CLAUDE_MODELL
    assert koerper["messages"][0]["content"] == "Schreibe über Delfine."
    assert koerper["output_config"]["format"]["type"] == "json_schema"
    assert koerper["output_config"]["format"]["schema"]["additionalProperties"] is False


@pytest.mark.parametrize(
    ("antwort", "meldung"),
    [
        (httpx2.Response(401, json={"error": {"message": "x"}}), "Schlüssel für Claude"),
        (
            httpx2.Response(400, json={"error": {"message": "credit balance is too low"}}),
            "credit balance is too low",
        ),
        (httpx2.Response(200, json=claude_antwort("", "refusal")), "abgelehnt"),
        (httpx2.Response(200, json=claude_antwort('{"titel": "x', "max_tokens")), "zu lang"),
        (httpx2.Response(200, json=claude_antwort('{"titel": "x"}')), "unlesbar"),
    ],
)
async def test_was_bei_claude_schiefgeht_steht_in_worten_da(
    antwort: httpx2.Response, meldung: str
) -> None:
    async with mit_claude(lambda _: antwort) as dienste:
        with pytest.raises(ki.KiFehler, match=meldung) as fehler:
            await dienste.schreibe("x")
    assert "schluessel-c" not in str(fehler.value)


# --- Gemini -------------------------------------------------------------------------


def gemini_antwort(text: str, grund: str = "STOP") -> dict[str, Any]:
    return {"candidates": [{"content": {"parts": [{"text": text}]}, "finishReason": grund}]}


async def test_gemini_liest_gegen_und_der_schluessel_steht_nicht_in_der_adresse() -> None:
    gesehen: list[httpx.Request] = []

    def antwort(anfrage: httpx.Request) -> httpx.Response:
        gesehen.append(anfrage)
        return httpx.Response(200, json=gemini_antwort(json.dumps(GUTACHTEN)))

    async with mit_google(antwort) as dienste:
        gutachten = await dienste.lies_gegen("Lies das.")

    assert gutachten.fazit == "Schön."
    assert gesehen[0].headers["x-goog-api-key"] == "schluessel-g"
    assert "schluessel" not in str(gesehen[0].url)
    koerper = json.loads(gesehen[0].content)
    assert koerper["generationConfig"]["responseMimeType"] == "application/json"
    assert "$ref" not in json.dumps(koerper)


@pytest.mark.parametrize(
    ("antwort", "meldung"),
    [
        (httpx.Response(400, json={"error": {"message": "API key not valid."}}), "API key not"),
        (httpx.Response(503, text="weg"), "503"),
        (httpx.Response(200, json={"promptFeedback": {"blockReason": "SAFETY"}}), "SAFETY"),
        (httpx.Response(200, json=gemini_antwort("{", "MAX_TOKENS")), "MAX_TOKENS"),
        (httpx.Response(200, json=gemini_antwort("{}")), "unlesbar"),
    ],
)
async def test_was_bei_gemini_schiefgeht_steht_in_worten_da(
    antwort: httpx.Response, meldung: str
) -> None:
    async with mit_google(lambda _: antwort) as dienste:
        with pytest.raises(ki.KiFehler, match=meldung):
            await dienste.lies_gegen("x")


async def test_ohne_netz_gibt_es_eine_meldung() -> None:
    def antwort(anfrage: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("weg", request=anfrage)

    async with mit_google(antwort) as dienste:
        with pytest.raises(ki.KiFehler, match="nicht erreichbar"):
            await dienste.lies_gegen("x")


# --- Stimmen -----------------------------------------------------------------------


async def test_jeder_happen_wird_gesprochen_und_angehaengt() -> None:
    gesehen: list[httpx.Request] = []

    def antwort(anfrage: httpx.Request) -> httpx.Response:
        gesehen.append(anfrage)
        return httpx.Response(200, json={"audioContent": base64.b64encode(MP3).decode()})

    async with mit_google(antwort) as dienste:
        ton = await dienste.sprich(["Eins.", "Zwei."], "Kore")

    assert ton == MP3 * 2
    # Der Server in Europa, nicht der weltweite.
    assert {a.url.host for a in gesehen} == {"eu-texttospeech.googleapis.com"}
    koerper = json.loads(gesehen[1].content)
    assert koerper["input"] == {"markup": "Zwei."}
    assert koerper["voice"]["name"] == "de-DE-Chirp3-HD-Kore"
    assert koerper["audioConfig"]["audioEncoding"] == "MP3"


async def test_eine_leere_tonantwort_ist_ein_fehler() -> None:
    async with mit_google(lambda _: httpx.Response(200, json={})) as dienste:
        with pytest.raises(ki.KiFehler, match="keinen Ton"):
            await dienste.sprich(["Eins."], "Kore")


# --- Pruefen, ob ein Schluessel gilt ------------------------------------------------


async def test_claude_pruefen_fragt_nur_nach_dem_modell() -> None:
    """Eine Geschichte zum Ausprobieren kostete jedes Mal Geld."""
    gesehen: list[httpx2.Request] = []

    def antwort(anfrage: httpx2.Request) -> httpx2.Response:
        gesehen.append(anfrage)
        modell = {"id": ki.CLAUDE_MODELL, "type": "model", "display_name": "x"}
        return httpx2.Response(200, json={**modell, "created_at": "2026-01-01T00:00:00Z"})

    async with mit_claude(antwort) as dienste:
        assert "gilt" in await dienste.pruefe_claude()
    assert [(a.method, a.url.path) for a in gesehen] == [("GET", f"/v1/models/{ki.CLAUDE_MODELL}")]


async def test_claude_pruefen_meldet_einen_falschen_schluessel() -> None:
    async with mit_claude(lambda _: httpx2.Response(401, json={})) as dienste:
        with pytest.raises(ki.KiFehler, match="nicht angenommen"):
            await dienste.pruefe_claude()


async def test_google_pruefen_liest_nur() -> None:
    gesehen: list[httpx.Request] = []

    def antwort(anfrage: httpx.Request) -> httpx.Response:
        gesehen.append(anfrage)
        namen = ("de-DE-Chirp3-HD-Aoede", "de-DE-Standard-A")
        return httpx.Response(200, json={"voices": [{"name": n} for n in namen]})

    async with mit_google(antwort) as dienste:
        assert "gilt" in await dienste.pruefe_gemini()
        assert "1 Stimme" in await dienste.pruefe_stimmen()
    assert [a.method for a in gesehen] == ["GET", "GET"]
    assert [a.headers["x-goog-api-key"] for a in gesehen] == ["schluessel-g", "schluessel-s"]
    assert all("schluessel" not in str(a.url) for a in gesehen)


async def test_jeder_schluessel_wird_bei_seinem_dienst_geprueft(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    class Attrappe(ki.Dienste):
        async def pruefe_claude(self) -> str:
            return f"claude {self._zugaenge.claude}"

        async def pruefe_gemini(self) -> str:
            return f"gemini {self._zugaenge.gemini}"

        async def pruefe_stimmen(self) -> str:
            return f"stimmen {self._zugaenge.stimmen}"

    monkeypatch.setattr(ki, "Dienste", Attrappe)
    antworten = [await d.pruefen({d.namen[0]: "wert"}) for d in zugang.FREMDDIENSTE]
    assert antworten == ["claude wert", "gemini wert", "stimmen wert"]
