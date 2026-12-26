"""Wer kennt wen besser?

Zehn Fragen, für beide dieselbe. Jeder beantwortet sie für sich selbst und
tippt, was der andere geantwortet hat. Sind beide fertig, wird aufgedeckt:
Ein richtiger Tipp ist ein Punkt. Wer am Ende mehr Punkte hat, kennt den
anderen besser.

Die Fragen stehen unten in ``FRAGEN`` - harmlos, eher zum Lachen als zum
Streiten. Jede Partie zieht zehn davon.
"""

from __future__ import annotations

import random
from collections.abc import Mapping
from typing import Any, ClassVar, Literal

from pydantic import BaseModel, Field, TypeAdapter

from . import Ergebnis, Regelverstoss, Spiel, lies_zug

RUNDEN = 10

FRAGEN: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("Berge oder Meer?", ("Berge", "Meer")),
    ("Frühaufsteher oder Langschläfer?", ("Frühaufsteher", "Langschläfer")),
    ("Süß oder salzig?", ("Süß", "Salzig")),
    (
        "Was wäre die liebste Superkraft?",
        ("Fliegen", "Unsichtbar sein", "Gedanken lesen", "Zeit anhalten"),
    ),
    ("Kaffee oder Tee?", ("Kaffee", "Tee", "Keins von beiden")),
    (
        "Wie sieht der perfekte Sonntag aus?",
        (
            "Ausschlafen und Sofa",
            "Raus in die Natur",
            "Freunde treffen",
            "Etwas Neues ausprobieren",
        ),
    ),
    ("Welches Haustier wäre es?", ("Hund", "Katze", "Fische", "Gar keins")),
    ("Pizza oder Pasta?", ("Pizza", "Pasta")),
    ("Wohin ginge die Traumreise?", ("Japan", "Island", "Karibik", "Kanada")),
    ("Wie wird ein Film am liebsten geschaut?", ("Kino", "Sofa", "Laptop im Bett")),
    (
        "Welches Wetter ist das schönste?",
        ("Sonne satt", "Gewitter", "Schnee", "Nieselregen mit Decke"),
    ),
    (
        "Was wird beim Streit eher getan?",
        ("Sofort reden", "Erst mal Ruhe brauchen", "Witz machen", "Schmollen"),
    ),
    (
        "Was wird im Restaurant meistens bestellt?",
        ("Immer dasselbe", "Immer was Neues", "Das, was der andere nimmt"),
    ),
    ("Welche Jahreszeit ist die liebste?", ("Frühling", "Sommer", "Herbst", "Winter")),
    ("Stadt oder Land?", ("Stadt", "Land")),
    ("Was wäre der liebste Nachtisch?", ("Eis", "Kuchen", "Schokolade", "Obst")),
    ("Wie wird der Urlaub geplant?", ("Alles durchgeplant", "Grob geplant", "Spontan")),
    ("Wer ist morgens schneller im Bad?", ("Ich", "Du", "Gleich schnell")),
    ("Wovor gibt es am ehesten Angst?", ("Spinnen", "Höhe", "Dunkelheit", "Vor nichts")),
    ("Welche Musik läuft beim Autofahren?", ("Radio", "Eigene Playlist", "Podcast", "Stille")),
    ("Was wäre das Lieblingsfrühstück?", ("Brötchen", "Müsli", "Rührei", "Nur Kaffee")),
    ("Wie viele Wecker-Schlummer sind normal?", ("Keine", "Einer", "Zwei bis drei", "Mehr")),
    (
        "Was ist die liebste Art, Sport zu machen?",
        ("Laufen", "Fitnessstudio", "Mannschaftssport", "Sport? Nein danke"),
    ),
    (
        "Welches Spiel würde am liebsten gespielt?",
        ("Brettspiel", "Kartenspiel", "Videospiel", "Rätsel"),
    ),
    (
        "Was wird zuerst gekauft bei einem Lottogewinn?",
        ("Haus", "Reise", "Auto", "Gar nichts - sparen"),
    ),
    ("Bücher: lieber gedruckt oder digital?", ("Gedruckt", "E-Book", "Hörbuch", "Gar nicht")),
    (
        "Wie wird Geburtstag am liebsten gefeiert?",
        ("Große Party", "Kleine Runde", "Zu zweit", "Gar nicht"),
    ),
    ("Was wäre das Traumhaus?", ("Altbauwohnung", "Haus am See", "Hütte im Wald", "Penthouse")),
    ("Welche Pizzabelag-Frage ist klar?", ("Ananas ja", "Ananas nein", "Egal")),
    ("Wie oft wird im Supermarkt etwas vergessen?", ("Nie", "Manchmal", "Fast immer")),
    ("Wer würde in einer Zombie-Apokalypse länger überleben?", ("Ich", "Du", "Keiner von uns")),
    ("Was wäre der liebste Fernsehabend?", ("Krimi", "Komödie", "Doku", "Serie durchschauen")),
    (
        "Wie wird ein freier Tag am liebsten begonnen?",
        ("Sport", "Langes Frühstück", "Liegen bleiben", "Sofort los"),
    ),
    ("Welches Gemüse geht gar nicht?", ("Rosenkohl", "Paprika", "Pilze", "Alles geht")),
    (
        "Was wäre der Traumberuf als Kind gewesen?",
        ("Tierärztin oder Tierarzt", "Astronaut", "Polizei", "Etwas ganz anderes"),
    ),
    ("Wohin geht es am liebsten am Wochenende?", ("Markt", "Museum", "Wald", "Nirgends")),
    ("Wie viel Ordnung muss sein?", ("Alles an seinem Platz", "Ordentliches Chaos", "Chaos")),
    ("Wer schläft schneller ein?", ("Ich", "Du", "Kommt drauf an")),
    ("Welches Tier wäre das eigene Wappentier?", ("Löwe", "Eule", "Faultier", "Fuchs")),
    ("Was ist schlimmer?", ("Zu warm", "Zu kalt")),
    ("Welche Pommes-Soße?", ("Ketchup", "Mayo", "Beides", "Gar keine")),
    ("Wie wird ein Geschenk ausgesucht?", ("Lange vorher", "Auf den letzten Drücker", "Gutschein")),
    ("Was wäre am Strand dabei?", ("Buch", "Volleyball", "Musik", "Einfach nur schlafen")),
    ("Wie wird Kaffee getrunken?", ("Schwarz", "Mit Milch", "Mit Milch und Zucker", "Gar nicht")),
    (
        "Was würde zuerst gerettet, wenn es brennt?",
        ("Handy", "Fotos", "Haustier", "Lieblingspulli"),
    ),
    (
        "Welches Zeitalter wäre spannender?",
        ("Ritter", "Wilder Westen", "Zwanziger Jahre", "Zukunft"),
    ),
    (
        "Wie viele Tabs sind im Browser offen?",
        ("Unter fünf", "Fünf bis zwanzig", "Mehr als zwanzig"),
    ),
    (
        "Was wäre der liebste Eisgeschmack?",
        ("Schokolade", "Vanille", "Erdbeere", "Etwas Ausgefallenes"),
    ),
    ("Wer würde bei einer Quizshow weiter kommen?", ("Ich", "Du", "Gleich weit")),
    ("Welche Fortbewegung ist die liebste?", ("Fahrrad", "Auto", "Zug", "Zu Fuß")),
)


class KennenZustand(BaseModel):
    #: Die Nummern der Fragen dieser Partie, in Reihenfolge.
    fragen: list[int]
    runde: int = 0
    phase: Literal["fragen", "aufgedeckt"] = "fragen"
    #: Je Platz [eigene Antwort, Tipp für den Partner] der laufenden Runde.
    antworten: list[list[int] | None] = [None, None]
    #: Je Platz die richtigen Tipps.
    punkte: list[int] = [0, 0]
    beginner: int


class AntwortZug(BaseModel):
    art: Literal["antworten"]
    selbst: int = Field(ge=0)
    tipp: int = Field(ge=0)


class WeiterZug(BaseModel):
    art: Literal["weiter"]


_ZUG: TypeAdapter[AntwortZug | WeiterZug] = TypeAdapter(AntwortZug | WeiterZug)


class KennenSicht(BaseModel):
    spiel: Literal["kennen"] = "kennen"
    runde: int
    runden: int = RUNDEN
    frage: str
    optionen: list[str]
    phase: Literal["fragen", "aufgedeckt"]
    beantwortet: list[bool]
    #: Je Platz [eigene Antwort, Tipp] - die eigene sofort, beide nach dem Aufdecken.
    antworten: list[list[int] | None]
    punkte: list[int]
    #: Je Platz, wessen Antwort er tippt.
    partner: list[int]


def _vorbei(z: KennenZustand) -> bool:
    return z.runde == RUNDEN - 1 and z.phase == "aufgedeckt"


class Kennen(Spiel[KennenZustand]):
    kennung: ClassVar[str] = "kennen"
    titel: ClassVar[str] = "Wer kennt wen besser?"
    familie = "raten"
    beschreibung: ClassVar[str] = "Zehn Fragen: für sich antworten, den anderen tippen."
    ziel: ClassVar[str] = "Öfter richtig tippen, was der andere antwortet."
    ablauf: ClassVar[tuple[str, ...]] = (
        "Beide bekommen dieselbe Frage. Beantworte sie für dich - ehrlich!",
        "Dann tippst du, was der andere geantwortet hat.",
        "Sind beide fertig, wird aufgedeckt. Jeder richtige Tipp ist ein Punkt.",
        "Nach zehn Fragen gewinnt, wer mehr Punkte hat.",
    )
    zustand_typ: ClassVar[type[BaseModel]] = KennenZustand
    #: Zu zweit - oder zu viert: zwei Paare, 1 und 3 gegen 2 und 4.
    plaetze: ClassVar[int] = 2

    def _partner(self, sitz: int) -> int:
        return (sitz + 1) % 4 + 1 if self.plaetze == 4 else 3 - sitz

    def neu(self, beginner: int, zufall: random.Random) -> KennenZustand:
        n = self.plaetze
        return KennenZustand(
            fragen=zufall.sample(range(len(FRAGEN)), RUNDEN),
            beginner=beginner,
            antworten=[None] * n,
            punkte=[0] * n,
        )

    def ergebnis(self, zustand: KennenZustand) -> Ergebnis | None:
        if not _vorbei(zustand):
            return None
        p = zustand.punkte
        a, b = (p[0] + p[2], p[1] + p[3]) if self.plaetze == 4 else (p[0], p[1])
        grund = f"{max(a, b)} zu {min(a, b)} richtige Tipps"
        if a == b:
            return Ergebnis(gewinner=None, grund=grund)
        return Ergebnis(gewinner=1 if a > b else 2, grund=grund)

    def am_zug(self, zustand: KennenZustand) -> frozenset[int]:
        if _vorbei(zustand):
            return frozenset()
        alle = range(1, self.plaetze + 1)
        if zustand.phase == "aufgedeckt":
            return frozenset(alle)
        return frozenset(s for s in alle if zustand.antworten[s - 1] is None)

    def ziehen(
        self, zustand: KennenZustand, sitz: int, zug: Mapping[str, Any], zufall: random.Random
    ) -> KennenZustand:
        gelesen = lies_zug(_ZUG, zug)
        if _vorbei(zustand):
            raise Regelverstoss("Die Partie ist vorbei.")
        z = zustand.model_copy(deep=True)
        if isinstance(gelesen, WeiterZug):
            if z.phase != "aufgedeckt":
                raise Regelverstoss("Erst antworten beide.")
            z.runde += 1
            z.phase = "fragen"
            z.antworten = [None] * self.plaetze
            return z
        if z.phase != "fragen":
            raise Regelverstoss("Diese Frage ist schon aufgedeckt.")
        if z.antworten[sitz - 1] is not None:
            raise Regelverstoss("Du hast schon geantwortet.")
        optionen = FRAGEN[z.fragen[z.runde]][1]
        if gelesen.selbst >= len(optionen) or gelesen.tipp >= len(optionen):
            raise Regelverstoss("Diese Antwort gibt es nicht.")
        z.antworten[sitz - 1] = [gelesen.selbst, gelesen.tipp]
        if all(a is not None for a in z.antworten):
            z.phase = "aufgedeckt"
            for s, a in enumerate(z.antworten, 1):
                partner = z.antworten[self._partner(s) - 1]
                assert a is not None and partner is not None
                z.punkte[s - 1] += a[1] == partner[0]
        return z

    def sicht(self, zustand: KennenZustand, sitz: int | None) -> KennenSicht:
        frage, optionen = FRAGEN[zustand.fragen[zustand.runde]]
        offen = zustand.phase == "aufgedeckt"
        return KennenSicht(
            runde=zustand.runde + 1,
            frage=frage,
            optionen=list(optionen),
            phase=zustand.phase,
            beantwortet=[a is not None for a in zustand.antworten],
            antworten=[
                a if offen or s == sitz else None for s, a in enumerate(zustand.antworten, 1)
            ],
            punkte=zustand.punkte,
            partner=[self._partner(s) for s in range(1, self.plaetze + 1)],
        )


class KennenPaare(Kennen):
    kennung: ClassVar[str] = "kennenpaare"
    titel: ClassVar[str] = "Wer kennt wen besser? Paar gegen Paar"
    modus = "teams"
    plaetze: ClassVar[int] = 4
    beschreibung: ClassVar[str] = "Zwei Paare: Welches kennt sich besser?"
    ziel: ClassVar[str] = "Als Paar öfter richtig tippen als das andere Paar."
    ablauf: ClassVar[tuple[str, ...]] = (
        "Zwei Paare: Platz 1 und 3 gegen Platz 2 und 4.",
        "Alle bekommen dieselbe Frage. Beantworte sie für dich - ehrlich!",
        "Dann tippst du, was dein Partner geantwortet hat.",
        "Sind alle fertig, wird aufgedeckt. Jeder richtige Tipp ist ein Punkt fürs Paar.",
        "Nach zehn Fragen gewinnt das Paar mit mehr Punkten.",
    )


KENNEN = Kennen()
PAARE = KennenPaare()
