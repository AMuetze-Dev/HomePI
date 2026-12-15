"""Claude, Gemini und die Google-Stimmen. Hier faellt Netz an, sonst nichts.

Geschrieben wird mit Claude, gegengelesen mit Gemini: zwei Anbieter, damit
nicht dieselbe KI ihre eigenen Fehler durchwinkt.

An die Dienste gehen Thema, Alter in Monaten und Text. Kein Name, kein
Geburtsdatum. Die Schluessel stehen nur in Kopfzeilen, nie in Adressen -
Adressen landen in Protokollen.
"""

from __future__ import annotations

import asyncio
import base64
import binascii
import importlib
import logging
from collections.abc import Sequence
from types import TracebackType
from typing import Any, Self

import httpx
import httpx2
from homepi_core import ServiceError
from pydantic import BaseModel, ValidationError

from .dienst import PRUEFROLLE, SCHREIBROLLE, SPRECHTEMPO, Zugaenge
from .schemas import Geschichtstext, Gutachten
from .stimmen import google_name

log = logging.getLogger(__name__)

CLAUDE_MODELL = "claude-opus-5-5"
GEMINI_MODELL = "gemini-3.8-flash"
#: So heisst der Pruefer im Bericht.
PRUEFER = "Gemini"

GEMINI_URL = (
    f"https://generativelanguage.googleapis.com/v1beta/models/{GEMINI_MODELL}:generateContent"
)
#: Der europaeische Endpunkt; der Text wird dort verarbeitet.
STIMMEN_URL = "https://eu-texttospeech.googleapis.com/v1/text:synthesize"

ZEITLIMIT_S = 180.0


class KiFehler(ServiceError):
    """Der Dienst hat nicht geliefert. Die Meldung geht woertlich an die Eltern."""

    status = 502
    title = "Der Dienst hat nicht geliefert"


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


def _lies[M: BaseModel](modell: type[M], text: str, wer: str) -> M:
    try:
        return modell.model_validate_json(text)
    except ValidationError as fehler:
        log.warning("Geschichten: unlesbare Antwort von %s: %s", wer, fehler.error_count())
        raise KiFehler(
            f"Die Antwort von {wer} war unlesbar. Ein neuer Versuch hilft oft."
        ) from None


class Dienste:
    """Die drei Dienste mit ihren Verbindungen. Als ``async with`` benutzen."""

    def __init__(
        self,
        zugaenge: Zugaenge,
        *,
        claude_transport: httpx2.AsyncBaseTransport | None = None,
        google_transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        self._zugaenge = zugaenge
        self._claude_transport = claude_transport
        self._google = httpx.AsyncClient(timeout=ZEITLIMIT_S, transport=google_transport)

    async def __aenter__(self) -> Self:
        return self

    async def __aexit__(
        self,
        art: type[BaseException] | None,
        fehler: BaseException | None,
        spur: TracebackType | None,
    ) -> None:
        await self._google.aclose()

    # --- Claude ---------------------------------------------------------------------

    async def schreibe(self, auftrag: str) -> Geschichtstext:
        """Schreiben und Ueberarbeiten: derselbe Aufruf, ein anderer Auftrag."""
        # Erst hier laden: Das SDK kostet rund 60 MB und einige Sekunden, und
        # die zahlte sonst jeder Start des Gateways. Im Thread, damit die
        # anderen Artefakte so lange weiter antworten.
        await asyncio.to_thread(importlib.import_module, "anthropic")
        import anthropic

        client = anthropic.AsyncAnthropic(
            api_key=self._zugaenge.claude,
            timeout=ZEITLIMIT_S,
            http_client=anthropic.DefaultAsyncHttpxClient(transport=self._claude_transport)
            if self._claude_transport
            else None,
        )
        try:
            async with client:
                antwort = await client.beta.messages.create(
                    model=CLAUDE_MODELL,
                    max_tokens=16_000,
                    system=SCHREIBROLLE,
                    messages=[{"role": "user", "content": auftrag}],
                    output_config={
                        "effort": "medium",
                        "format": {"type": "json_schema", "schema": _schema(Geschichtstext)},
                    },
                    # Lehnt ein Filter faelschlich ab, uebernimmt ein anderes
                    # Claude-Modell denselben Auftrag.
                    betas=["server-side-fallback-2026-07-01"],
                    fallbacks="default",
                )
        except (anthropic.AuthenticationError, anthropic.PermissionDeniedError):
            raise KiFehler("Der Schlüssel für Claude wird nicht angenommen.") from None
        except anthropic.RateLimitError:
            raise KiFehler(
                "Claude ist gerade ausgelastet. Versucht es später noch einmal."
            ) from None
        except anthropic.APIStatusError as fehler:
            raise KiFehler(f"Claude meldet {fehler.status_code}: {fehler.message}") from None
        except anthropic.APIConnectionError:
            raise KiFehler("Claude ist nicht erreichbar.") from None

        if antwort.stop_reason == "refusal":
            raise KiFehler("Claude hat dieses Thema abgelehnt. Versucht ein anderes Stichwort.")
        if antwort.stop_reason == "max_tokens":
            raise KiFehler("Die Geschichte wurde zu lang. Wählt eine kürzere Länge.")
        text = "".join(b.text for b in antwort.content if b.type == "text")
        return _lies(Geschichtstext, text, "Claude")

    # --- Google ----------------------------------------------------------------------

    async def _frage_google(
        self, wer: str, url: str, schluessel: str, koerper: dict[str, Any]
    ) -> dict[str, Any]:
        try:
            antwort = await self._google.post(
                url, json=koerper, headers={"x-goog-api-key": schluessel}
            )
        except httpx.HTTPError:
            raise KiFehler(f"{wer} ist nicht erreichbar.") from None
        try:
            daten = antwort.json()
        except ValueError:
            daten = {}
        if antwort.is_error or not isinstance(daten, dict):
            fehler = daten.get("error") if isinstance(daten, dict) else None
            grund = fehler.get("message", "") if isinstance(fehler, dict) else ""
            raise KiFehler(f"{wer}: Fehler {antwort.status_code}. {grund}".strip())
        return daten

    async def lies_gegen(self, auftrag: str) -> Gutachten:
        daten = await self._frage_google(
            "Gemini",
            GEMINI_URL,
            self._zugaenge.gemini,
            {
                "systemInstruction": {"parts": [{"text": PRUEFROLLE}]},
                "contents": [{"role": "user", "parts": [{"text": auftrag}]}],
                "generationConfig": {
                    "responseMimeType": "application/json",
                    "responseJsonSchema": _schema(Gutachten),
                },
            },
        )
        kandidaten = daten.get("candidates") or []
        if not kandidaten:
            grund = (daten.get("promptFeedback") or {}).get("blockReason", "ohne Angabe")
            raise KiFehler(f"Gemini hat das Gegenlesen abgelehnt ({grund}).")
        ende = kandidaten[0].get("finishReason", "STOP")
        if ende != "STOP":
            raise KiFehler(f"Gemini hat das Gegenlesen abgebrochen ({ende}).")
        teile = (kandidaten[0].get("content") or {}).get("parts") or []
        # Teile mit "thought" sind Zwischengedanken, nicht die Antwort.
        text = "".join(t.get("text", "") for t in teile if not t.get("thought"))
        return _lies(Gutachten, text, "Gemini")

    async def sprich(self, stuecke: Sequence[str], stimme: str) -> bytes:
        """Ein MP3 aus allen Happen. MP3-Bloecke stehen fuer sich, deshalb
        lassen sich die Antworten aneinanderhaengen."""
        ton = b""
        for stueck in stuecke:
            daten = await self._frage_google(
                "Die Google-Stimme",
                STIMMEN_URL,
                self._zugaenge.stimmen,
                {
                    "input": {"markup": stueck},
                    "voice": {"languageCode": "de-DE", "name": google_name(stimme)},
                    "audioConfig": {"audioEncoding": "MP3", "speakingRate": SPRECHTEMPO},
                },
            )
            try:
                happen = base64.b64decode(daten.get("audioContent", ""), validate=True)
            except (binascii.Error, TypeError, ValueError):
                happen = b""
            if not happen:
                raise KiFehler("Google hat keinen Ton geliefert.")
            ton += happen
        return ton
