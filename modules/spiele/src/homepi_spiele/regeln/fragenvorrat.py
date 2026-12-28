"""Fragen für das Quiz des Tages, wenn Gemini keine geliefert hat.

Ohne Schlüssel, bei leerem Kontingent oder bevor der erste Monat erzeugt
ist, mischt das Spiel aus diesen hier - mit dem Datum, also für beide
gleich. Bei Auswahl steht die richtige Antwort zuerst, beim Sortieren ist
die Reihenfolge die richtige; gemischt wird beim Stellen.
"""

from __future__ import annotations

from typing import Any


def _a(kategorie: str, frage: str, *optionen: str) -> dict[str, Any]:
    return {
        "typ": "auswahl",
        "kategorie": kategorie,
        "frage": frage,
        "optionen": list(optionen),
        "richtig": 0,
    }


def _s(
    kategorie: str, frage: str, loesung: float, minimum: float, maximum: float, einheit: str = ""
) -> dict[str, Any]:
    return {
        "typ": "schaetzung",
        "kategorie": kategorie,
        "frage": frage,
        "loesung": loesung,
        "minimum": minimum,
        "maximum": maximum,
        "einheit": einheit,
    }


def _o(kategorie: str, frage: str, *elemente: str) -> dict[str, Any]:
    return {"typ": "sortieren", "kategorie": kategorie, "frage": frage, "elemente": list(elemente)}


def _z(kategorie: str, frage: str, *paare: tuple[str, str]) -> dict[str, Any]:
    return {
        "typ": "zuordnen",
        "kategorie": kategorie,
        "frage": frage,
        "paare": [{"links": a, "rechts": b} for a, b in paare],
    }


AUSWAHL = (
    _a("Weltall", "Welcher Planet ist der Sonne am nächsten?", "Merkur", "Venus", "Mars", "Erde"),
    _a("Tiere", "Wie viele Beine hat eine Spinne?", "Acht", "Sechs", "Zehn", "Zwölf"),
    _a(
        "Körper",
        "Welches ist das größte Organ des Menschen?",
        "Die Haut",
        "Die Leber",
        "Das Gehirn",
        "Die Lunge",
    ),
    _a(
        "Deutschland",
        "In welcher Stadt steht das Brandenburger Tor?",
        "Berlin",
        "Potsdam",
        "München",
        "Hamburg",
    ),
    _a(
        "Tiere",
        "Welches ist das größte Tier der Erde?",
        "Der Blauwal",
        "Der Afrikanische Elefant",
        "Der Pottwal",
        "Die Giraffe",
    ),
    _a(
        "Natur",
        "Welches Gas nehmen Pflanzen auf, um daraus Zucker zu bilden?",
        "Kohlendioxid",
        "Sauerstoff",
        "Stickstoff",
        "Helium",
    ),
    _a(
        "Erdkunde",
        "Wie heißt die Hauptstadt von Australien?",
        "Canberra",
        "Sydney",
        "Melbourne",
        "Perth",
    ),
    _a(
        "Erdkunde",
        "Welcher Ozean ist der größte?",
        "Der Pazifik",
        "Der Atlantik",
        "Der Indische Ozean",
        "Das Nordpolarmeer",
    ),
    _a(
        "Kunst",
        "Wer malte die Mona Lisa?",
        "Leonardo da Vinci",
        "Michelangelo",
        "Raffael",
        "Rembrandt",
    ),
    _a(
        "Chemie",
        "Welches Metall ist bei Zimmertemperatur flüssig?",
        "Quecksilber",
        "Blei",
        "Zinn",
        "Aluminium",
    ),
    _a(
        "Sport",
        "Wie viele Spieler einer Fußballmannschaft stehen gleichzeitig auf dem Feld?",
        "Elf",
        "Zehn",
        "Neun",
        "Zwölf",
    ),
    _a(
        "Erdkunde",
        "Welcher Fluss fließt durch Dresden?",
        "Die Elbe",
        "Der Rhein",
        "Die Donau",
        "Die Oder",
    ),
)

SCHAETZUNG = (
    _s("Deutschland", "Wie hoch ist die Zugspitze?", 2962, 1000, 5000, "m"),
    _s("Körper", "Wie viele Knochen hat ein erwachsener Mensch?", 206, 50, 400),
    _s("Geschichte", "In welchem Jahr fiel die Berliner Mauer?", 1989, 1950, 2010),
    _s("Musik", "Wie viele Tasten hat ein gewöhnliches Klavier?", 88, 40, 150),
    _s("Physik", "Wie schnell ist der Schall in Luft, ungefähr?", 343, 100, 1000, "m/s"),
    _s("Deutschland", "Wie viele Länder grenzen an Deutschland?", 9, 3, 15),
    _s("Sport", "Wie lang ist ein Marathon, ungefähr?", 42, 10, 100, "km"),
    _s("Körper", "Wie viele Zähne hat ein Erwachsener mit Weisheitszähnen?", 32, 10, 50),
    _s("Bauwerke", "Wie hoch ist der Eiffelturm mit Antennen, ungefähr?", 330, 100, 600, "m"),
    _s("Weltall", "Wie viele Planeten hat unser Sonnensystem?", 8, 3, 15),
)

ORDNEN = (
    _o("Tiere", "Sortiere von klein nach groß.", "Maus", "Katze", "Pferd", "Elefant"),
    _o(
        "Weltall",
        "Sortiere nach dem Abstand zur Sonne - der nächste zuerst.",
        "Merkur",
        "Venus",
        "Erde",
        "Mars",
    ),
    _o(
        "Geschichte",
        "Sortiere von früh nach spät.",
        "Erste Mondlandung",
        "Fall der Berliner Mauer",
        "Euro als Bargeld",
        "Erstes Smartphone mit App-Laden",
    ),
    _o(
        "Deutschland",
        "Sortiere nach Einwohnern - die meisten zuerst.",
        "Berlin",
        "Hamburg",
        "München",
        "Köln",
    ),
    _o("Alltag", "Sortiere von kurz nach lang.", "Sekunde", "Minute", "Stunde", "Tag", "Woche"),
    _z(
        "Erdkunde",
        "Welche Hauptstadt gehört zu welchem Land?",
        ("Frankreich", "Paris"),
        ("Spanien", "Madrid"),
        ("Polen", "Warschau"),
        ("Schweden", "Stockholm"),
    ),
    _z(
        "Tiere",
        "Wie heißt das Junge?",
        ("Pferd", "Fohlen"),
        ("Kuh", "Kalb"),
        ("Schaf", "Lamm"),
        ("Hund", "Welpe"),
    ),
    _z(
        "Kunst",
        "Was kommt beim Mischen heraus?",
        ("Blau und Gelb", "Grün"),
        ("Rot und Gelb", "Orange"),
        ("Rot und Blau", "Lila"),
        ("Schwarz und Weiß", "Grau"),
    ),
    _z(
        "Bauwerke",
        "In welcher Stadt steht es?",
        ("Eiffelturm", "Paris"),
        ("Kolosseum", "Rom"),
        ("Big Ben", "London"),
        ("Freiheitsstatue", "New York"),
    ),
)
