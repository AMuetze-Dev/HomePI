"""Gemini: schreibt, liest gegen und liest vor. Hier faellt Netz an, sonst nichts.

Ein Schluessel aus Google AI Studio genuegt fuer alles. Er gilt NICHT fuer
"Cloud Text-to-Speech" - das ist ein anderer Dienst, der ihn mit 401 abweist.

Alle drei Modelle haben ein Gratis-Kontingent. Solange am Projekt keine
Abrechnung haengt, kann nichts etwas kosten; ist das Kontingent leer, sagt
Google 429, und die Warteschlange wartet (``Pause``).

An Google gehen Thema, Alter in Monaten und Text. Kein Name, kein
Geburtsdatum. Der Schluessel steht nur in einer Kopfzeile, nie in der
Adresse - Adressen landen in Protokollen.
"""

from __future__ import annotations

import asyncio
import base64
import logging
from types import TracebackType
from typing import Any, Self

import httpx
from homepi_core import ServiceError
from pydantic import BaseModel, ValidationError

from . import dienst, ton
from .schemas import Geschichtstext, Gutachten

log = logging.getLogger(__name__)

URL = "https://generativelanguage.googleapis.com/v1beta"
#: Geschrieben und gegengelesen wird mit zwei verschiedenen Modellen, damit
#: nicht dasselbe seine eigenen Fehler durchwinkt.
SCHREIBER = "gemini-4-hydrogen"
PRUEFMODELL = "gemini-3.8-flash"
STIMMMODELL = "gemini-3.8-flash-tts"
#: So heisst der Pruefer im Bericht.
PRUEFER = "Gemini"

ZEITLIMIT_S = 300.0
#: Beim Pruefen des Schluessels wartet jemand vor dem Knopf.
PRUEFLIMIT_S = 20.0
#: Jeder Versuch zaehlt im Kontingent.
SPRECHVERSUCHE = 2
VORTRAG = "warm, ruhig und langsam, wie beim Vorlesen am Bett"


class KiFehler(ServiceError):
    """Google hat nicht geliefert. Die Meldung geht woertlich an die Eltern."""

    status = 502
    title = "Gemini hat nicht geliefert"


class Pause(ServiceError):
    """Kontingent leer oder Google nicht da. Die Geschichte kann nichts dafuer,
    deshalb bleibt sie in der Schlange."""

    status = 503
    title = "Gemini macht gerade Pause"


def _schema(modell: type[BaseModel]) -> dict[str, Any]:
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


def _fehler(status: int, grund: str) -> ServiceError:
    """Was Google meldet, als Satz fuer die Eltern."""
    if status == 429:
        if "limit: 0" in grund:
            # Kein leeres Kontingent, sondern gar keins: Warten hilft nie.
            return KiFehler("Euer Google-Projekt hat für dieses Modell kein Gratis-Kontingent.")
        return Pause("Das Gratis-Kontingent bei Google ist gerade aufgebraucht.")
    if status >= 500:
        return Pause("Google ist gerade überlastet.")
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
        """Ohne ``koerper`` wird nur gelesen - so prueft die Verwaltung."""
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
            log.warning("Geschichten: Gemini meldet %s: %s", antwort.status_code, grund[:300])
            raise _fehler(antwort.status_code, grund)
        return daten

    async def pruefe(self) -> str:
        """Fragt nach den drei Modellen. Das verbraucht nichts vom Kontingent."""
        for modell in (SCHREIBER, PRUEFMODELL, STIMMMODELL):
            await self._frage(f"models/{modell}", zeitlimit=PRUEFLIMIT_S)
        return "Der Schlüssel gilt zum Schreiben, Gegenlesen und Vorlesen."

    # --- Schreiben und Gegenlesen ------------------------------------------------------

    async def _antworte[M: BaseModel](
        self, modell: str, rolle: str, auftrag: str, als: type[M]
    ) -> M:
        daten = await self._frage(
            f"models/{modell}:generateContent",
            {
                "systemInstruction": {"parts": [{"text": rolle}]},
                "contents": [{"role": "user", "parts": [{"text": auftrag}]}],
                "generationConfig": {
                    "responseMimeType": "application/json",
                    "responseJsonSchema": _schema(als),
                },
            },
        )
        kandidaten = daten.get("candidates") or []
        if not kandidaten:
            grund = (daten.get("promptFeedback") or {}).get("blockReason", "ohne Angabe")
            raise KiFehler(f"Gemini hat das abgelehnt ({grund}). Versucht ein anderes Stichwort.")
        ende = kandidaten[0].get("finishReason", "STOP")
        if ende != "STOP":
            raise KiFehler(f"Gemini hat mittendrin aufgehört ({ende}).")
        teile = (kandidaten[0].get("content") or {}).get("parts") or []
        # Teile mit "thought" sind Zwischengedanken, nicht die Antwort.
        text = "".join(t.get("text", "") for t in teile if not t.get("thought"))
        try:
            return als.model_validate_json(text)
        except ValidationError as fehler:
            # Der Inhalt bleibt draussen: Er kann lang sein, und im Protokoll
            # hat er nichts zu suchen.
            log.warning("Geschichten: unlesbare Antwort von %s: %s", modell, fehler.error_count())
            raise KiFehler(
                "Die Antwort von Gemini war unlesbar. Ein neuer Versuch hilft oft."
            ) from None

    async def schreibe(self, auftrag: str) -> Geschichtstext:
        """Schreiben und Ueberarbeiten: derselbe Aufruf, ein anderer Auftrag."""
        return await self._antworte(SCHREIBER, dienst.SCHREIBROLLE, auftrag, Geschichtstext)

    async def lies_gegen(self, auftrag: str) -> Gutachten:
        return await self._antworte(PRUEFMODELL, dienst.PRUEFROLLE, auftrag, Gutachten)

    # --- Vorlesen ------------------------------------------------------------------------

    async def sprich(self, stuecke: list[str], stimme: str) -> tuple[bytes, int]:
        """MP3 und Dauer in Millisekunden. ``stimme`` ist ein Name aus ``stimmen``."""
        pcm = ton.setze_zusammen([await self._stueck(s, stimme) for s in stuecke])
        mp3 = await asyncio.to_thread(ton.als_mp3, pcm)
        return mp3, round(ton.sekunden(pcm) * 1000)

    async def _stueck(self, text: str, stimme: str) -> bytes:
        for versuch in range(SPRECHVERSUCHE):
            daten = await self._frage(
                "interactions",
                {
                    "model": STIMMMODELL,
                    "input": [
                        {
                            "type": "user_input",
                            "content": [
                                {
                                    "type": "text",
                                    "text": text,
                                    "annotations": [{"type": "speech_metadata", "style": VORTRAG}],
                                }
                            ],
                        }
                    ],
                    "response_format": {"type": "audio", "mime_type": "audio/l16"},
                    "generation_config": {"speech_config": [{"voice": stimme}]},
                    # Sonst hebt Google jede Anfrage auf.
                    "store": False,
                },
            )
            pcm = _ton_aus(daten)
            if dienst.klingt_vollstaendig(text, ton.sekunden(pcm)):
                return pcm
            log.info("Geschichten: Ton unvollstaendig, Versuch %s", versuch + 1)
        raise KiFehler("Google hat den Text nicht vollständig vorgelesen. Versucht es noch einmal.")


def _ton_aus(daten: dict[str, Any]) -> bytes:
    """Der letzte Ton der Antwort, ohne WAV-Kopf."""
    toene = [
        inhalt.get("data", "")
        for schritt in daten.get("steps") or []
        if schritt.get("type") == "model_output"
        for inhalt in schritt.get("content") or []
        if inhalt.get("type") == "audio"
    ]
    try:
        roh = base64.b64decode(toene[-1], validate=True)
        return ton.rohdaten(roh)
    except (IndexError, TypeError, ValueError):
        raise KiFehler("Google hat keinen Ton geliefert.") from None
