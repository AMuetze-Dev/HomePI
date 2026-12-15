"""Das Gateway mit nachgestellten KIs - zum Ausprobieren der Geschichten.

Ohne Schluessel, ohne Kosten, ohne Netz. Claude liefert immer denselben Text,
Gemini beanstandet die erste Fassung und lobt die zweite, und statt der
Google-Stimme kommt ein kurzer Satz vom Band.

    docker compose -f compose.dev.yml -f dev/geschichten-attrappe.yml up -d

Was man hier NICHT sieht: wie gut die echten Geschichten und Stimmen sind.
"""

from __future__ import annotations

import asyncio
import os
from collections.abc import Sequence
from pathlib import Path

import uvicorn
from homepi_kinderzimmer.geschichten import dienst, ki
from homepi_kinderzimmer.geschichten.schemas import Geschichtstext, Gutachten, Urteil

TON = Path(__file__).with_name("geschichten_attrappe.mp3").read_bytes()
#: So lange "denkt" jede KI - damit man die Zwischenstaende sieht.
DENKZEIT_S = 5

STROPHEN = [
    "Der Tag ist müde. Der Tag wird still.\nSchsch, macht das Meer, so wie es will.",
    "Ein kleiner Delfin schwimmt leise vorbei.\nPlitsch, macht das Wasser. Dann ist es frei.",
    "Er kommt nach oben. Er holt tief Luft.\nPfff, macht der Delfin im Abendduft.",
    "Die Mama ist da. Sie schwimmt ganz nah.\nSchsch, macht das Meer. Die Mama ist da.",
    "Der Mond geht auf. Das Wasser glänzt sacht.\nSchsch, macht das Meer. Nun ist es Nacht.",
    "Der Delfin wird müde. Er treibt ganz leicht.\nSchsch, macht das Meer, so warm und weich.",
    "Und du bist hier. Und du liegst warm.\nSchsch, macht die Nacht. Du liegst im Arm.",
]
GUT = Urteil(ok=True, anmerkung="Passt.")


class Attrappe:
    def __init__(self, _zugaenge: object) -> None:
        pass

    async def __aenter__(self) -> Attrappe:
        return self

    async def __aexit__(self, *_: object) -> None:
        return None

    async def schreibe(self, auftrag: str) -> Geschichtstext:
        await asyncio.sleep(DENKZEIT_S)
        erste = not auftrag.startswith("Überarbeite")
        strophen = STROPHEN if not erste else [*STROPHEN[:-1], "Huch! Was war das? Ein Schatten!"]
        return Geschichtstext(
            titel="Schsch, macht das Meer (nachgestellt)",
            text="\n\n".join(strophen),
            botschaft="Am Abend wird alles ruhig, und jemand ist da.",
            tatsachen=["Delfine kommen zum Atmen an die Oberfläche."],
        )

    async def lies_gegen(self, auftrag: str) -> Gutachten:
        await asyncio.sleep(DENKZEIT_S)
        schlecht = "Schatten" in auftrag
        return Gutachten(
            alter=Urteil(ok=True, anmerkung="Kurze Bilder mit Wiederholung, keine Handlung."),
            sprache=Urteil(ok=True, anmerkung="Kurze Sätze, gut vorzulesen."),
            geborgenheit=Urteil(ok=False, anmerkung="Der Schatten am Ende kann erschrecken.")
            if schlecht
            else GUT,
            fakten=Urteil(ok=True, anmerkung="Delfine atmen Luft, das stimmt."),
            wert=GUT,
            ausklang=Urteil(ok=False, anmerkung="Endet mit einem Schreck statt in Ruhe.")
            if schlecht
            else Urteil(ok=True, anmerkung="Wird zum Ende hin ruhiger."),
            aenderungen=["Die letzte Strophe durch eine ruhige ersetzen."] if schlecht else [],
            fazit="Nachgestelltes Urteil. Hier steht sonst, was Gemini den Eltern sagt.",
        )

    async def sprich(self, stuecke: Sequence[str], stimme: str) -> bytes:
        await asyncio.sleep(1)
        return TON


if __name__ == "__main__":
    for name in (dienst.CLAUDE, dienst.GEMINI, dienst.STIMMEN):
        os.environ[name] = "attrappe"
    ki.Dienste = Attrappe  # type: ignore[assignment,misc]
    uvicorn.run("homepi_gateway.main:app", host="0.0.0.0", port=8000)
