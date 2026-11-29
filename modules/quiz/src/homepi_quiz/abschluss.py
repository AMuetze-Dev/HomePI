"""Das Ende eines Quizabends: die persoenliche Bilanz am Handy und die
Reaktionen, die auf der Tafel kurz aufsteigen.

Rein wie ``dienst.py``: keine Datenbank, kein ``await``. Der Router holt die
Antworten und Buzzer-Urteile, hier wird nur gezaehlt.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, field
from typing import Literal

from homepi_core import ServiceError

# ------------------------------------------------------------------ Bilanz

Verlauf = Literal["richtig", "falsch", "offen"]


@dataclass(frozen=True)
class Gespielt:
    """Eine gespielte Frage aus Sicht eines Spielers."""

    kategorie: str
    #: Punkte, die er bei dieser Frage bekommen hat - Antwort und Buzzer.
    punkte: int
    #: None: nicht geantwortet oder nicht bewertet.
    richtig: bool | None


@dataclass(frozen=True)
class Bilanz:
    richtig: int
    gespielt: int
    #: Die laengste Folge richtiger Antworten am Stueck.
    serie: int
    beste_kategorie: str | None
    verlauf: list[Verlauf] = field(default_factory=list)


def urteil(*, antwort: tuple[bool | None, int | None] | None, buzzer: str | None) -> bool | None:
    """Richtig, falsch oder offen - aus Antwort (richtig, punkte) und Buzzer.

    Ein richtiger Buzzer zaehlt, auch wenn die eingetippte Antwort falsch war.
    Ohne ``richtig`` (Schaetzung, Handbewertung) entscheiden die Punkte.
    """
    if buzzer == "richtig":
        return True
    ergebnis: bool | None = None
    if antwort is not None:
        richtig, punkte = antwort
        if richtig is not None:
            ergebnis = richtig
        elif punkte is not None:
            ergebnis = punkte > 0
    if ergebnis is None and buzzer == "falsch":
        return False
    return ergebnis


def zusammenfassung(gespielt: Sequence[Gespielt]) -> Bilanz:
    verlauf: list[Verlauf] = [
        "offen" if g.richtig is None else ("richtig" if g.richtig else "falsch") for g in gespielt
    ]
    serie = laenge = 0
    for schritt in verlauf:
        laenge = laenge + 1 if schritt == "richtig" else 0
        serie = max(serie, laenge)
    return Bilanz(
        richtig=verlauf.count("richtig"),
        gespielt=len(gespielt),
        serie=serie,
        beste_kategorie=_beste_kategorie(gespielt),
        verlauf=verlauf,
    )


def _beste_kategorie(gespielt: Sequence[Gespielt]) -> str | None:
    """Wo der Anteil richtiger Antworten am hoechsten war.

    Gleichstand: mehr richtige, dann mehr Punkte, dann das Alphabet. Erst ab
    zwei Kategorien - und nur, wenn dort ueberhaupt etwas richtig war.
    """
    gruppen: dict[str, list[Gespielt]] = {}
    namen: dict[str, str] = {}
    for g in gespielt:
        name = g.kategorie.strip()
        if not name:
            continue
        schluessel = name.casefold()
        namen.setdefault(schluessel, name)
        gruppen.setdefault(schluessel, []).append(g)
    if len(gruppen) < 2:
        return None

    def wertung(schluessel: str) -> tuple[float, int, int]:
        liste = gruppen[schluessel]
        richtig = sum(1 for g in liste if g.richtig)
        return (richtig / len(liste), richtig, sum(g.punkte for g in liste))

    beste = max(sorted(gruppen, key=lambda s: namen[s].casefold()), key=wertung)
    return namen[beste] if wertung(beste)[1] > 0 else None


# ------------------------------------------------------------------ Reaktionen

#: Eine Handvoll, keine Tastatur: Applaus, Lachen, Staunen, Feuer, Kopfzerbrechen.
REAKTIONEN: tuple[str, ...] = (
    "\U0001f44f",  # Klatschen
    "\U0001f602",  # Lachen
    "\U0001f62e",  # Staunen
    "\U0001f525",  # Feuer
    "\U0001f914",  # Nachdenken
)
#: So lange wartet ein Spieler zwischen zwei Reaktionen.
REAKTION_PAUSE = 3.0


class ReaktionNichtMoeglich(ServiceError):
    status = 409
    title = "Reaktion nicht möglich"


class ReaktionZuSchnell(ServiceError):
    status = 429
    title = "Zu schnell"


def pruefe_reaktion(
    zeichen: str, *, an: bool, phase: str, letzte: float | None, jetzt: float
) -> None:
    """Darf diese Reaktion jetzt auf die Tafel? ``letzte``/``jetzt`` in Sekunden."""
    if zeichen not in REAKTIONEN:
        raise ReaktionNichtMoeglich("Diese Reaktion gibt es nicht.")
    if not an:
        raise ReaktionNichtMoeglich("Reaktionen sind in dieser Runde ausgeschaltet.")
    if phase == "offen":
        raise ReaktionNichtMoeglich("Solange eine Frage läuft, bleiben Reaktionen still.")
    if letzte is not None and jetzt - letzte < REAKTION_PAUSE:
        raise ReaktionZuSchnell("Kurz warten - eine Reaktion alle drei Sekunden.")
