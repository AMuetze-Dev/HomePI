"""Was alle Kartenspiele teilen: das Blatt, Farbe und Rang einer Karte.

Eine Karte ist eine Zeichenkette ``"<farbe>-<rang>"`` - ``"herz-A"``,
``"pik-10"``. So bleibt sie im JSON lesbar, und die Oberfläche braucht keine
Tabelle, um sie zu zeichnen. Ein Joker heißt ``"joker-1"`` (oder ``-2``, ``-3``),
damit zwei Joker zwei verschiedene Karten sind.

Ränge: ``2`` bis ``10``, ``B`` (Bube), ``D`` (Dame), ``K`` (König), ``A`` (Ass).
"""

from __future__ import annotations

import random

FARBEN = ("kreuz", "pik", "herz", "karo")
FARBNAME = {"kreuz": "Kreuz", "pik": "Pik", "herz": "Herz", "karo": "Karo"}
RANGNAME = {"B": "Bube", "D": "Dame", "K": "König", "A": "Ass"}
ALLE_RAENGE = ("2", "3", "4", "5", "6", "7", "8", "9", "10", "B", "D", "K", "A")


def farbe(karte: str) -> str:
    return karte.split("-", 1)[0]


def rang(karte: str) -> str:
    return karte.split("-", 1)[1]


def ist_joker(karte: str) -> bool:
    return farbe(karte) == "joker"


def name(karte: str) -> str:
    """So, wie die Karte in einer Meldung heißt: „Herz-Ass"."""
    if ist_joker(karte):
        return "Joker"
    r = rang(karte)
    return f"{FARBNAME[farbe(karte)]}-{RANGNAME.get(r, r)}"


def blatt(raenge: tuple[str, ...], zufall: random.Random, joker: int = 0) -> list[str]:
    """Ein gemischtes Blatt aus allen Farben dieser Ränge."""
    karten = [f"{f}-{r}" for f in FARBEN for r in raenge]
    karten += [f"joker-{i}" for i in range(1, joker + 1)]
    zufall.shuffle(karten)
    return karten


def nachmischen(stapel: list[str], ablage: list[str], zufall: random.Random) -> None:
    """Ist der Stapel leer, wird die Ablage bis auf die oberste Karte neu gemischt."""
    if stapel or len(ablage) < 2:
        return
    unten = ablage[:-1]
    del ablage[:-1]
    zufall.shuffle(unten)
    stapel.extend(unten)


def sortiert(hand: list[str], raenge: tuple[str, ...] = ALLE_RAENGE) -> list[str]:
    """Nach Farbe, dann Rang - damit die Hand nicht nach jedem Ziehen springt."""

    def schluessel(k: str) -> tuple[int, int]:
        if ist_joker(k):
            return (len(FARBEN), 0)
        return (FARBEN.index(farbe(k)), raenge.index(rang(k)))

    return sorted(hand, key=schluessel)
