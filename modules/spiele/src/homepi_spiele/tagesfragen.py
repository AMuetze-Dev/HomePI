"""Fragen auf Vorrat fuer das Quiz des Tages - was fehlt, was Gemini
bekommt und was von der Antwort uebrig bleibt. Rein: kein Netz, keine DB.

Nachgelegt wird, wenn weniger als ``KNAPP`` Tage im Voraus da sind - dann
gleich bis ``VORRAT_TAGE``. So fragt das Modul etwa einmal im Monat, mit
wenigen Anfragen (je ``JE_ANFRAGE`` Tage), weit unter dem Gratis-Kontingent.
"""

from __future__ import annotations

import datetime as dt
from collections.abc import Collection, Sequence
from typing import Any, Literal

from pydantic import BaseModel

from .regeln.tagesquiz import ANZAHL, AuswahlFrage, Frage, SchaetzFrage, lies_fragen

VORRAT_TAGE = 35
KNAPP = 7
JE_ANFRAGE = 10

ROLLE = (
    "Du schreibst Quizfragen auf Deutsch fuer ein Paar, das jeden Tag gegeneinander "
    "spielt. Allgemeinwissen, mittelschwer, unterhaltsam - nichts, was man nur als "
    "Fachmann weiss. Du nimmst nur Tatsachen, die sicher und dauerhaft stimmen: keine "
    "Rekorde, die bald fallen, keine Zahlen, die sich jedes Jahr aendern, nichts "
    "Umstrittenes, nichts Politisches, nichts Grausames."
)


class KiPaar(BaseModel):
    links: str
    rechts: str


class KiFrage(BaseModel):
    """Flach, damit jedes Modell das Schema versteht; geprueft wird danach."""

    typ: Literal["auswahl", "schaetzung", "sortieren", "zuordnen"]
    kategorie: str
    frage: str
    optionen: list[str] = []
    richtig: int = 0
    loesung: float = 0
    minimum: float = 0
    maximum: float = 0
    einheit: str = ""
    elemente: list[str] = []
    paare: list[KiPaar] = []


class KiTag(BaseModel):
    fragen: list[KiFrage]


class KiAntwort(BaseModel):
    tage: list[KiTag]


def fehlende_tage(heute: dt.date, vorhanden: Collection[dt.date]) -> list[dt.date]:
    """Die Tage ohne Fragen bis ``VORRAT_TAGE`` - aber nur, wenn es knapp wird.

    Eine Luecke mittendrin (ein Tag war unbrauchbar) wird immer gefuellt.
    """
    alle = [heute + dt.timedelta(days=i) for i in range(VORRAT_TAGE)]
    fehlend = [t for t in alle if t not in vorhanden]
    if not fehlend:
        return []
    erster = fehlend[0]
    if (erster - heute).days >= KNAPP:
        # Genug im Voraus. Nur Luecken vor dem Ende des Vorrats fuellen.
        letzter = max(vorhanden)
        return [t for t in fehlend if t < letzter]
    return fehlend


def auftrag(tage: int, schon_gestellt: Sequence[str]) -> str:
    vermeiden = "\n".join(f"- {f}" for f in schon_gestellt if f.strip())
    return f"""Schreibe Fragen fuer {tage} Tage, je Tag genau {ANZAHL} Fragen in dieser Reihenfolge:

1. typ "auswahl": vier kurze Antworten in "optionen", genau eine richtig; "richtig" ist
   ihre Stelle (0 bis 3). Die falschen sind plausibel, aber eindeutig falsch.
2. typ "schaetzung": eine Zahl als "loesung", gut belegt und rund genug zum Schaetzen,
   dazu "einheit" (oder leer) und einen Bereich "minimum" bis "maximum" fuer den
   Schieberegler. Die Loesung liegt darin, aber nicht genau in der Mitte.
3. abwechselnd typ "sortieren" - drei bis fuenf "elemente" in der RICHTIGEN Reihenfolge,
   die Frage nennt die Regel ("Sortiere von alt nach neu") - oder typ "zuordnen" -
   vier "paare" aus "links" und "rechts", jede Seite ohne Doppelte.

Jede Frage hat eine "kategorie" mit einem Wort (Erdkunde, Natur, Geschichte, Technik,
Sport, Kunst, Musik, Film, Essen, Sprache, Weltall, Tiere, Koerper, Alltag ...).
Wechsle die Kategorien von Tag zu Tag. Fragen hoechstens 200 Zeichen, Antworten
hoechstens 80. Schreibe mit Umlauten.

Diese Fragen gab es schon - nichts davon wiederholen, auch nicht umformuliert:
{vermeiden or "- (noch keine)"}
"""


def _gut(frage: Frage) -> bool:
    if isinstance(frage, AuswahlFrage):
        return len(frage.optionen) == 4
    if isinstance(frage, SchaetzFrage):
        mitte = (frage.minimum + frage.maximum) / 2
        return frage.loesung != mitte
    return True


def verteile(antwort: KiAntwort, tage: Sequence[dt.date]) -> dict[dt.date, list[dict[str, Any]]]:
    """Je Tag die Fragen - nur Tage, an denen alle drei taugen."""
    ergebnis: dict[dt.date, list[dict[str, Any]]] = {}
    for datum, tag in zip(tage, antwort.tage, strict=False):
        gelesen = [f for f in lies_fragen([f.model_dump() for f in tag.fragen]) if _gut(f)]
        if len(gelesen) >= ANZAHL:
            ergebnis[datum] = [f.model_dump(mode="json") for f in gelesen[:ANZAHL]]
    return ergebnis
