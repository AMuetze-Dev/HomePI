"""Der Gemini-Schluessel der Geschichten fuer "Schlüssel & Dienste" in der Verwaltung."""

from __future__ import annotations

from collections.abc import Mapping

from homepi_core import Einstellwert, Fremddienst

from . import dienst, ki


async def _pruefe(werte: Mapping[str, str]) -> str:
    async with ki.Dienste(werte.get(dienst.SCHLUESSEL, "").strip()) as dienste:
        return await dienste.pruefe()


FREMDDIENSTE = (
    Fremddienst(
        id="gemini",
        titel="Gemini",
        werte=(
            Einstellwert(
                dienst.SCHLUESSEL,
                "API-Schlüssel",
                "Auf aistudio.google.com unter „Get API key“. Dort keine Abrechnung hinterlegen: "
                "Ohne sie gilt das Gratis-Kontingent, und es kann nichts kosten.",
            ),
        ),
        pruefen=_pruefe,
        beschreibung="Schreibt die Gute-Nacht-Geschichten, liest sie gegen und liest sie vor.",
    ),
)
