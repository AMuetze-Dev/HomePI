"""Allein spielen - ein Handy, kein Gegner.

Wer am Tisch ein Allein-Spiel wählt, spielt es selbst (``neu`` bekommt
dessen Platz als ``beginner``). Der andere, falls da, und die Tafel schauen
zu. Ergebnisse sind „geschafft" oder nicht - sie zählen nicht in der Bilanz.

- **Minenfeld:** je nach Stufe 8 mal 8 bis 12 mal 12 Felder. Der erste Klick ist immer sicher.
- **Patience:** sieben Reihen, absteigend und abwechselnd rot-schwarz
  anlegen, alle Karten nach Farbe von Ass bis König auf die Ziele.
  Ausgeteilt wird nur, was aufgeht (``machbar.py``).
"""

from __future__ import annotations

import random
from collections.abc import Mapping
from typing import Any, ClassVar, Literal

from pydantic import BaseModel, Field, TypeAdapter

from . import Ergebnis, Modus, Regelverstoss, Stufe, lies_zug
from . import Spiel as _Spiel
from .karten import FARBEN, farbe, rang
from .machbar import patience_weg

SEITE = 9
MINEN = 10
#: Je Stufe: Seitenlänge und Zahl der Minen.
MINENFELDER: dict[Stufe, tuple[int, int]] = {
    "leicht": (8, 8),
    "mittel": (SEITE, MINEN),
    "schwer": (12, 25),
}

#: Spielrang der Patience: Ass ist 1, König 13.
_RANG = ("A", "2", "3", "4", "5", "6", "7", "8", "9", "10", "B", "D", "K")


def nachbarn(feld: int, seite: int = SEITE) -> list[int]:
    z, s = divmod(feld, seite)
    return [
        nz * seite + ns
        for nz in range(z - 1, z + 2)
        for ns in range(s - 1, s + 2)
        if 0 <= nz < seite and 0 <= ns < seite and (nz, ns) != (z, s)
    ]


def _pruefe_spieler(spieler: int, sitz: int) -> None:
    if sitz != spieler:
        raise Regelverstoss("Das ist nicht dein Spiel - du schaust zu.")


# ---------------------------------------------------------------- Minenfeld


class MinenZustand(BaseModel):
    spieler: int
    #: Leer bis zum ersten Klick - dann gelegt, ohne das Feld und seine Nachbarn.
    minen: list[int] = []
    offen: list[bool] = Field(default_factory=lambda: [False] * SEITE * SEITE)
    fahnen: list[bool] = Field(default_factory=lambda: [False] * SEITE * SEITE)
    explodiert: int | None = None
    aufgegeben: bool = False
    seite: int = SEITE
    #: Wie viele Minen gelegt werden - ``minen`` ist bis zum ersten Klick leer.
    anzahl: int = MINEN


class FeldZug(BaseModel):
    art: Literal["aufdecken", "fahne"]
    feld: int = Field(ge=0)


_MINEN_ZUG: TypeAdapter[FeldZug] = TypeAdapter(FeldZug)


class MinenSicht(BaseModel):
    spiel: Literal["minenfeld"] = "minenfeld"
    seite: int = SEITE
    minen: int = MINEN
    spieler: int
    #: Je Feld: "" verdeckt, "F" Fahne, "0"-"8" offen, am Ende "*" Mine, "X" die eine.
    felder: list[str]
    fahnen: int
    offen: int


def _zahl(z: MinenZustand, feld: int) -> int:
    minen = set(z.minen)
    return sum(1 for n in nachbarn(feld, z.seite) if n in minen)


class Minenfeld(_Spiel[MinenZustand]):
    kennung: ClassVar[str] = "minenfeld"
    titel: ClassVar[str] = "Minenfeld"
    familie = "raten"
    modus = "einzel"
    beschreibung: ClassVar[str] = "Alle Felder aufdecken, ohne eine Mine zu treffen."
    ziel: ClassVar[str] = "Jedes Feld ohne Mine aufdecken."
    ablauf: ClassVar[tuple[str, ...]] = (
        "Tipp ein Feld an, um es aufzudecken. Der erste Tipp ist immer sicher.",
        "Die Zahl sagt, wie viele Minen in den acht Feldern ringsum liegen.",
        "Wo du eine Mine vermutest, setz eine Fahne - umschalten, dann tippen.",
        "Eine Mine aufgedeckt: vorbei. Alles andere offen: geschafft.",
    )
    zustand_typ: ClassVar[type[BaseModel]] = MinenZustand

    stufen: ClassVar[Mapping[Stufe, str]] = {
        "leicht": "8 mal 8 Felder, 8 Minen.",
        "mittel": "9 mal 9 Felder, 10 Minen.",
        "schwer": "12 mal 12 Felder, 25 Minen.",
    }

    def neu(self, beginner: int, zufall: random.Random) -> MinenZustand:
        return self.neu_auf("mittel", beginner, zufall)

    def neu_auf(self, stufe: Stufe, beginner: int, zufall: random.Random) -> MinenZustand:
        seite, anzahl = MINENFELDER[stufe]
        return MinenZustand(
            spieler=beginner,
            seite=seite,
            anzahl=anzahl,
            offen=[False] * seite * seite,
            fahnen=[False] * seite * seite,
        )

    def ergebnis(self, zustand: MinenZustand) -> Ergebnis | None:
        if zustand.aufgegeben:
            return Ergebnis(gewinner=None, grund="Aufgegeben", gemeinsam=True)
        if zustand.explodiert is not None:
            return Ergebnis(gewinner=None, grund="Auf eine Mine getreten", gemeinsam=True)
        if zustand.minen and sum(zustand.offen) == zustand.seite**2 - zustand.anzahl:
            return Ergebnis(
                gewinner=None, grund="Alle Minen umgangen", gemeinsam=True, geschafft=True
            )
        return None

    def am_zug(self, zustand: MinenZustand) -> frozenset[int]:
        return frozenset() if self.ergebnis(zustand) else frozenset({zustand.spieler})

    def aufloesen(self, zustand: MinenZustand) -> MinenZustand:
        return zustand.model_copy(update={"aufgegeben": True})

    def ziehen(
        self, zustand: MinenZustand, sitz: int, zug: Mapping[str, Any], zufall: random.Random
    ) -> MinenZustand:
        gelesen = lies_zug(_MINEN_ZUG, zug)
        if self.ergebnis(zustand) is not None:
            raise Regelverstoss("Die Partie ist vorbei.")
        _pruefe_spieler(zustand.spieler, sitz)
        z = zustand.model_copy(deep=True)
        feld = gelesen.feld
        if feld >= len(z.offen):
            raise Regelverstoss("Dieses Feld gibt es nicht.")
        if z.offen[feld]:
            raise Regelverstoss("Das Feld ist schon offen.")
        if gelesen.art == "fahne":
            z.fahnen[feld] = not z.fahnen[feld]
            return z
        if z.fahnen[feld]:
            raise Regelverstoss("Da steht eine Fahne - erst wegnehmen.")
        if not z.minen:
            sicher = {feld, *nachbarn(feld, z.seite)}
            z.minen = sorted(
                zufall.sample([i for i in range(z.seite**2) if i not in sicher], z.anzahl)
            )
        if feld in z.minen:
            z.explodiert = feld
            return z
        offen = [feld]
        while offen:
            i = offen.pop()
            if z.offen[i]:
                continue
            z.offen[i] = True
            z.fahnen[i] = False
            if _zahl(z, i) == 0:
                offen.extend(n for n in nachbarn(i, z.seite) if not z.offen[n])
        return z

    def sicht(self, zustand: MinenZustand, sitz: int | None) -> MinenSicht:
        vorbei = self.ergebnis(zustand) is not None
        minen = set(zustand.minen)
        felder: list[str] = []
        for i in range(zustand.seite**2):
            if zustand.offen[i]:
                felder.append(str(_zahl(zustand, i)))
            elif vorbei and i == zustand.explodiert:
                felder.append("X")
            elif vorbei and i in minen:
                felder.append("*")
            elif zustand.fahnen[i]:
                felder.append("F")
            else:
                felder.append("")
        return MinenSicht(
            seite=zustand.seite,
            minen=zustand.anzahl,
            spieler=zustand.spieler,
            felder=felder,
            fahnen=sum(zustand.fahnen),
            offen=sum(zustand.offen),
        )


# ----------------------------------------------------------------- Patience


def _wert(karte: str) -> int:
    return _RANG.index(rang(karte)) + 1


def _rot(karte: str) -> bool:
    return farbe(karte) in ("herz", "karo")


class PatienceZustand(BaseModel):
    spieler: int
    stapel: list[str]
    abfall: list[str] = []
    reihen: list[list[str]]
    #: Je Reihe: so viele Karten von unten liegen verdeckt.
    verdeckt: list[int]
    ziele: dict[str, list[str]]
    zuege: int = 0
    aufgegeben: bool = False
    #: Zu zweit: wer gerade legt. Allein ``None``.
    dran: int | None = None


class BewegenZug(BaseModel):
    art: Literal["bewegen"] = "bewegen"
    von: str = Field(pattern=r"^(abfall|reihe-[0-6]|ziel-(herz|karo|pik|kreuz))$")
    karte: str
    nach: str = Field(pattern=r"^(ziel|reihe-[0-6])$")


class StapelZug(BaseModel):
    art: Literal["ziehen"]


_PATIENCE_ZUG: TypeAdapter[BewegenZug | StapelZug] = TypeAdapter(BewegenZug | StapelZug)


class PatienceSicht(BaseModel):
    spiel: Literal["patience"] = "patience"
    spieler: int
    stapel: int
    #: Die obersten drei des Abfalls, die letzte ist spielbar.
    abfall: list[str]
    #: Verdeckte Karten sind ``None``.
    reihen: list[list[str | None]]
    ziele: dict[str, list[str]]
    zuege: int
    abgelegt: int
    #: Zu zweit: wer gerade legt. Allein ``None``.
    dran: int | None = None


class Patience(_Spiel[PatienceZustand]):
    kennung: ClassVar[str] = "patience"
    titel: ClassVar[str] = "Patience"
    familie = "karten"
    modus: ClassVar[Modus] = "einzel"
    beschreibung: ClassVar[str] = "Sieben Reihen, vier Ziele - alle Karten von Ass bis König."
    ziel: ClassVar[str] = "Alle Karten nach Farbe von Ass bis König auf die vier Ziele legen."
    ablauf: ClassVar[tuple[str, ...]] = (
        "In den Reihen legst du absteigend an, abwechselnd rot und schwarz.",
        "Eine Karte samt allem, was darauf liegt, darf weiterwandern.",
        "In eine leere Reihe kommt nur ein König.",
        "Asse gehen auf die Ziele, darauf dieselbe Farbe aufsteigend bis zum König.",
        "Kommst du nicht weiter, zieh vom Stapel. Ist er leer, beginnt er von vorn.",
    )
    zustand_typ: ClassVar[type[BaseModel]] = PatienceZustand

    def neu(self, beginner: int, zufall: random.Random) -> PatienceZustand:
        # Etwa jedes siebte Blatt geht nicht auf - gemischt wird, bis eines geht.
        while True:
            karten = [f"{f}-{r}" for f in FARBEN for r in _RANG]
            zufall.shuffle(karten)
            reihen: list[list[str]] = []
            for n in range(1, 8):
                reihen.append([karten.pop() for _ in range(n)])
            verdeckt = [n - 1 for n in range(1, 8)]
            if patience_weg(reihen, verdeckt, karten) is not None:
                return PatienceZustand(
                    spieler=beginner,
                    stapel=karten,
                    reihen=reihen,
                    verdeckt=verdeckt,
                    ziele={f: [] for f in ("herz", "karo", "pik", "kreuz")},
                )

    def ergebnis(self, zustand: PatienceZustand) -> Ergebnis | None:
        if all(len(v) == len(_RANG) for v in zustand.ziele.values()):
            return Ergebnis(
                gewinner=None,
                grund=f"Aufgegangen in {zustand.zuege} Zügen",
                gemeinsam=True,
                geschafft=True,
            )
        if zustand.aufgegeben:
            abgelegt = sum(len(v) for v in zustand.ziele.values())
            return Ergebnis(
                gewinner=None, grund=f"Aufgegeben bei {abgelegt} von 52", gemeinsam=True
            )
        return None

    def am_zug(self, zustand: PatienceZustand) -> frozenset[int]:
        if self.ergebnis(zustand):
            return frozenset()
        return frozenset({zustand.dran or zustand.spieler})

    def aufloesen(self, zustand: PatienceZustand) -> PatienceZustand:
        return zustand.model_copy(update={"aufgegeben": True})

    def ziehen(
        self, zustand: PatienceZustand, sitz: int, zug: Mapping[str, Any], zufall: random.Random
    ) -> PatienceZustand:
        gelesen = lies_zug(_PATIENCE_ZUG, zug)
        if self.ergebnis(zustand) is not None:
            raise Regelverstoss("Die Partie ist vorbei.")
        if zustand.dran is None:
            _pruefe_spieler(zustand.spieler, sitz)
        elif sitz != zustand.dran:
            raise Regelverstoss("Du bist nicht dran.")
        z = zustand.model_copy(deep=True)
        z.zuege += 1
        if isinstance(gelesen, StapelZug):
            # Zu zweit: Wer vom Stapel zieht, gibt ab.
            if z.dran is not None:
                z.dran = 3 - z.dran
            if z.stapel:
                z.abfall.append(z.stapel.pop())
            elif z.abfall:
                z.stapel = list(reversed(z.abfall))
                z.abfall = []
            else:
                raise Regelverstoss("Nichts mehr zu ziehen.")
            return z
        bewegt = self._nimm(z, gelesen.von, gelesen.karte)
        if gelesen.nach == "ziel":
            if len(bewegt) != 1:
                raise Regelverstoss("Aufs Ziel geht nur eine Karte auf einmal.")
            karte = bewegt[0]
            ziel = z.ziele[farbe(karte)]
            if _wert(karte) != len(ziel) + 1:
                raise Regelverstoss("Die Karte passt dort nicht - erst die kleinere.")
            ziel.append(karte)
        else:
            nummer = int(gelesen.nach.split("-")[1])
            if gelesen.von == gelesen.nach:
                raise Regelverstoss("Die Karte liegt schon in dieser Reihe.")
            reihe = z.reihen[nummer]
            unten = bewegt[0]
            if not reihe:
                if rang(unten) != "K":
                    raise Regelverstoss("In eine leere Reihe kommt nur ein König.")
            elif _rot(reihe[-1]) == _rot(unten) or _wert(reihe[-1]) != _wert(unten) + 1:
                raise Regelverstoss(
                    "Die Karte passt dort nicht - eins kleiner und in der anderen Farbe."
                )
            reihe.extend(bewegt)
        # Eine Reihe ohne offene Karte dreht ihre oberste verdeckte um.
        for i, r in enumerate(z.reihen):
            if r and z.verdeckt[i] >= len(r):
                z.verdeckt[i] = len(r) - 1
        return z

    @staticmethod
    def _nimm(z: PatienceZustand, von: str, karte: str) -> list[str]:
        """Nimmt die Karte (samt allem darauf) von ihrem Platz."""
        if von == "abfall":
            if not z.abfall or z.abfall[-1] != karte:
                raise Regelverstoss("Diese Karte liegt dort nicht oben.")
            return [z.abfall.pop()]
        if von.startswith("ziel-"):
            ziel = z.ziele[von.split("-")[1]]
            if not ziel or ziel[-1] != karte:
                raise Regelverstoss("Diese Karte liegt dort nicht oben.")
            return [ziel.pop()]
        nummer = int(von.split("-")[1])
        reihe = z.reihen[nummer]
        if karte not in reihe:
            raise Regelverstoss("Diese Karte liegt dort nicht.")
        stelle = reihe.index(karte)
        if stelle < z.verdeckt[nummer]:
            raise Regelverstoss("Die Karte ist noch verdeckt.")
        bewegt = reihe[stelle:]
        del reihe[stelle:]
        return bewegt

    def sicht(self, zustand: PatienceZustand, sitz: int | None) -> PatienceSicht:
        return PatienceSicht(
            spieler=zustand.spieler,
            stapel=len(zustand.stapel),
            abfall=zustand.abfall[-3:],
            reihen=[
                [None if i < zustand.verdeckt[n] else k for i, k in enumerate(r)]
                for n, r in enumerate(zustand.reihen)
            ],
            ziele=zustand.ziele,
            zuege=zustand.zuege,
            abgelegt=sum(len(v) for v in zustand.ziele.values()),
            dran=None if self.ergebnis(zustand) else zustand.dran,
        )


class PatienceZusammen(Patience):
    kennung: ClassVar[str] = "patiencezusammen"
    titel: ClassVar[str] = "Patience zu zweit"
    modus = "gemeinsam"
    beschreibung: ClassVar[str] = "Eine Patience, zwei Köpfe - abwechselnd legen."
    ziel: ClassVar[str] = "Gemeinsam alle Karten von Ass bis König auf die Ziele bringen."
    ablauf: ClassVar[tuple[str, ...]] = (
        "Ihr legt abwechselnd. Wer dran ist, legt an, so viel er sieht.",
        "Wer vom Stapel zieht, gibt an den anderen ab.",
        *Patience.ablauf,
    )

    def neu(self, beginner: int, zufall: random.Random) -> PatienceZustand:
        return super().neu(beginner, zufall).model_copy(update={"dran": beginner})


MINENFELD = Minenfeld()
PATIENCE = Patience()
PATIENCE_ZUSAMMEN = PatienceZusammen()
