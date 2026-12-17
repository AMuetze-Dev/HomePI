"""Der Gemini-Schluessel fuer "Schlüssel & Dienste" in der Verwaltung.

Ein eigener Eintrag, weil jedes Artefakt nur Werte mit seinem Namen anmelden
darf. Bleibt er leer, gilt der Schluessel der Gute-Nacht-Geschichten - es ist
derselbe Schluessel aus Google AI Studio.
"""

from __future__ import annotations

from collections.abc import Mapping

from homepi_core import Einstellwert, Fremddienst

from . import ki

SCHLUESSEL = "VORKOCHEN_GEMINI_SCHLUESSEL"
#: Der der Geschichten, falls hier keiner steht.
ERSATZ = "KINDERZIMMER_GEMINI_SCHLUESSEL"


async def _pruefe(werte: Mapping[str, str]) -> str:
    async with ki.Dienste(werte.get(SCHLUESSEL, "").strip()) as dienste:
        return await dienste.pruefe()


FREMDDIENSTE = (
    Fremddienst(
        id="gemini",
        titel="Gemini",
        werte=(
            Einstellwert(
                SCHLUESSEL,
                "API-Schlüssel",
                "Leer lassen: Dann gilt der Schlüssel der Gute-Nacht-Geschichten. Ein eigener "
                "kommt von aistudio.google.com unter „Get API key“, ohne Abrechnung.",
            ),
        ),
        pruefen=_pruefe,
        beschreibung="Erfindet neue Rezepte zum Probieren. Geplant und gerechnet wird ohne KI.",
    ),
)
