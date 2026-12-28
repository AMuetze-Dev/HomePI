"""Fragen auf Vorrat: welche Tage fehlen, was Gemini bekommt, was übrig bleibt."""

from __future__ import annotations

import datetime as dt
import json

import httpx
import pytest

from homepi_spiele import ki, tagesfragen
from homepi_spiele.tagesfragen import KiAntwort

HEUTE = dt.date(2026, 12, 28)


def test_nachgelegt_wird_erst_wenn_der_vorrat_knapp_wird() -> None:
    voll = {HEUTE + dt.timedelta(days=i) for i in range(20)}
    assert tagesfragen.fehlende_tage(HEUTE, voll) == []
    knapp = {HEUTE + dt.timedelta(days=i) for i in range(5)}
    fehlend = tagesfragen.fehlende_tage(HEUTE, knapp)
    assert fehlend[0] == HEUTE + dt.timedelta(days=5)
    assert fehlend[-1] == HEUTE + dt.timedelta(days=tagesfragen.VORRAT_TAGE - 1)
    # Eine Lücke weiter vorn wird allein gefüllt ...
    luecke = voll - {HEUTE + dt.timedelta(days=10)}
    assert tagesfragen.fehlende_tage(HEUTE, luecke) == [HEUTE + dt.timedelta(days=10)]
    # ... eine bald fällige mitsamt dem Rest des Monats.
    bald = voll - {HEUTE + dt.timedelta(days=3)}
    fehlend = tagesfragen.fehlende_tage(HEUTE, bald)
    assert fehlend[0] == HEUTE + dt.timedelta(days=3) and len(fehlend) == 16


def test_auftrag_nennt_tage_arten_und_was_schon_dran_war() -> None:
    auftrag = tagesfragen.auftrag(3, ["Wie hoch ist die Zugspitze?"])
    assert "3 Tage" in auftrag and "Zugspitze" in auftrag
    for art in ("auswahl", "schaetzung", "sortieren", "zuordnen"):
        assert art in auftrag


def _tag(*, kaputt: bool = False) -> dict[str, object]:
    return {
        "fragen": [
            {
                "typ": "auswahl",
                "kategorie": "Erdkunde",
                "frage": "Welcher Fluss fließt durch Köln?",
                "optionen": ["Rhein", "Elbe", "Main", "Weser"],
                "richtig": 9 if kaputt else 0,
            },
            {
                "typ": "schaetzung",
                "kategorie": "Bauwerke",
                "frage": "Wie hoch ist der Kölner Dom?",
                "loesung": 157,
                "minimum": 50,
                "maximum": 400,
                "einheit": "m",
            },
            {
                "typ": "zuordnen",
                "kategorie": "Tiere",
                "frage": "Wie heißt das Junge?",
                "paare": [
                    {"links": "Pferd", "rechts": "Fohlen"},
                    {"links": "Kuh", "rechts": "Kalb"},
                    {"links": "Schaf", "rechts": "Lamm"},
                ],
            },
        ]
    }


def test_nur_tage_mit_drei_guten_fragen_kommen_in_den_vorrat() -> None:
    antwort = KiAntwort.model_validate({"tage": [_tag(), _tag(kaputt=True), _tag()]})
    tage = [HEUTE, HEUTE + dt.timedelta(days=1), HEUTE + dt.timedelta(days=2)]
    ergebnis = tagesfragen.verteile(antwort, tage)
    assert set(ergebnis) == {tage[0], tage[2]}
    assert [f["typ"] for f in ergebnis[tage[0]]] == ["auswahl", "schaetzung", "zuordnen"]


async def test_gemini_liefert_json_nach_schema() -> None:
    gesehen: list[dict[str, object]] = []

    def antworte(anfrage: httpx.Request) -> httpx.Response:
        gesehen.append(json.loads(anfrage.content))
        text = json.dumps({"tage": [_tag()]})
        return httpx.Response(
            200,
            json={"candidates": [{"finishReason": "STOP", "content": {"parts": [{"text": text}]}}]},
        )

    async with ki.Dienste("schluessel", transport=httpx.MockTransport(antworte)) as dienste:
        antwort = await dienste.fragen("Auftrag")
    assert len(antwort.tage) == 1
    koerper = gesehen[0]
    assert koerper["generationConfig"]["responseMimeType"] == "application/json"  # type: ignore[index]


async def test_leeres_kontingent_ist_eine_pause() -> None:
    def antworte(anfrage: httpx.Request) -> httpx.Response:
        return httpx.Response(
            429, json={"error": {"message": "Quota exceeded. Please retry in 3h"}}
        )

    async with ki.Dienste("schluessel", transport=httpx.MockTransport(antworte)) as dienste:
        with pytest.raises(ki.Pause):
            await dienste.fragen("Auftrag")
