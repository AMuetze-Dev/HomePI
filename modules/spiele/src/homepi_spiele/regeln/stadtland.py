"""Stadt, Land, Fluss - ein Buchstabe, sechs Spalten, wer ist schneller?

Die Tafel zeigt einen Buchstaben. Jeder schreibt auf seinem Handy zu jeder
Spalte ein Wort, das damit anfängt. Wer fertig ist, gibt ab - dann haben die
anderen noch zwanzig Sekunden. Danach wird gewertet:

- Ein Wort, das sonst keiner hat: 10 Punkte.
- Dasselbe Wort wie ein anderer: 5 Punkte.
- Als Einziger überhaupt etwas in der Spalte: 20 Punkte.
- Leer, falscher Buchstabe oder von den anderen gestrichen: 0.

Gestrichen wird von Hand: Jeder darf beim Werten ein Wort antippen, das
nicht gilt. Fünf Runden, die meisten Punkte gewinnen - zu viert zählt das
Team zusammen.
"""

from __future__ import annotations

import datetime as dt
import random
import unicodedata
from collections.abc import Mapping
from typing import Annotated, Any, ClassVar, Literal

from pydantic import BaseModel, Field, TypeAdapter, ValidationError

from . import Ergebnis, Regelverstoss, Spiel

KATEGORIEN = ("Stadt", "Land", "Fluss", "Name", "Tier", "Beruf")
#: Ohne C, J, Q, V, X, Y und Z - dazu fällt zu wenig ein.
BUCHSTABEN = "ABDEFGHIKLMNOPRSTUW"
RUNDEN = 5
#: So lange haben die anderen, wenn einer abgegeben hat.
NACHFRIST = dt.timedelta(seconds=20)
#: Erst danach darf man auswerten, ohne dass alle abgegeben haben - wer
#: zu spät kommt, weil seine Uhr nachgeht, verliert so nichts.
GNADE = dt.timedelta(seconds=8)
WORT_MAX = 40


def normal(wort: str) -> str:
    """Zum Vergleichen: ohne Groß/klein, Akzente und doppelte Leerzeichen."""
    ohne = unicodedata.normalize("NFKD", wort.casefold())
    ohne = "".join(c for c in ohne if not unicodedata.combining(c))
    return " ".join(ohne.split())


def passt(wort: str, buchstabe: str) -> bool:
    w = normal(wort)
    return bool(w) and w[0] == buchstabe.casefold()


class Runde(BaseModel):
    buchstabe: str
    #: Je Platz die abgegebenen Wörter - ``None``, solange nicht abgegeben.
    antworten: list[list[str] | None]
    #: Je Platz und Spalte: von Hand gestrichen.
    gestrichen: list[list[bool]]
    stopp_um: dt.datetime | None = None
    phase: Literal["schreiben", "werten"] = "schreiben"


class StadtZustand(BaseModel):
    runde: int = 1
    runden: int = RUNDEN
    buchstaben: list[str]
    aktuell: Runde
    #: Punkte aus den fertigen Runden, je Platz.
    punkte: list[int]
    fertig: bool = False


class AbgebenZug(BaseModel):
    art: Literal["abgeben"]
    antworten: list[Annotated[str, Field(max_length=WORT_MAX)]] = Field(
        min_length=len(KATEGORIEN), max_length=len(KATEGORIEN)
    )


class WertenZug(BaseModel):
    art: Literal["werten"]


class StreichenZug(BaseModel):
    art: Literal["streichen"]
    platz: int
    spalte: int = Field(ge=0, lt=len(KATEGORIEN))


class WeiterZug(BaseModel):
    art: Literal["weiter"]
    runde: int


_ZUG: TypeAdapter[AbgebenZug | WertenZug | StreichenZug | WeiterZug] = TypeAdapter(
    Annotated[AbgebenZug | WertenZug | StreichenZug | WeiterZug, Field(discriminator="art")]
)


class Zelle(BaseModel):
    wort: str
    punkte: int
    gestrichen: bool
    #: Fängt nicht mit dem Buchstaben an.
    falsch: bool


class StadtSicht(BaseModel):
    spiel: Literal["stadtland"] = "stadtland"
    plaetze: int
    kategorien: list[str]
    buchstabe: str
    runde: int
    runden: int
    phase: Literal["schreiben", "werten"]
    stopp_um: str | None
    abgegeben: list[bool]
    #: Was man selbst abgegeben hat.
    meine: list[str] | None
    #: Beim Werten: je Platz die Zeile mit Punkten. Vorher leer.
    tabelle: list[list[Zelle]]
    #: Punkte je Platz - aus den fertigen Runden plus dieser beim Werten.
    punkte: list[int]
    am_zug: list[int]


def werte(runde: Runde) -> list[list[Zelle]]:
    """Die Punkte dieser Runde, je Platz und Spalte."""
    zeilen = [a or [""] * len(KATEGORIEN) for a in runde.antworten]
    tabelle: list[list[Zelle]] = [[] for _ in zeilen]
    for spalte in range(len(KATEGORIEN)):
        gilt = [
            passt(z[spalte], runde.buchstabe) and not runde.gestrichen[p][spalte]
            for p, z in enumerate(zeilen)
        ]
        woerter = [normal(z[spalte]) for z in zeilen]
        gueltig = [w for w, g in zip(woerter, gilt, strict=True) if g]
        for p, z in enumerate(zeilen):
            if not gilt[p]:
                punkte = 0
            elif len(gueltig) == 1:
                punkte = 20
            elif gueltig.count(woerter[p]) > 1:
                punkte = 5
            else:
                punkte = 10
            tabelle[p].append(
                Zelle(
                    wort=z[spalte].strip(),
                    punkte=punkte,
                    gestrichen=runde.gestrichen[p][spalte],
                    falsch=bool(z[spalte].strip()) and not passt(z[spalte], runde.buchstabe),
                )
            )
    return tabelle


def _neue_runde(buchstabe: str, plaetze: int) -> Runde:
    return Runde(
        buchstabe=buchstabe,
        antworten=[None] * plaetze,
        gestrichen=[[False] * len(KATEGORIEN) for _ in range(plaetze)],
    )


class StadtLandFluss(Spiel[StadtZustand]):
    kennung: ClassVar[str] = "stadtland"
    titel: ClassVar[str] = "Stadt, Land, Fluss"
    familie = "raten"
    zeitgebunden: ClassVar[bool] = True
    plaetze: ClassVar[int] = 2
    beschreibung: ClassVar[str] = (
        "Ein Buchstabe, sechs Spalten - schreib schneller als die anderen."
    )
    ziel: ClassVar[str] = "Nach fünf Runden die meisten Punkte haben."
    ablauf: ClassVar[tuple[str, ...]] = (
        "Die Tafel zeigt einen Buchstaben. Schreib zu jeder Spalte ein Wort, das damit anfängt.",
        "Fertig? Abgeben - dann haben die anderen noch zwanzig Sekunden.",
        "Eigenes Wort 10 Punkte, dasselbe wie ein anderer 5, als Einziger in der Spalte 20.",
        "Beim Werten dürft ihr Wörter streichen, die nicht gelten.",
        "Nach fünf Runden gewinnt, wer die meisten Punkte hat.",
    )
    zustand_typ: ClassVar[type[BaseModel]] = StadtZustand

    def _team(self, sitz: int) -> int:
        return sitz if self.plaetze == 2 else (1 if sitz % 2 else 2)

    def neu(self, beginner: int, zufall: random.Random) -> StadtZustand:
        buchstaben = zufall.sample(BUCHSTABEN, RUNDEN)
        return StadtZustand(
            buchstaben=buchstaben,
            aktuell=_neue_runde(buchstaben[0], self.plaetze),
            punkte=[0] * self.plaetze,
        )

    def _summen(self, zustand: StadtZustand) -> list[int]:
        """Punkte je Platz, beim Werten mit dieser Runde."""
        summen = list(zustand.punkte)
        if zustand.aktuell.phase == "werten" and not zustand.fertig:
            for p, zeile in enumerate(werte(zustand.aktuell)):
                summen[p] += sum(z.punkte for z in zeile)
        return summen

    def ergebnis(self, zustand: StadtZustand) -> Ergebnis | None:
        if not zustand.fertig:
            return None
        teams = [0, 0]
        for p, punkte in enumerate(zustand.punkte, start=1):
            teams[self._team(p) - 1] += punkte
        a, b = teams
        if a == b:
            return Ergebnis(gewinner=None, grund=f"Beide {a} Punkte")
        return Ergebnis(gewinner=1 if a > b else 2, grund=f"{max(a, b)} zu {min(a, b)} Punkte")

    def am_zug(self, zustand: StadtZustand) -> frozenset[int]:
        if zustand.fertig:
            return frozenset()
        alle = range(1, self.plaetze + 1)
        if zustand.aktuell.phase == "werten":
            return frozenset(alle)
        return frozenset(p for p in alle if zustand.aktuell.antworten[p - 1] is None)

    def ziehen(
        self, zustand: StadtZustand, sitz: int, zug: Mapping[str, Any], zufall: random.Random
    ) -> StadtZustand:
        roh = zug.get("jetzt")
        if not isinstance(roh, str):
            raise Regelverstoss("Ohne Uhr geht es nicht.")
        jetzt = dt.datetime.fromisoformat(roh)
        try:
            befehl = _ZUG.validate_python({k: v for k, v in zug.items() if k != "jetzt"})
        except ValidationError as fehler:
            raise Regelverstoss("Diesen Zug gibt es in diesem Spiel nicht.") from fehler
        if zustand.fertig:
            raise Regelverstoss("Die Partie ist vorbei.")
        if not 1 <= sitz <= self.plaetze:
            raise Regelverstoss("Du spielst bei dieser Partie nicht mit.")
        z = zustand.model_copy(deep=True)
        r = z.aktuell
        match befehl:
            case AbgebenZug(antworten=antworten):
                if r.phase != "schreiben":
                    raise Regelverstoss("Die Runde wird schon gewertet.")
                if r.antworten[sitz - 1] is not None:
                    raise Regelverstoss("Du hast schon abgegeben.")
                r.antworten[sitz - 1] = [a.strip() for a in antworten]
                if r.stopp_um is None:
                    r.stopp_um = jetzt + NACHFRIST
                if all(a is not None for a in r.antworten):
                    r.phase = "werten"
            case WertenZug():
                if r.phase != "schreiben":
                    return zustand
                if r.stopp_um is None or jetzt < r.stopp_um + GNADE:
                    raise Regelverstoss("Die Zeit läuft noch.")
                r.phase = "werten"
            case StreichenZug(platz=platz, spalte=spalte):
                if r.phase != "werten":
                    raise Regelverstoss("Gestrichen wird beim Werten.")
                if not 1 <= platz <= self.plaetze:
                    raise Regelverstoss("Diesen Platz gibt es nicht.")
                r.gestrichen[platz - 1][spalte] = not r.gestrichen[platz - 1][spalte]
            case WeiterZug(runde=nummer):
                if nummer != z.runde or r.phase != "werten":
                    return zustand  # Ein anderer war schneller.
                z.punkte = self._summen(z)
                if z.runde >= z.runden:
                    z.fertig = True
                else:
                    z.runde += 1
                    z.aktuell = _neue_runde(z.buchstaben[z.runde - 1], self.plaetze)
        return z

    def sicht(self, zustand: StadtZustand, sitz: int | None) -> StadtSicht:
        r = zustand.aktuell
        eigene = sitz is not None and 1 <= sitz <= self.plaetze
        return StadtSicht(
            plaetze=self.plaetze,
            kategorien=list(KATEGORIEN),
            buchstabe=r.buchstabe,
            runde=zustand.runde,
            runden=zustand.runden,
            phase=r.phase,
            stopp_um=r.stopp_um.isoformat() if r.stopp_um else None,
            abgegeben=[a is not None for a in r.antworten],
            meine=r.antworten[sitz - 1] if eigene and sitz else None,
            tabelle=werte(r) if r.phase == "werten" else [],
            punkte=self._summen(zustand),
            am_zug=sorted(self.am_zug(zustand)),
        )


class StadtLandFlussTeam(StadtLandFluss):
    kennung: ClassVar[str] = "stadtlandteam"
    titel: ClassVar[str] = "Stadt, Land, Fluss im Team"
    modus = "teams"
    plaetze: ClassVar[int] = 4
    beschreibung: ClassVar[str] = "Zu viert: Jeder schreibt selbst, das Team zählt zusammen."
    ablauf: ClassVar[tuple[str, ...]] = (
        "Platz 1 und 3 spielen gegen 2 und 4. Jeder schreibt auf seinem Handy.",
        *StadtLandFluss.ablauf[:-1],
        "Nach fünf Runden gewinnt das Team mit den meisten Punkten.",
    )


STADTLAND = StadtLandFluss()
STADTLAND_TEAM = StadtLandFlussTeam()
