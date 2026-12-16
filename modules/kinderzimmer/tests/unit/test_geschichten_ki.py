"""Was an Gemini geht und was bei Fehlern beim Benutzer ankommt."""

from __future__ import annotations

import base64
import io
import json
import wave
from collections.abc import Callable
from typing import Any

import httpx
import pytest

from homepi_kinderzimmer.geschichten import dienst, ki, ton, zugang

TEXT = {"titel": "Delfine", "text": "Es war Abend.", "botschaft": "Ruhe.", "tatsachen": []}
URTEIL = {"ok": True, "anmerkung": "Passt."}
GUTACHTEN = {
    **dict.fromkeys(("alter", "sprache", "geborgenheit", "fakten", "wert", "ausklang"), URTEIL),
    "aenderungen": [],
    "fazit": "Schön.",
}
SATZ = "Der kleine Delfin schwimmt übers Meer und freut sich auf den Abend."


def antwort(inhalt: object, ende: str = "STOP") -> dict[str, Any]:
    teile = [{"text": "Ich überlege.", "thought": True}, {"text": json.dumps(inhalt)}]
    return {"candidates": [{"content": {"parts": teile}, "finishReason": ende}]}


def gesprochen(daten: bytes) -> dict[str, Any]:
    inhalt = {"type": "audio", "data": base64.b64encode(daten).decode()}
    return {"steps": [{"type": "model_output", "content": [inhalt]}]}


def fehler(status: int, meldung: str) -> httpx.Response:
    return httpx.Response(status, json={"error": {"code": status, "message": meldung}})


def mit(bearbeiter: Callable[[httpx.Request], httpx.Response]) -> ki.Dienste:
    return ki.Dienste("geheim", transport=httpx.MockTransport(bearbeiter))


def pcm(sekunden: float) -> bytes:
    return b"\x10\x00" * int(ton.RATE * sekunden)


# --- Schreiben und Gegenlesen ----------------------------------------------------------


async def test_geschrieben_und_gegengelesen_wird_von_zwei_verschiedenen_modellen() -> None:
    """Sonst winkte dasselbe Modell seine eigenen Fehler durch."""
    gesehen: list[httpx.Request] = []

    def bearbeite(anfrage: httpx.Request) -> httpx.Response:
        gesehen.append(anfrage)
        schreibt = ki.SCHREIBER[0] in str(anfrage.url)
        return httpx.Response(200, json=antwort(TEXT if schreibt else GUTACHTEN))

    async with mit(bearbeite) as dienste:
        text = await dienste.schreibe("Schreibe über Delfine.")
        gutachten = await dienste.lies_gegen("Lies das.")

    assert (text.titel, gutachten.fazit) == ("Delfine", "Schön.")
    assert [str(a.url).rsplit("/", 1)[-1] for a in gesehen] == [
        f"{ki.SCHREIBER[0]}:generateContent",
        f"{ki.PRUEFMODELLE[0]}:generateContent",
    ]
    assert ki.SCHREIBER[0] != ki.PRUEFMODELLE[0]
    koerper = json.loads(gesehen[0].content)
    assert koerper["contents"][0]["parts"][0]["text"] == "Schreibe über Delfine."
    assert "$ref" not in json.dumps(json.loads(gesehen[1].content))


async def test_der_schluessel_steht_nicht_in_der_adresse() -> None:
    def bearbeite(anfrage: httpx.Request) -> httpx.Response:
        assert "geheim" not in str(anfrage.url)
        assert anfrage.headers["x-goog-api-key"] == "geheim"
        return httpx.Response(200, json=antwort(TEXT))

    async with mit(bearbeite) as dienste:
        await dienste.schreibe("x")


@pytest.mark.parametrize(
    ("wie", "meldung"),
    [
        (httpx.Response(200, json=antwort(TEXT, "SAFETY")), "SAFETY"),
        (httpx.Response(200, json={"promptFeedback": {"blockReason": "OTHER"}}), "Stichwort"),
        (httpx.Response(200, json=antwort({"titel": "x"})), "unlesbar"),
        (fehler(400, "API key not valid. Please pass a valid API key."), "Schlüssel"),
        (fehler(401, "API key not valid."), "Schlüssel"),
        (fehler(404, "model not found"), "404"),
        (fehler(429, "Quota exceeded, limit: 0, model: x"), "kein Gratis-Kontingent"),
    ],
)
async def test_was_schiefgeht_steht_in_worten_da(wie: httpx.Response, meldung: str) -> None:
    async with mit(lambda _: wie) as dienste:
        with pytest.raises(ki.KiFehler, match=meldung):
            await dienste.schreibe("x")


@pytest.mark.parametrize(
    ("status", "meldung"), [(429, "aufgebraucht"), (503, "überlastet"), (500, "überlastet")]
)
async def test_leeres_kontingent_heisst_warten_nicht_scheitern(status: int, meldung: str) -> None:
    async with mit(lambda _: fehler(status, "limit: 20")) as dienste:
        with pytest.raises(ki.Pause, match=meldung):
            await dienste.schreibe("x")


async def test_ohne_netz_wird_gewartet() -> None:
    def bearbeite(anfrage: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("weg", request=anfrage)

    async with mit(bearbeite) as dienste:
        with pytest.raises(ki.Pause, match="nicht erreichbar"):
            await dienste.schreibe("x")


@pytest.mark.parametrize(
    ("grund", "sekunden"),
    [
        ("Please retry in 21s or upgrade", 21),
        ("Please retry in 2h31m32s or", 9092),
        ("retry in 1m", 60),
        ("retry in 20.5s", 20.5),
        ("retry in a while", None),
        ("", None),
    ],
)
def test_google_sagt_wie_lange_es_dauert(grund: str, sekunden: float | None) -> None:
    assert ki.wartezeit(grund) == sekunden


async def test_die_minutengrenze_wird_abgewartet(monkeypatch: pytest.MonkeyPatch) -> None:
    gewartet: list[float] = []

    async def warte(sekunden: float) -> None:
        gewartet.append(sekunden)

    monkeypatch.setattr(ki, "_warte", warte)
    antworten = iter([fehler(429, "Please retry in 21s"), httpx.Response(200, json=antwort(TEXT))])
    async with mit(lambda _: next(antworten)) as dienste:
        assert (await dienste.schreibe("x")).titel == "Delfine"
    assert gewartet == [22]


async def test_ewig_wird_auch_auf_die_minutengrenze_nicht_gewartet(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    async def warte(_: float) -> None:
        return None

    monkeypatch.setattr(ki, "_warte", warte)
    async with mit(lambda _: fehler(429, "Please retry in 21s")) as dienste:
        with pytest.raises(ki.Pause):
            await dienste.schreibe("x")


async def test_bei_der_tagesgrenze_steht_fest_bis_wann() -> None:
    async with mit(lambda _: fehler(429, "Please retry in 2h31m32s")) as dienste:
        with pytest.raises(ki.Pause) as gefangen:
            await dienste.schreibe("x")
    assert gefangen.value.sekunden == 9092


def _modell(anfrage: httpx.Request) -> str:
    return anfrage.url.path.rsplit("/", 1)[-1].split(":")[0]


async def test_ist_der_schreiber_ueberlastet_schreibt_die_reserve() -> None:
    gefragt: list[str] = []

    def bearbeite(anfrage: httpx.Request) -> httpx.Response:
        gefragt.append(_modell(anfrage))
        if gefragt[-1] == ki.SCHREIBER[0]:
            return fehler(503, "This model is currently experiencing high demand.")
        return httpx.Response(200, json=antwort(TEXT))

    async with mit(bearbeite) as dienste:
        assert (await dienste.schreibe("x")).titel == "Delfine"
    assert gefragt == list(ki.SCHREIBER)


async def test_eine_abgelehnte_anfrage_geht_nicht_an_die_reserve() -> None:
    gefragt: list[str] = []

    def bearbeite(anfrage: httpx.Request) -> httpx.Response:
        gefragt.append(_modell(anfrage))
        return fehler(400, "Invalid argument")

    async with mit(bearbeite) as dienste:
        with pytest.raises(ki.KiFehler):
            await dienste.schreibe("x")
    assert len(gefragt) == 1


async def test_geht_kein_modell_zaehlt_das_das_zuerst_wieder_kann() -> None:
    """Das eine ist ueberlastet, das andere bis morgen leer: Dann lohnt sich
    der naechste Versuch bald und nicht erst morgen."""

    def bearbeite(anfrage: httpx.Request) -> httpx.Response:
        if _modell(anfrage) == ki.SCHREIBER[0]:
            return fehler(503, "high demand")
        return fehler(429, "Please retry in 2h31m32s")

    async with mit(bearbeite) as dienste:
        with pytest.raises(ki.Pause, match="überlastet") as gefangen:
            await dienste.schreibe("x")
    assert gefangen.value.sekunden is None


# --- Vorlesen ------------------------------------------------------------------------------


async def test_vorgelesen_wird_mit_der_gewaehlten_stimme_und_mit_pausen() -> None:
    gesehen: list[dict[str, Any]] = []

    def bearbeite(anfrage: httpx.Request) -> httpx.Response:
        assert str(anfrage.url) == f"{ki.URL}/interactions"
        gesehen.append(json.loads(anfrage.content))
        return httpx.Response(200, json=gesprochen(pcm(5)))

    async with mit(bearbeite) as dienste:
        mp3, dauer_ms = await dienste.sprich([SATZ, SATZ], "Sulafat")

    assert dauer_ms == 10_000 + ton.PAUSE_STUECK_MS + ton.PAUSE_ENDE_MS
    assert mp3[0] == 0xFF
    assert len(gesehen) == 2
    assert gesehen[0]["model"] == ki.STIMMMODELLE[0]
    assert gesehen[0]["generation_config"]["speech_config"] == [{"voice": "Sulafat"}]
    assert gesehen[0]["input"][0]["content"][0]["text"] == SATZ
    assert gesehen[0]["store"] is False


async def test_ist_das_gute_modell_leer_liest_die_reserve_die_ganze_geschichte() -> None:
    """Auch das erste Stueck neu: Ein Wechsel mittendrin waere zu hoeren."""
    gefragt: list[str] = []

    def bearbeite(anfrage: httpx.Request) -> httpx.Response:
        modell = json.loads(anfrage.content)["model"]
        gefragt.append(modell)
        if modell == ki.STIMMMODELLE[0] and len(gefragt) == 2:
            return fehler(429, "Please retry in 2h31m32s")
        return httpx.Response(200, json=gesprochen(pcm(5)))

    async with mit(bearbeite) as dienste:
        await dienste.sprich([SATZ, SATZ], "Kore")
    gut, reserve = ki.STIMMMODELLE
    assert gefragt == [gut, gut, reserve, reserve]


async def test_hoerproben_ruehren_das_gute_modell_nicht_an() -> None:
    gefragt: list[str] = []

    def bearbeite(anfrage: httpx.Request) -> httpx.Response:
        gefragt.append(json.loads(anfrage.content)["model"])
        return fehler(429, "Please retry in 2h31m32s")

    async with mit(bearbeite) as dienste:
        with pytest.raises(ki.KontingentLeer):
            await dienste.sprich([SATZ], "Kore", ki.PROBENMODELLE)
    assert gefragt == ["gemini-3.8-flash-lite-tts"]


async def test_ein_wav_statt_rohdaten_knackt_nicht() -> None:
    puffer = io.BytesIO()
    with wave.open(puffer, "wb") as datei:
        datei.setnchannels(1)
        datei.setsampwidth(2)
        datei.setframerate(ton.RATE)
        datei.writeframes(pcm(5))
    async with mit(lambda _: httpx.Response(200, json=gesprochen(puffer.getvalue()))) as dienste:
        _, dauer_ms = await dienste.sprich([SATZ], "Kore")
    assert dauer_ms == 5_000 + ton.PAUSE_ENDE_MS


async def test_abgebrochenes_vorlesen_wird_wiederholt() -> None:
    laengen = iter([0.5, 5.0])
    async with mit(lambda _: httpx.Response(200, json=gesprochen(pcm(next(laengen))))) as dienste:
        _, dauer_ms = await dienste.sprich([SATZ], "Kore")
    assert dauer_ms == 5_000 + ton.PAUSE_ENDE_MS


async def test_was_nie_vollstaendig_ist_kommt_nicht_ans_kind() -> None:
    versuche = 0

    def bearbeite(_: httpx.Request) -> httpx.Response:
        nonlocal versuche
        versuche += 1
        return httpx.Response(200, json=gesprochen(pcm(0.5)))

    async with mit(bearbeite) as dienste:
        with pytest.raises(ki.KiFehler, match="nicht vollständig"):
            await dienste.sprich([SATZ], "Kore")
    assert versuche == ki.SPRECHVERSUCHE


@pytest.mark.parametrize("daten", [{}, {"steps": []}, gesprochen(b"RIFFkaputt")])
async def test_ohne_ton_gibt_es_eine_meldung(daten: dict[str, Any]) -> None:
    async with mit(lambda _: httpx.Response(200, json=daten)) as dienste:
        with pytest.raises(ki.KiFehler, match="keinen Ton"):
            await dienste.sprich([SATZ], "Kore")


# --- Schluessel pruefen ---------------------------------------------------------------------


async def test_pruefen_liest_nur_und_fragt_nach_jedem_modell() -> None:
    gesehen: list[str] = []

    def bearbeite(anfrage: httpx.Request) -> httpx.Response:
        assert anfrage.method == "GET"
        gesehen.append(str(anfrage.url).rsplit("/", 1)[-1])
        return httpx.Response(200, json={"name": "x"})

    async with mit(bearbeite) as dienste:
        assert "gilt" in await dienste.pruefe()
    assert gesehen == [*ki.SCHREIBER, *ki.STIMMMODELLE]


async def test_die_verwaltung_prueft_genau_einen_schluessel(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    gesehen: list[str] = []

    class Dienste(ki.Dienste):
        def __init__(self, schluessel: str) -> None:
            gesehen.append(schluessel)
            super().__init__(
                schluessel, transport=httpx.MockTransport(lambda _: httpx.Response(200, json={}))
            )

    monkeypatch.setattr(ki, "Dienste", Dienste)
    (gemini,) = zugang.FREMDDIENSTE
    assert [w.name for w in gemini.werte] == [dienst.SCHLUESSEL]
    await gemini.pruefen({dienst.SCHLUESSEL: " abc "})
    assert gesehen == ["abc"]
