"""Gemini: erfindet neue Rezepte. Hier faellt Netz an, sonst nichts.

Derselbe Schluessel wie fuer die Gute-Nacht-Geschichten genuegt, aber andere
Modelle: Jedes Modell hat sein eigenes Gratis-Kontingent, und so nimmt das
Vorkochen den Geschichten nichts weg. Die Geschichten schreiben mit
``gemini-4-hydrogen`` und ``gemini-3.8-flash``.

Am 17.12.2026 mit eurem Schluessel ausprobiert: ``gemini-3.6-flash`` lieferte
in 40 s brauchbare Rezepte mit Mengen, Geraeten und Zeiten;
``gemini-3.5-flash`` war ueberlastet; ``gemini-3.1-flash-lite`` ist schnell,
aber knapper. ``gemini-2.5-flash`` gibt es fuer neue Nutzer nicht mehr.

Gefragt wird selten - ein Auftrag bringt mehrere Rezepte, und Woche fuer Woche
rechnet das Modul ohne KI. Bei der Minutengrenze wartet dieses Modul selbst,
bei der Tagesgrenze die Warteschlange (``Pause``).
"""

from __future__ import annotations

import asyncio
import logging
import re
from collections.abc import Awaitable, Callable, Sequence
from types import TracebackType
from typing import Any, Self

import httpx
from homepi_core import ServiceError
from pydantic import BaseModel, ValidationError

from . import kiauftrag
from .kiauftrag import KiIdeen

log = logging.getLogger(__name__)

URL = "https://generativelanguage.googleapis.com/v1beta"
#: Nach Qualitaet; ist eines leer oder ueberlastet, das naechste.
MODELLE = ("gemini-3.6-flash", "gemini-3.5-flash", "gemini-3.1-flash-lite")
ZEITLIMIT_S = 300.0
PRUEFLIMIT_S = 20.0
KURZ_S = 65.0
KURZE_PAUSEN = 3


class KiFehler(ServiceError):
    status = 502
    title = "Gemini hat nicht geliefert"


class Pause(ServiceError):
    """Kontingent leer oder Google nicht da. Der Auftrag bleibt in der Schlange."""

    status = 503
    title = "Gemini macht gerade Pause"

    def __init__(self, detail: str, *, sekunden: float | None = None) -> None:
        super().__init__(detail)
        self.sekunden = sekunden


class KontingentLeer(Pause):
    """Dieses Modell liefert vorerst nichts mehr - ein anderes vielleicht schon."""


#: Austauschbar, damit die Tests nicht warten.
_warte: Callable[[float], Awaitable[None]] = asyncio.sleep


def wartezeit(grund: str) -> float | None:
    """Aus "Please retry in 2h31m32s" werden Sekunden."""
    fund = re.search(r"retry in (?=\d)(?:(\d+)h)?(?:(\d+)m)?(?:(\d+(?:\.\d+)?)s)?", grund)
    if fund is None:
        return None
    stunden, minuten, sekunden = (float(teil or 0) for teil in fund.groups())
    return stunden * 3600 + minuten * 60 + sekunden


def schema(modell: type[BaseModel]) -> dict[str, Any]:
    """Das JSON-Schema ohne Verweise - die versteht jeder Dienst anders."""
    roh = modell.model_json_schema()
    teile = roh.pop("$defs", {})

    def aufloesen(knoten: Any) -> Any:
        if isinstance(knoten, dict):
            if "$ref" in knoten:
                return aufloesen(teile[knoten["$ref"].rsplit("/", 1)[-1]])
            return {
                k: aufloesen(w)
                for k, w in knoten.items()
                if k not in ("title", "description", "minLength")
            }
        return [aufloesen(k) for k in knoten] if isinstance(knoten, list) else knoten

    return dict(aufloesen(roh))


def fehler_aus(status: int, grund: str) -> ServiceError:
    if status == 429:
        if "limit: 0" in grund:
            return KontingentLeer(
                "Euer Google-Projekt hat für dieses Modell kein Gratis-Kontingent."
            )
        return KontingentLeer(
            "Das Gratis-Kontingent bei Google ist gerade aufgebraucht.", sekunden=wartezeit(grund)
        )
    if status >= 500:
        return Pause("Google ist gerade überlastet. Mit eurem Kontingent hat das nichts zu tun.")
    if status == 404:
        return KontingentLeer("Google bietet dieses Modell nicht mehr an.")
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
        for _ in range(KURZE_PAUSEN):
            try:
                return await self._frage_einmal(pfad, koerper, zeitlimit)
            except KontingentLeer as fehler:
                if fehler.sekunden is None or fehler.sekunden > KURZ_S:
                    raise
                await _warte(fehler.sekunden + 1)
        return await self._frage_einmal(pfad, koerper, zeitlimit)

    async def _frage_einmal(
        self, pfad: str, koerper: dict[str, Any] | None, zeitlimit: float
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
            log.warning("Vorkochen: Gemini meldet %s: %s", antwort.status_code, grund[:300])
            raise fehler_aus(antwort.status_code, grund)
        return daten

    async def pruefe(self) -> str:
        """Fragt nach dem ersten Modell. Das verbraucht nichts vom Kontingent."""
        await self._frage(f"models/{MODELLE[0]}", zeitlimit=PRUEFLIMIT_S)
        return "Der Schlüssel gilt für neue Rezeptideen."

    async def _mit_reserve[T](
        self, modelle: Sequence[str], frage: Callable[[str], Awaitable[T]]
    ) -> T:
        pausen: list[Pause] = []
        for modell in modelle:
            try:
                return await frage(modell)
            except Pause as fehler:
                log.info("Vorkochen: %s kann gerade nicht", modell)
                pausen.append(fehler)
        raise min(pausen, key=lambda p: p.sekunden or 0)

    async def _antworte(self, modell: str, auftrag: str) -> KiIdeen:
        daten = await self._frage(
            f"models/{modell}:generateContent",
            {
                "systemInstruction": {"parts": [{"text": kiauftrag.ROLLE}]},
                "contents": [{"role": "user", "parts": [{"text": auftrag}]}],
                "generationConfig": {
                    "responseMimeType": "application/json",
                    "responseJsonSchema": schema(KiIdeen),
                },
            },
        )
        kandidaten = daten.get("candidates") or []
        if not kandidaten:
            grund = (daten.get("promptFeedback") or {}).get("blockReason", "ohne Angabe")
            raise KiFehler(f"Gemini hat das abgelehnt ({grund}). Versucht einen anderen Wunsch.")
        ende = kandidaten[0].get("finishReason", "STOP")
        if ende != "STOP":
            raise KiFehler(f"Gemini hat mittendrin aufgehört ({ende}).")
        teile = (kandidaten[0].get("content") or {}).get("parts") or []
        text = "".join(t.get("text", "") for t in teile if not t.get("thought"))
        try:
            return KiIdeen.model_validate_json(text)
        except ValidationError as fehler:
            log.warning("Vorkochen: unlesbare Antwort von %s: %s", modell, fehler.error_count())
            raise KiFehler(
                "Die Antwort von Gemini war unlesbar. Ein neuer Versuch hilft oft."
            ) from None

    async def ideen(self, auftrag: str) -> KiIdeen:
        return await self._mit_reserve(MODELLE, lambda m: self._antworte(m, auftrag))
