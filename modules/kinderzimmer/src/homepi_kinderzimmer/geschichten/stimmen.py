"""Die eingebauten Stimmen von Gemini. Alle dreissig koennen Deutsch.

Quelle: https://ai.google.dev/gemini-api/docs/speech-generation,
gelesen am 15.12.2026.
"""

from __future__ import annotations

from typing import Literal

_WEIBLICH = [
    "Achernar",
    "Aoede",
    "Autonoe",
    "Callirrhoe",
    "Despina",
    "Erinome",
    "Gacrux",
    "Kore",
    "Laomedeia",
    "Leda",
    "Pulcherrima",
    "Sulafat",
    "Vindemiatrix",
    "Zephyr",
]
_MAENNLICH = [
    "Achird",
    "Algenib",
    "Algieba",
    "Alnilam",
    "Charon",
    "Enceladus",
    "Fenrir",
    "Iapetus",
    "Orus",
    "Puck",
    "Rasalgethi",
    "Sadachbia",
    "Sadaltager",
    "Schedar",
    "Umbriel",
    "Zubenelgenubi",
]

STIMMEN: dict[str, Literal["weiblich", "männlich"]] = {
    **dict.fromkeys(_WEIBLICH, "weiblich"),
    **dict.fromkeys(_MAENNLICH, "männlich"),
}
