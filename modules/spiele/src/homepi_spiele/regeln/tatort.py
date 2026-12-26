"""Tatort - ein Detektivraetsel fuer zwei.

Ein Grundriss aus 6 x 6 Feldern, aufgeteilt in Raeume, darin Moebel. Sechs
Personen waren im Haus: fuenf Verdaechtige und das Opfer. Fest steht:

- In jeder Zeile und jeder Spalte stand genau eine Person.
- Auf Tischen, Pflanzen und Regalen stand niemand.
- Der Taeter war **allein mit dem Opfer** in einem Raum.

Dazu kommen Hinweise. Zusammen ergeben sie genau eine Aufstellung - und
damit den Taeter. Beide sehen denselben Plan und dieselben Hinweise, stellen
Figuren, setzen Kreuze und haken Hinweise ab; jeder auf seinem Handy, alles
sofort beim anderen. Wer sich sicher ist, klagt an. Drei falsche
Verdaechtigungen, und der Fall bleibt ungeloest.

Der Fall entsteht beim Start: Raeume wachsen aus zufaelligen Keimen, Moebel
fallen zufaellig, die Personen werden so verteilt, dass die Regeln stimmen.
Dann kommen wahre Hinweise dazu, bis die Loesung eindeutig ist, und
ueberfluessige fliegen wieder raus.
"""

from __future__ import annotations

import random
from collections.abc import Mapping
from typing import Any, ClassVar, Literal

from pydantic import BaseModel, Field, TypeAdapter

from . import Ergebnis, Regelverstoss, Spiel, lies_zug

GROESSE = 6
FELDER = GROESSE * GROESSE
PERSONEN = ("Anna", "Bruno", "Clara", "David", "Emil", "Viktor")
#: Viktor ist das Opfer.
OPFER = 5
VERSUCHE = 3
RAUMZAHL = 5

#: Name und wie man "in" ihm sagt.
RAEUME = (
    ("Küche", "in der Küche"),
    ("Bad", "im Bad"),
    ("Wohnzimmer", "im Wohnzimmer"),
    ("Schlafzimmer", "im Schlafzimmer"),
    ("Flur", "im Flur"),
    ("Arbeitszimmer", "im Arbeitszimmer"),
    ("Bibliothek", "in der Bibliothek"),
    ("Wintergarten", "im Wintergarten"),
)

Ding = Literal["stuhl", "bett", "teppich", "tisch", "pflanze", "regal"]
BEGEHBAR: tuple[Ding, ...] = ("stuhl", "bett", "teppich")
GESPERRT: tuple[Ding, ...] = ("tisch", "pflanze", "regal")
AUF = {
    "stuhl": "saß auf einem Stuhl",
    "bett": "lag auf einem Bett",
    "teppich": "stand auf einem Teppich",
}
NEBEN = {
    "stuhl": "einem Stuhl",
    "bett": "einem Bett",
    "teppich": "einem Teppich",
    "tisch": "einem Tisch",
    "pflanze": "einer Pflanze",
    "regal": "einem Regal",
}


class Hinweis(BaseModel):
    art: Literal[
        "raum", "nicht_raum", "auf", "neben", "zusammen", "allein", "noerdlich", "westlich"
    ]
    person: int
    #: Raum, Ding oder die zweite Person - je nach Art.
    raum: int | None = None
    ding: Ding | None = None
    andere: int | None = None
    text: str


class Fall(BaseModel):
    raeume: list[int]
    raumnamen: list[str]
    dinge: list[Ding | None]
    gesperrt: list[int]
    loesung: list[int]
    taeter: int
    hinweise: list[Hinweis]


# ------------------------------------------------------------------ Regeln


def _nachbarn(f: int) -> list[int]:
    x, y = f % GROESSE, f // GROESSE
    return [
        ny * GROESSE + nx
        for nx, ny in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1))
        if 0 <= nx < GROESSE and 0 <= ny < GROESSE
    ]


def _unaer(h: Hinweis, fall: Fall, f: int) -> bool:
    """Was ein Hinweis ueber das Feld einer einzigen Person sagt."""
    if h.art == "raum":
        return fall.raeume[f] == h.raum
    if h.art == "nicht_raum":
        return fall.raeume[f] != h.raum
    if h.art == "auf":
        return fall.dinge[f] == h.ding
    if h.art == "neben":
        return any(fall.dinge[n] == h.ding for n in _nachbarn(f))
    return True


def _paar(h: Hinweis, fall: Fall, f: int, g: int) -> bool:
    if h.art == "zusammen":
        return fall.raeume[f] == fall.raeume[g]
    if h.art == "noerdlich":
        return f // GROESSE < g // GROESSE
    if h.art == "westlich":
        return f % GROESSE < g % GROESSE
    return True


def _ganz(fall: Fall, platz: list[int], hinweise: list[Hinweis]) -> bool:
    """Was erst bei voller Aufstellung zu pruefen ist: die Tatregel und
    "allein"."""
    tatraum = fall.raeume[platz[OPFER]]
    if sum(1 for f in platz if fall.raeume[f] == tatraum) != 2:
        return False
    for h in hinweise:
        if h.art == "allein":
            raum = fall.raeume[platz[h.person]]
            if sum(1 for f in platz if fall.raeume[f] == raum) != 1:
                return False
    return True


def erfuellt(h: Hinweis, fall: Fall, platz: list[int]) -> bool:
    f = platz[h.person]
    if h.andere is not None:
        return _paar(h, fall, f, platz[h.andere])
    if h.art == "allein":
        return sum(1 for g in platz if fall.raeume[g] == fall.raeume[f]) == 1
    return _unaer(h, fall, f)


def loesungen(
    fall: Fall, hoechstens: int, hinweise: list[Hinweis] | None = None
) -> list[list[int]]:
    hinweise = fall.hinweise if hinweise is None else hinweise
    gesperrt = set(fall.gesperrt)
    kandidaten = []
    for p in range(len(PERSONEN)):
        eigene = [h for h in hinweise if h.person == p and h.andere is None]
        kandidaten.append(
            [
                f
                for f in range(FELDER)
                if f not in gesperrt and all(_unaer(h, fall, f) for h in eigene)
            ]
        )
    paare = [(h, h.person, h.andere) for h in hinweise if h.andere is not None]
    reihenfolge = sorted(range(len(PERSONEN)), key=lambda p: len(kandidaten[p]))
    platz: list[int] = [-1] * len(PERSONEN)
    zeilen: set[int] = set()
    spalten: set[int] = set()
    gefunden: list[list[int]] = []

    def suche(k: int) -> bool:
        if k == len(reihenfolge):
            if _ganz(fall, platz, hinweise):
                gefunden.append(list(platz))
            return len(gefunden) >= hoechstens
        p = reihenfolge[k]
        for f in kandidaten[p]:
            z, s = f // GROESSE, f % GROESSE
            if z in zeilen or s in spalten:
                continue
            platz[p] = f
            if all(
                platz[a] < 0 or platz[b] < 0 or _paar(h, fall, platz[a], platz[b])
                for h, a, b in paare
            ):
                zeilen.add(z)
                spalten.add(s)
                if suche(k + 1):
                    return True
                zeilen.discard(z)
                spalten.discard(s)
            platz[p] = -1
        return False

    suche(0)
    return gefunden


# --------------------------------------------------------------- Erzeugen


def _grundriss(zufall: random.Random) -> list[int]:
    while True:
        raeume = [-1] * FELDER
        keime = zufall.sample(range(FELDER), RAUMZAHL)
        for r, k in enumerate(keime):
            raeume[k] = r
        rand = [(k, r) for r, k in enumerate(keime)]
        while -1 in raeume:
            i = zufall.randrange(len(rand))
            f, r = rand[i]
            frei = [n for n in _nachbarn(f) if raeume[n] == -1]
            if not frei:
                rand.pop(i)
                continue
            n = zufall.choice(frei)
            raeume[n] = r
            rand.append((n, r))
        groessen = [raeume.count(r) for r in range(RAUMZAHL)]
        if min(groessen) >= 4 and max(groessen) <= 12:
            return raeume


def _moebel(zufall: random.Random) -> list[Ding | None]:
    dinge: list[Ding | None] = [None] * FELDER
    felder = zufall.sample(range(FELDER), 11)
    for i, f in enumerate(felder):
        dinge[f] = GESPERRT[i % 3] if i < 5 else BEGEHBAR[i % 3]
    return dinge


def _aufstellung(
    zufall: random.Random, raeume: list[int], dinge: list[Ding | None]
) -> list[int] | None:
    for _ in range(300):
        spalten = list(range(GROESSE))
        zufall.shuffle(spalten)
        zeilen = list(range(GROESSE))
        zufall.shuffle(zeilen)
        platz = [zeilen[p] * GROESSE + spalten[p] for p in range(len(PERSONEN))]
        if any(dinge[f] in GESPERRT for f in platz):
            continue
        tatraum = raeume[platz[OPFER]]
        if sum(1 for f in platz if raeume[f] == tatraum) == 2:
            return platz
    return None


def _name(p: int) -> str:
    return PERSONEN[p] + (" (das Opfer)" if p == OPFER else "")


def _kandidaten(zufall: random.Random, fall: Fall) -> list[Hinweis]:
    platz = fall.loesung
    raum_von = [fall.raeume[f] for f in platz]
    hinweise: list[Hinweis] = []
    for p, f in enumerate(platz):
        r = raum_von[p]
        hinweise.append(
            Hinweis(
                art="raum",
                person=p,
                raum=r,
                text=f"{_name(p)} war {RAEUME_DATIV[fall.raumnamen[r]]}.",
            )
        )
        for anderer in zufall.sample([q for q in range(RAUMZAHL) if q != r], 2):
            hinweise.append(
                Hinweis(
                    art="nicht_raum",
                    person=p,
                    raum=anderer,
                    text=f"{_name(p)} war nicht {RAEUME_DATIV[fall.raumnamen[anderer]]}.",
                )
            )
        ding = fall.dinge[f]
        if ding in AUF:
            hinweise.append(
                Hinweis(art="auf", person=p, ding=ding, text=f"{_name(p)} {AUF[ding]}.")
            )
        for d in {fall.dinge[n] for n in _nachbarn(f)} - {None}:
            assert d is not None
            hinweise.append(
                Hinweis(art="neben", person=p, ding=d, text=f"{_name(p)} war neben {NEBEN[d]}.")
            )
        if raum_von.count(r) == 1:
            hinweise.append(Hinweis(art="allein", person=p, text=f"{_name(p)} war allein im Raum."))
        for q in range(p + 1, len(platz)):
            if raum_von[q] == r and OPFER not in (p, q):
                hinweise.append(
                    Hinweis(
                        art="zusammen",
                        person=p,
                        andere=q,
                        text=f"{_name(p)} und {_name(q)} waren im selben Raum.",
                    )
                )
            lagen: tuple[tuple[Literal["noerdlich", "westlich"], int, int, str], ...] = (
                ("noerdlich", p, q, "nördlich"),
                ("noerdlich", q, p, "nördlich"),
                ("westlich", p, q, "westlich"),
                ("westlich", q, p, "westlich"),
            )
            for art, a, b, wort in lagen:
                h = Hinweis(
                    art=art, person=a, andere=b, text=f"{_name(a)} war {wort} von {_name(b)}."
                )
                if _paar(h, fall, platz[a], platz[b]):
                    hinweise.append(h)
    zufall.shuffle(hinweise)
    return hinweise


RAEUME_DATIV = dict(RAEUME)


def fall_erzeugen(zufall: random.Random) -> Fall:
    while True:
        raeume = _grundriss(zufall)
        dinge = _moebel(zufall)
        platz = _aufstellung(zufall, raeume, dinge)
        if platz is None:
            continue
        namen = [n for n, _ in zufall.sample(RAEUME, RAUMZAHL)]
        taeter = next(p for p in range(OPFER) if raeume[platz[p]] == raeume[platz[OPFER]])
        fall = Fall(
            raeume=raeume,
            raumnamen=namen,
            dinge=dinge,
            gesperrt=[f for f in range(FELDER) if dinge[f] in GESPERRT],
            loesung=platz,
            taeter=taeter,
            hinweise=[],
        )
        gewaehlt: list[Hinweis] = []
        for h in _kandidaten(zufall, fall):
            gewaehlt.append(h)
            if len(loesungen(fall, 2, gewaehlt)) == 1:
                break
        else:
            continue
        # Was nichts beitraegt, fliegt wieder raus.
        for h in list(gewaehlt):
            ohne = [g for g in gewaehlt if g is not h]
            if len(loesungen(fall, 2, ohne)) == 1:
                gewaehlt = ohne
        if len(gewaehlt) > 16:
            continue
        # Erst die Hinweise zu einer Person, dann die zu zweit - so liest es sich.
        gewaehlt.sort(key=lambda h: (h.andere is not None, h.person))
        fall.hinweise = gewaehlt
        return fall


# ------------------------------------------------------------------- Spiel


class TatortZustand(BaseModel):
    fall: Fall
    platz: list[int | None]
    kreuze: list[int] = Field(default_factory=list)
    #: Bleistift: [Feld, Person] - "könnte hier gewesen sein". Mehrere je Feld.
    notizen: list[list[int]] = Field(default_factory=list)
    abgehakt: list[int] = Field(default_factory=list)
    angeklagt: list[int] = Field(default_factory=list)
    geloest: bool = False
    aufgedeckt: bool = False


class Setzen(BaseModel):
    art: Literal["setzen"]
    person: int = Field(ge=0, lt=len(PERSONEN))
    feld: int | None = Field(default=None, ge=0, lt=FELDER)


class Kreuz(BaseModel):
    art: Literal["kreuz"]
    feld: int = Field(ge=0, lt=FELDER)


class Notiz(BaseModel):
    art: Literal["notiz"]
    feld: int = Field(ge=0, lt=FELDER)
    person: int = Field(ge=0, lt=len(PERSONEN))


class Abhaken(BaseModel):
    art: Literal["abhaken"]
    hinweis: int = Field(ge=0)


class Anklagen(BaseModel):
    art: Literal["anklagen"]
    person: int = Field(ge=0, lt=OPFER)


_ZUG: TypeAdapter[Setzen | Kreuz | Notiz | Abhaken | Anklagen] = TypeAdapter(
    Setzen | Kreuz | Notiz | Abhaken | Anklagen
)


class TatortSicht(BaseModel):
    spiel: Literal["tatort"] = "tatort"
    groesse: int = GROESSE
    personen: list[str]
    opfer: int = OPFER
    raeume: list[int]
    raumnamen: list[str]
    dinge: list[Ding | None]
    hinweise: list[str]
    abgehakt: list[int]
    platz: list[int | None]
    kreuze: list[int]
    notizen: list[list[int]]
    angeklagt: list[int]
    versuche: int = VERSUCHE
    #: Erst am Ende.
    loesung: list[int] | None
    taeter: int | None


class Tatort(Spiel[TatortZustand]):
    kennung: ClassVar[str] = "tatort"
    titel: ClassVar[str] = "Tatort"
    familie = "raten"
    beschreibung: ClassVar[str] = "Grundriss, Hinweise, sechs Personen. Wer war es?"
    ziel: ClassVar[str] = "Gemeinsam herausfinden, wer es war - mit höchstens drei Anklagen."
    ablauf: ClassVar[tuple[str, ...]] = (
        (
            "Sechs Personen stehen im Haus, in jeder Zeile und jeder Spalte genau eine. "
            "Auf Tisch, Pflanze und Regal kann niemand stehen."
        ),
        (
            "Die Hinweise sagen, wo jemand steht oder nicht. Stellt die Personen auf, bis"
            " alles passt - Kreuze und Notizen helfen beim Ausschließen."
        ),
        "Täter ist, wer als Einziger mit Viktor im selben Raum steht.",
        "Klagt an, wenn ihr sicher seid. Drei Fehlgriffe, und der Fall ist verloren.",
    )
    zustand_typ: ClassVar[type[BaseModel]] = TatortZustand
    modus = "gemeinsam"

    def neu(self, beginner: int, zufall: random.Random) -> TatortZustand:
        return TatortZustand(fall=fall_erzeugen(zufall), platz=[None] * len(PERSONEN))

    def ergebnis(self, zustand: TatortZustand) -> Ergebnis | None:
        taeter = PERSONEN[zustand.fall.taeter]
        if zustand.geloest:
            return Ergebnis(gewinner=None, grund=f"{taeter} war es", gemeinsam=True, geschafft=True)
        if len(zustand.angeklagt) >= VERSUCHE:
            return Ergebnis(
                gewinner=None, grund=f"Drei Fehlgriffe - {taeter} war es", gemeinsam=True
            )
        if zustand.aufgedeckt:
            return Ergebnis(gewinner=None, grund=f"Aufgelöst - {taeter} war es", gemeinsam=True)
        return None

    def am_zug(self, zustand: TatortZustand) -> frozenset[int]:
        return frozenset() if self.ergebnis(zustand) else frozenset({1, 2})

    def aufloesen(self, zustand: TatortZustand) -> TatortZustand:
        return zustand.model_copy(update={"aufgedeckt": True})

    def ziehen(
        self, zustand: TatortZustand, sitz: int, zug: Mapping[str, Any], zufall: random.Random
    ) -> TatortZustand:
        z_ = lies_zug(_ZUG, zug)
        if self.ergebnis(zustand) is not None:
            raise Regelverstoss("Der Fall ist abgeschlossen.")
        z = zustand.model_copy(deep=True)
        if isinstance(z_, Setzen):
            if z_.feld is not None and z_.feld in z.fall.gesperrt:
                raise Regelverstoss("Dort kann niemand stehen.")
            z.platz[z_.person] = z_.feld
        elif isinstance(z_, Kreuz):
            if z_.feld in z.kreuze:
                z.kreuze.remove(z_.feld)
            else:
                z.kreuze = sorted([*z.kreuze, z_.feld])
        elif isinstance(z_, Notiz):
            if z_.feld in z.fall.gesperrt:
                raise Regelverstoss("Dort kann niemand stehen.")
            eintrag = [z_.feld, z_.person]
            if eintrag in z.notizen:
                z.notizen.remove(eintrag)
            else:
                z.notizen = sorted([*z.notizen, eintrag])
        elif isinstance(z_, Abhaken):
            if z_.hinweis >= len(z.fall.hinweise):
                raise Regelverstoss("Diesen Hinweis gibt es nicht.")
            if z_.hinweis in z.abgehakt:
                z.abgehakt.remove(z_.hinweis)
            else:
                z.abgehakt = sorted([*z.abgehakt, z_.hinweis])
        else:
            if z_.person in z.angeklagt:
                raise Regelverstoss(f"{PERSONEN[z_.person]} war es schon nicht.")
            if z_.person == z.fall.taeter:
                z.geloest = True
            else:
                z.angeklagt.append(z_.person)
        return z

    def sicht(self, zustand: TatortZustand, sitz: int | None) -> TatortSicht:
        vorbei = self.ergebnis(zustand) is not None
        fall = zustand.fall
        return TatortSicht(
            personen=list(PERSONEN),
            raeume=fall.raeume,
            raumnamen=fall.raumnamen,
            dinge=fall.dinge,
            hinweise=[h.text for h in fall.hinweise],
            abgehakt=zustand.abgehakt,
            platz=zustand.platz,
            kreuze=zustand.kreuze,
            notizen=zustand.notizen,
            angeklagt=zustand.angeklagt,
            loesung=fall.loesung if vorbei else None,
            taeter=fall.taeter if vorbei else None,
        )


TATORT = Tatort()
