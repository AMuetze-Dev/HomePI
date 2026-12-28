"""Gemini: schreibt Quizfragen auf Vorrat. Hier faellt Netz an, sonst nichts.

Derselbe Schluessel wie fuer die Gute-Nacht-Geschichten genuegt. Gefragt
wird etwa einmal im Monat mit wenigen Anfragen - weit unter dem
Gratis-Kontingent. Ist es leer oder Google ueberlastet, wird es spaeter
noch einmal versucht; gespielt wird solange mit dem eingebauten Vorrat.
"""

from __future__ import annotations

import logging
from types import TracebackType
from typing import Any, Self

import httpx
from homepi_core import ServiceError
from pydantic import BaseModel, ValidationError

from .tagesfragen import ROLLE, KiAntwort

log = logging.getLogger(__name__)

URL = "https://generativelanguage.googleapis.com/v1beta"
#: Nach Qualitaet; ist eines leer oder ueberlastet, das naechste.
MODELLE = ("gemini-3.6-flash", "gemini-3.5-flash", "gemini-3.1-flash-lite")
ZEITLIMIT_S = 300.0
PRUEFLIMIT_S = 20.0


class KiFehler(ServiceError):
    status = 502
    title = "Gemini hat nicht geliefert"


class Pause(ServiceError):
    """Kontingent leer oder Google nicht da - spaeter noch einmal."""

    status = 503
    title = "Gemini macht gerade Pause"


def schema(modell: type[BaseModel]) -> dict[str, Any]:
    """Das JSON-Schema ohne Verweise - die versteht jeder Dienst anders."""
    roh = modell.model_json_schema()
    teile = roh.pop("$defs", {})

    def aufloesen(knoten: Any) -> Any:
        if isinstance(knoten, dict):
            if "$ref" in knoten:
                return aufloesen(teile[knoten["$ref"].rsplit("/", 1)[-1]])
            return {k: aufloesen(w) for k, w in knoten.items() if k not in ("title", "default")}
        return [aufloesen(k) for k in knoten] if isinstance(knoten, list) else knoten

    return dict(aufloesen(roh))


def fehler_aus(status: int, grund: str) -> ServiceError:
    if status == 429:
        return Pause("Das Gratis-Kontingent bei Google ist gerade aufgebraucht.")
    if status >= 500 or status == 404:
        return Pause("Google kann gerade nicht.")
    if status in (401, 403) or "API key" in grund:
        return KiFehler(
            "Google nimmt den Schlüssel für Gemini nicht an. Er steht in der Verwaltung "
            "unter „Schlüssel & Dienste“."
        )
    return KiFehler(f"Gemini meldet {status}. {grund}".strip())


class Dienste:
    """Die Verbindung zu Gemini. Als ``async with`` benutzen."""

    def __init__(
        self, schluessel: str, *, transport: httpx.AsyncBaseTransport | None = None
    ) -> None:
        self._client = httpx.AsyncClient(
            headers={"x-goog-api-key": schluessel},
            timeout=httpx.Timeout(ZEITLIMIT_S, connect=10),
            transport=transport,
        )

    async def __aenter__(self) -> Self:
        return self

    async def __aexit__(
        self,
        art: type[BaseException] | None,
        fehler: BaseException | None,
        spur: TracebackType | None,
    ) -> None:
        await self._client.aclose()

    async def _frage(
        self, pfad: str, koerper: dict[str, Any] | None = None, *, zeitlimit: float = ZEITLIMIT_S
    ) -> dict[str, Any]:
        try:
            antwort = await self._client.request(
                "GET" if koerper is None else "POST",
                f"{URL}/{pfad}",
                json=koerper,
                timeout=httpx.Timeout(zeitlimit, connect=10),
            )
        except httpx.HTTPError:
            raise Pause("Google ist gerade nicht erreichbar.") from None
        try:
            daten = antwort.json()
        except ValueError:
            daten = {}
        if antwort.is_error or not isinstance(daten, dict):
            fehler = daten.get("error") if isinstance(daten, dict) else None
            grund = str(fehler.get("message", "")) if isinstance(fehler, dict) else ""
            log.warning("Spiele: Gemini meldet %s: %s", antwort.status_code, grund[:300])
            raise fehler_aus(antwort.status_code, grund)
        return daten

    async def pruefe(self) -> str:
        """Fragt nach dem ersten Modell. Das verbraucht nichts vom Kontingent."""
        await self._frage(f"models/{MODELLE[0]}", zeitlimit=PRUEFLIMIT_S)
        return "Der Schlüssel gilt für das Quiz des Tages."

    async def _antworte(self, modell: str, auftrag: str) -> KiAntwort:
        daten = await self._frage(
            f"models/{modell}:generateContent",
            {
                "systemInstruction": {"parts": [{"text": ROLLE}]},
                "contents": [{"role": "user", "parts": [{"text": auftrag}]}],
                "generationConfig": {
                    "responseMimeType": "application/json",
                    "responseJsonSchema": schema(KiAntwort),
                },
            },
        )
        kandidaten = daten.get("candidates") or []
        if not kandidaten or kandidaten[0].get("finishReason", "STOP") != "STOP":
            raise KiFehler("Gemini hat keine vollständige Antwort geliefert.")
        teile = (kandidaten[0].get("content") or {}).get("parts") or []
        text = "".join(t.get("text", "") for t in teile if not t.get("thought"))
        try:
            return KiAntwort.model_validate_json(text)
        except ValidationError:
            raise KiFehler("Die Antwort von Gemini war unlesbar.") from None

    async def fragen(self, auftrag: str) -> KiAntwort:
        """Mit dem ersten Modell, das gerade kann."""
        letzte: Pause | None = None
        for modell in MODELLE:
            try:
                return await self._antworte(modell, auftrag)
            except Pause as pause:
                log.info("Spiele: %s kann gerade nicht", modell)
                letzte = pause
        assert letzte is not None
        raise letzte
