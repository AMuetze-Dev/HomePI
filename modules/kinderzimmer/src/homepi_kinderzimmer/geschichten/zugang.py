"""Die drei Dienste der Geschichten fuer "Schlüssel & Dienste" in der Verwaltung."""

from __future__ import annotations

from collections.abc import Mapping

from homepi_core import Einstellwert, Fremddienst

from . import dienst, ki


async def _claude(werte: Mapping[str, str]) -> str:
    async with ki.Dienste(dienst.zugaenge_aus(werte)) as dienste:
        return await dienste.pruefe_claude()


async def _gemini(werte: Mapping[str, str]) -> str:
    async with ki.Dienste(dienst.zugaenge_aus(werte)) as dienste:
        return await dienste.pruefe_gemini()


async def _stimmen(werte: Mapping[str, str]) -> str:
    async with ki.Dienste(dienst.zugaenge_aus(werte)) as dienste:
        return await dienste.pruefe_stimmen()


_LIMIT = "Jeder Aufruf kostet, deshalb dort auch ein Ausgabenlimit setzen."

FREMDDIENSTE = (
    Fremddienst(
        id="claude",
        titel="Claude",
        werte=(
            Einstellwert(
                dienst.CLAUDE, "API-Schlüssel", "Auf platform.claude.com unter „API keys“."
            ),
        ),
        pruefen=_claude,
        beschreibung=f"Schreibt die Gute-Nacht-Geschichten. {_LIMIT}",
    ),
    Fremddienst(
        id="gemini",
        titel="Gemini",
        werte=(
            Einstellwert(
                dienst.GEMINI,
                "API-Schlüssel",
                "Auf aistudio.google.com. Mit hinterlegter Abrechnung verwendet Google die "
                "Texte nicht zur Verbesserung der eigenen Produkte.",
            ),
        ),
        pruefen=_gemini,
        beschreibung=f"Liest die Gute-Nacht-Geschichten gegen. {_LIMIT}",
    ),
    Fremddienst(
        id="stimmen",
        titel="Google-Stimmen",
        werte=(
            Einstellwert(
                dienst.STIMMEN,
                "API-Schlüssel",
                "Auf console.cloud.google.com die „Cloud Text-to-Speech API“ einschalten, dann "
                "unter „Anmeldedaten“ einen Schlüssel nur für diese API anlegen.",
            ),
        ),
        pruefen=_stimmen,
        beschreibung=f"Liest die Gute-Nacht-Geschichten vor. {_LIMIT}",
    ),
)
