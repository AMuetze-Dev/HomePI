"""Der Kochablauf: alle Schritte der Woche auf einer Zeitachse. Rein.

Jeder Schritt braucht einen Koch fuer seine aktiven Minuten und ein Geraet fuer
aktive und passive zusammen. Waehrend der Ofen 35 Minuten von selbst arbeitet,
ist der Koch frei fuer den naechsten Schritt - darin steckt die ganze
Zeitersparnis.

Verteilt wird gierig: Zu jedem Zeitpunkt beginnt, was bereit ist und Koch und
Geraet findet; der laengste Rest zuerst, weil er sonst am Ende allein laeuft.
Das ist nicht beweisbar optimal, aber vorhersehbar - und gleiche Eingabe gibt
gleichen Ablauf.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, field

from .dienst import Geraet, Schritt


@dataclass(frozen=True, slots=True)
class Kueche:
    herdplatten: int = 4
    #: Gleichzeitig im Ofen, sofern dieselbe Temperatur.
    bleche: int = 2
    koeche: int = 1


#: Von diesen gibt es eines. Herd und Ofen stehen in ``Kueche``, die Hand
#: braucht kein Geraet.
EINZELN: frozenset[Geraet] = frozenset(
    {"schnellkochtopf", "airfryer", "mixer", "mikrowelle", "wasserkocher"}
)


@dataclass(frozen=True, slots=True)
class Aufgabe:
    """Ein Rezept mit seinen Schritten, die nacheinander kommen."""

    rezept: str
    name: str
    schritte: list[Schritt]


@dataclass(frozen=True, slots=True)
class GeplanterSchritt:
    nummer: int
    rezept: str
    name: str
    text: str
    geraet: Geraet
    temperatur: int | None
    start: int
    aktiv_min: int
    passiv_min: int
    #: Fuer die Wartezeit, in der der Koch etwas anderes macht.
    timer_min: int | None

    @property
    def ende(self) -> int:
        return self.start + self.aktiv_min + self.passiv_min


@dataclass(frozen=True, slots=True)
class Ablauf:
    schritte: list[GeplanterSchritt] = field(default_factory=list)
    dauer: int = 0


@dataclass(slots=True)
class _Belegung:
    geraet: Geraet
    temperatur: int | None
    ende: int


def _rest(aufgabe: Aufgabe, ab: int) -> int:
    return sum(s.aktiv_min + s.passiv_min for s in aufgabe.schritte[ab:])


def _passt(schritt: Schritt, zeit: int, belegt: list[_Belegung], kueche: Kueche) -> bool:
    laufend = [b for b in belegt if b.geraet == schritt.geraet and b.ende > zeit]
    if schritt.geraet == "hand":
        return True
    if schritt.geraet == "herd":
        return len(laufend) < kueche.herdplatten
    if schritt.geraet == "ofen":
        return len(laufend) < kueche.bleche and all(
            b.temperatur == schritt.temperatur for b in laufend
        )
    return not laufend


def plane(aufgaben: Sequence[Aufgabe], kueche: Kueche) -> Ablauf:
    naechster = [0] * len(aufgaben)
    bereit_ab = [0] * len(aufgaben)
    koch_frei = [0] * max(kueche.koeche, 1)
    belegt: list[_Belegung] = []
    roh: list[tuple[int, int, str, str, Schritt]] = []
    zeit = 0
    while any(naechster[i] < len(a.schritte) for i, a in enumerate(aufgaben)):
        offen = [
            i
            for i, a in enumerate(aufgaben)
            if naechster[i] < len(a.schritte) and bereit_ab[i] <= zeit
        ]
        offen.sort(key=lambda i: (-_rest(aufgaben[i], naechster[i]), i))
        for i in offen:
            schritt = aufgaben[i].schritte[naechster[i]]
            koch = min(range(len(koch_frei)), key=lambda k: koch_frei[k])
            if schritt.aktiv_min > 0 and koch_frei[koch] > zeit:
                continue
            if not _passt(schritt, zeit, belegt, kueche):
                continue
            if schritt.aktiv_min > 0:
                koch_frei[koch] = zeit + schritt.aktiv_min
            ende = zeit + schritt.aktiv_min + schritt.passiv_min
            belegt.append(_Belegung(schritt.geraet, schritt.temperatur, ende))
            bereit_ab[i] = ende
            naechster[i] += 1
            roh.append((zeit, len(roh), aufgaben[i].rezept, aufgaben[i].name, schritt))
        kuenftig = [t for t in (*bereit_ab, *koch_frei, *(b.ende for b in belegt)) if t > zeit]
        if not kuenftig:
            break
        zeit = min(kuenftig)

    roh.sort(key=lambda r: (r[0], r[1]))
    schritte = [
        GeplanterSchritt(
            nummer=n,
            rezept=rezept,
            name=name,
            text=s.text,
            geraet=s.geraet,
            temperatur=s.temperatur,
            start=start,
            aktiv_min=s.aktiv_min,
            passiv_min=s.passiv_min,
            timer_min=s.passiv_min or None,
        )
        for n, (start, _, rezept, name, s) in enumerate(roh, start=1)
    ]
    return Ablauf(schritte=schritte, dauer=max((s.ende for s in schritte), default=0))


def uhr(minuten: int) -> str:
    """Seit Beginn: 65 -> 1:05."""
    return f"{minuten // 60}:{minuten % 60:02d}"
