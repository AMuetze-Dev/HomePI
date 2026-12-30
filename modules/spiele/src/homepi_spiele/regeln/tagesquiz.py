"""Quiz des Tages - drei Fragen für beide, jeder spielt, wann er will.

Die Fragen kommen einmal im Monat von Gemini (``tagesfragen.py``) und
liegen je Tag in der Datenbank; fehlen sie, mischt das Spiel aus dem
Vorrat. Die Fragearten sind die des Quiz: Auswahl, Schätzen, Sortieren,
Zuordnen - und die Antworten sehen genauso aus.

Wer mehr richtig hat, gewinnt. Bei der Schätzfrage bekommt den Punkt, wer
näher dran ist - das steht erst fest, wenn beide fertig sind. Gleich viele
Punkte: Die kürzere Zeit gewinnt.
"""

from __future__ import annotations

import datetime as dt
import math
import random
import string
from collections.abc import Callable, Mapping, Sequence
from typing import Annotated, Any, ClassVar, Literal

from pydantic import BaseModel, Field, TypeAdapter, ValidationError, model_validator

from . import Ergebnis, Regelverstoss, Spiel, Tageswert
from .fragenvorrat import AUSWAHL, ORDNEN, SCHAETZUNG
from .tagesduell import dauer

ANZAHL = 3
Text = Annotated[str, Field(min_length=1, max_length=200)]
Kurz = Annotated[str, Field(min_length=1, max_length=80)]


# ------------------------------------------------------------ die Fragen


class _Frage(BaseModel):
    kategorie: Kurz
    frage: Text


class AuswahlFrage(_Frage):
    typ: Literal["auswahl"]
    optionen: list[Kurz] = Field(min_length=3, max_length=4)
    richtig: int

    @model_validator(mode="after")
    def _pruefe(self) -> AuswahlFrage:
        if not 0 <= self.richtig < len(self.optionen):
            raise ValueError("richtig zeigt auf keine Option")
        if len({o.casefold() for o in self.optionen}) != len(self.optionen):
            raise ValueError("Optionen doppelt")
        return self


class SchaetzFrage(_Frage):
    typ: Literal["schaetzung"]
    loesung: float = Field(allow_inf_nan=False)
    minimum: float = Field(allow_inf_nan=False)
    maximum: float = Field(allow_inf_nan=False)
    einheit: str = Field(default="", max_length=20)

    @model_validator(mode="after")
    def _pruefe(self) -> SchaetzFrage:
        if not self.minimum < self.loesung < self.maximum:
            raise ValueError("Lösung liegt nicht im Bereich")
        return self


class SortierFrage(_Frage):
    typ: Literal["sortieren"]
    #: In der richtigen Reihenfolge.
    elemente: list[Kurz] = Field(min_length=3, max_length=5)

    @model_validator(mode="after")
    def _pruefe(self) -> SortierFrage:
        if len({e.casefold() for e in self.elemente}) != len(self.elemente):
            raise ValueError("Elemente doppelt")
        return self


class Paar(BaseModel):
    links: Kurz
    rechts: Kurz


class ZuordnenFrage(_Frage):
    typ: Literal["zuordnen"]
    paare: list[Paar] = Field(min_length=3, max_length=4)

    @model_validator(mode="after")
    def _pruefe(self) -> ZuordnenFrage:
        for seite in ("links", "rechts"):
            werte = [getattr(p, seite).casefold() for p in self.paare]
            if len(set(werte)) != len(werte):
                raise ValueError("Paare doppelt")
        return self


Frage = AuswahlFrage | SchaetzFrage | SortierFrage | ZuordnenFrage
_FRAGE: TypeAdapter[Frage] = TypeAdapter(Annotated[Frage, Field(discriminator="typ")])


def lies_fragen(roh: Sequence[Any]) -> list[Frage]:
    """Was taugt. Eine kaputte Frage fällt weg, statt das Spiel zu sprengen."""
    gut: list[Frage] = []
    for eintrag in roh:
        try:
            gut.append(_FRAGE.validate_python(eintrag))
        except ValidationError:
            continue
    return gut


# ------------------------------------------------ so, wie sie gestellt wird


class Element(BaseModel):
    kennung: str
    text: str


class Loesung(BaseModel):
    """Wie beim Quiz - das Handy zeigt sie mit denselben Bausteinen."""

    anzeige: str
    texte: list[str] = []
    zahl: float | None = None
    toleranz: float | None = None
    optionen: list[int] = []
    ziele: list[dict[str, float]] = []
    reihenfolge: list[str] = []
    zuordnung: dict[str, str] = {}


class Gestellt(BaseModel):
    typ: Literal["auswahl", "schaetzung", "sortieren", "zuordnen"]
    kategorie: str
    text: str
    optionen: list[str] = []
    elemente: list[Element] = []
    minimum: float | None = None
    maximum: float | None = None
    schritt: float | None = None
    einheit: str = ""
    links: list[str] = []
    rechts: list[Element] = []
    loesung: Loesung


def zahl_text(wert: float, einheit: str = "") -> str:
    text = f"{wert:,.0f}" if float(wert).is_integer() else f"{wert:,.2f}".rstrip("0")
    text = text.replace(",", " ").replace(".", ",").replace(" ", ".")
    # Jahreszahlen ohne Tausenderpunkt.
    if 1000 <= wert < 2100 and float(wert).is_integer() and not einheit:
        text = str(int(wert))
    return f"{text} {einheit}".strip()


def _schritt(minimum: float, maximum: float) -> float:
    spanne = maximum - minimum
    if spanne <= 200:
        return 1
    return float(10 ** math.floor(math.log10(spanne / 100)))


def stelle(frage: Frage, zufall: random.Random) -> Gestellt:
    """Mischt Optionen und Elemente. Die Kennungen sind Buchstaben in der
    gezeigten Reihenfolge - sie verraten nichts über die richtige."""
    buchstaben = string.ascii_lowercase
    if isinstance(frage, AuswahlFrage):
        folge = list(range(len(frage.optionen)))
        zufall.shuffle(folge)
        optionen = [frage.optionen[i] for i in folge]
        richtig = folge.index(frage.richtig)
        return Gestellt(
            typ="auswahl",
            kategorie=frage.kategorie,
            text=frage.frage,
            optionen=optionen,
            loesung=Loesung(anzeige=optionen[richtig], optionen=[richtig]),
        )
    if isinstance(frage, SchaetzFrage):
        return Gestellt(
            typ="schaetzung",
            kategorie=frage.kategorie,
            text=frage.frage,
            minimum=frage.minimum,
            maximum=frage.maximum,
            schritt=_schritt(frage.minimum, frage.maximum),
            einheit=frage.einheit,
            loesung=Loesung(anzeige=zahl_text(frage.loesung, frage.einheit), zahl=frage.loesung),
        )
    if isinstance(frage, SortierFrage):
        gemischt = list(frage.elemente)
        while gemischt == frage.elemente:
            zufall.shuffle(gemischt)
        elemente = [Element(kennung=buchstaben[i], text=t) for i, t in enumerate(gemischt)]
        nach_text = {e.text: e.kennung for e in elemente}
        return Gestellt(
            typ="sortieren",
            kategorie=frage.kategorie,
            text=frage.frage,
            elemente=elemente,
            loesung=Loesung(
                anzeige=" → ".join(frage.elemente),
                reihenfolge=[nach_text[t] for t in frage.elemente],
            ),
        )
    rechts = [p.rechts for p in frage.paare]
    zufall.shuffle(rechts)
    elemente = [Element(kennung=buchstaben[i], text=t) for i, t in enumerate(rechts)]
    nach_text = {e.text: e.kennung for e in elemente}
    return Gestellt(
        typ="zuordnen",
        kategorie=frage.kategorie,
        text=frage.frage,
        links=[p.links for p in frage.paare],
        rechts=elemente,
        loesung=Loesung(
            anzeige=", ".join(f"{p.links}: {p.rechts}" for p in frage.paare),
            zuordnung={str(i): nach_text[p.rechts] for i, p in enumerate(frage.paare)},
        ),
    )


def aus_dem_vorrat(zufall: random.Random) -> list[Frage]:
    return lies_fragen([zufall.choice(AUSWAHL), zufall.choice(SCHAETZUNG), zufall.choice(ORDNEN)])


# --------------------------------------------------------------- Antworten


class Antwort(BaseModel):
    """Eine Antwort, wie das Quiz sie schickt - je Frageart ein Feld."""

    zahl: float | None = Field(default=None, allow_inf_nan=False)
    auswahl: list[int] | None = None
    reihenfolge: list[str] | None = None
    zuordnung: dict[str, str] | None = None


def _pruefe_antwort(g: Gestellt, a: Antwort) -> None:
    falsch = Regelverstoss("Diese Antwort passt nicht zur Frage.")
    match g.typ:
        case "auswahl":
            if not a.auswahl or len(a.auswahl) != 1 or not 0 <= a.auswahl[0] < len(g.optionen):
                raise falsch
        case "schaetzung":
            if a.zahl is None:
                raise falsch
        case "sortieren":
            if a.reihenfolge is None or sorted(a.reihenfolge) != sorted(
                e.kennung for e in g.elemente
            ):
                raise falsch
        case "zuordnen":
            kennungen = {e.kennung for e in g.rechts}
            if (
                a.zuordnung is None
                or set(a.zuordnung) != {str(i) for i in range(len(g.links))}
                or set(a.zuordnung.values()) != kennungen
            ):
                raise falsch


def _richtig(g: Gestellt, a: Antwort) -> bool | None:
    """``None`` bei der Schätzfrage: Wer näher dran ist, steht erst am Ende fest."""
    match g.typ:
        case "auswahl":
            return a.auswahl == g.loesung.optionen
        case "sortieren":
            return a.reihenfolge == g.loesung.reihenfolge
        case "zuordnen":
            return a.zuordnung == g.loesung.zuordnung
        case _:
            return None


def antwort_text(g: Gestellt, a: Antwort) -> str:
    match g.typ:
        case "auswahl":
            return g.optionen[a.auswahl[0]] if a.auswahl else "-"
        case "schaetzung":
            return zahl_text(a.zahl, g.einheit) if a.zahl is not None else "-"
        case "sortieren":
            texte = {e.kennung: e.text for e in g.elemente}
            return " → ".join(texte[k] for k in a.reihenfolge or [])
        case _:
            texte = {e.kennung: e.text for e in g.rechts}
            return ", ".join(
                f"{links}: {texte.get((a.zuordnung or {}).get(str(i), ''), '?')}"
                for i, links in enumerate(g.links)
            )


# --------------------------------------------------------------- das Spiel


class QuizZustand(BaseModel):
    fragen: list[Gestellt]
    quelle: Literal["ki", "vorrat"]
    start: list[dt.datetime | None] = [None, None]
    ende: list[dt.datetime | None] = [None, None]
    antworten: list[list[Antwort]] = [[], []]


class QuizTeil(BaseModel):
    """Was ein Platz gespielt hat - aufgehoben unter seinem Namen."""

    start: dt.datetime | None
    ende: dt.datetime | None
    antworten: list[Antwort]


class FrageSicht(BaseModel):
    """Genau die Form einer Quizfrage - das Handy nimmt dieselbe Eingabe."""

    nummer: int
    anzahl: int
    kategorie: str
    typ: str
    punkte: int = 1
    text: str
    hat_bild: bool = False
    optionen: list[str]
    mehrfach: bool = False
    elemente: list[Element]
    minimum: float | None
    maximum: float | None
    schritt: float | None
    einheit: str
    links: list[str]
    rechts: list[Element]
    bildoptionen: list[str] = []
    hat_ton: bool = False
    loesung: Loesung | None
    verteilung: list[int] = []


class Rueckblick(BaseModel):
    frage: FrageSicht
    meine: str
    #: ``None`` bei der Schätzung, solange der andere nicht fertig ist.
    richtig: bool | None
    andere: str | None
    andere_richtig: bool | None


class QuizTagSicht(BaseModel):
    spiel: Literal["quiztag"] = "quiztag"
    quelle: Literal["ki", "vorrat"]
    anzahl: int
    #: Je Platz: noch nicht angefangen, läuft, fertig.
    stand: list[Literal["offen", "laeuft", "fertig"]]
    start: dt.datetime | None
    #: Sekunden je Platz - die eigene, sobald fertig; die des anderen auch.
    dauer: list[int | None]
    frage: FrageSicht | None
    #: Erst wenn beide fertig sind.
    punkte: list[int] | None
    auswertung: list[Rueckblick]
    am_zug: list[int]


def _sicht(g: Gestellt, nummer: int, anzahl: int, mit_loesung: bool) -> FrageSicht:
    return FrageSicht(
        nummer=nummer,
        anzahl=anzahl,
        kategorie=g.kategorie,
        typ=g.typ,
        text=g.text,
        optionen=g.optionen,
        elemente=g.elemente,
        minimum=g.minimum,
        maximum=g.maximum,
        schritt=g.schritt,
        einheit=g.einheit,
        links=g.links,
        rechts=g.rechts,
        loesung=g.loesung if mit_loesung else None,
    )


class AntwortZug(BaseModel):
    art: Literal["antwort"]
    nummer: int
    antwort: Antwort


class LosZug(BaseModel):
    art: Literal["los"]


_ZUG: TypeAdapter[LosZug | AntwortZug] = TypeAdapter(LosZug | AntwortZug)


class Quiztag(Spiel[QuizZustand]):
    kennung: ClassVar[str] = "quiztag"
    titel: ClassVar[str] = "Quiz des Tages"
    familie = "raten"
    tagesgebunden: ClassVar[bool] = True
    zeitgebunden: ClassVar[bool] = True
    vorgabe: ClassVar[str | None] = "tagesfragen"
    beschreibung: ClassVar[str] = "Drei Fragen, für beide dieselben - wer weiß mehr?"
    ziel: ClassVar[str] = "Mehr Fragen richtig beantworten als der andere - oder schneller."
    ablauf: ClassVar[tuple[str, ...]] = (
        "Jeden Tag gibt es drei neue Fragen, für euch beide dieselben.",
        "Tippe auf Los, wann du willst, auch allein - dann läuft deine Uhr.",
        "Unter „Heute“ steht die Rangliste aller, die das Quiz gespielt haben.",
        "Auswählen, schätzen, sortieren oder zuordnen: Jede richtige Antwort gibt einen Punkt.",
        "Bei der Schätzfrage bekommt den Punkt, wer näher dran ist.",
        "Wer mehr Punkte hat, gewinnt. Gleich viele: die kürzere Zeit.",
    )
    zustand_typ: ClassVar[type[BaseModel]] = QuizZustand

    def neu(self, beginner: int, zufall: random.Random) -> QuizZustand:
        return self.neu_mit(beginner, zufall, None)

    def neu_mit(self, beginner: int, zufall: random.Random, vorgabe: Any) -> QuizZustand:
        fragen: list[Frage] = []
        quelle: Literal["ki", "vorrat"] = "vorrat"
        if isinstance(vorgabe, Mapping):
            fragen = lies_fragen(vorgabe.get("fragen") or [])[:ANZAHL]
            quelle = "ki" if vorgabe.get("quelle") == "ki" else "vorrat"
        if len(fragen) < ANZAHL:
            fragen, quelle = aus_dem_vorrat(zufall), "vorrat"
        return QuizZustand(fragen=[stelle(f, zufall) for f in fragen], quelle=quelle)

    # -- Wertung

    def _fertig(self, z: QuizZustand, sitz: int) -> bool:
        return z.ende[sitz - 1] is not None

    def _richtig(self, z: QuizZustand) -> list[list[bool | None]]:
        """Je Platz und Frage. Die Schätzung erst, wenn beide fertig sind."""
        beide = self._fertig(z, 1) and self._fertig(z, 2)
        tabelle: list[list[bool | None]] = []
        for platz in (0, 1):
            zeile: list[bool | None] = []
            for i, g in enumerate(z.fragen):
                if i >= len(z.antworten[platz]):
                    zeile.append(None)
                    continue
                eigen = z.antworten[platz][i]
                wert = _richtig(g, eigen)
                if wert is None and beide and eigen.zahl is not None:
                    loesung = g.loesung.zahl or 0
                    andere = z.antworten[1 - platz][i].zahl
                    wert = andere is None or abs(eigen.zahl - loesung) <= abs(andere - loesung)
                zeile.append(wert)
            tabelle.append(zeile)
        return tabelle

    def _punkte(self, z: QuizZustand) -> list[int]:
        return [sum(1 for r in zeile if r) for zeile in self._richtig(z)]

    def _dauer(self, z: QuizZustand, sitz: int) -> int | None:
        start, ende = z.start[sitz - 1], z.ende[sitz - 1]
        if start is None or ende is None:
            return None
        return round((ende - start).total_seconds())

    def tagesteil(self, zustand: QuizZustand, sitz: int) -> dict[str, Any] | None:
        i = sitz - 1
        if zustand.start[i] is None:
            return None
        return QuizTeil(
            start=zustand.start[i], ende=zustand.ende[i], antworten=zustand.antworten[i]
        ).model_dump(mode="json")

    def mit_tagesteil(
        self, zustand: QuizZustand, sitz: int, teil: Mapping[str, Any]
    ) -> QuizZustand:
        t = QuizTeil.model_validate(teil)
        z = zustand.model_copy(deep=True)
        i = sitz - 1
        z.start[i], z.ende[i], z.antworten[i] = t.start, t.ende, t.antworten
        return z

    def tageswerte(
        self, teile: Mapping[str, Mapping[str, Any]], raetsel: Callable[[], QuizZustand]
    ) -> dict[str, Tageswert]:
        """Die Schätzfrage gegen alle: Den Punkt bekommt, wer von allen, die
        fertig sind, am nächsten dran ist - bei gleichem Abstand jeder davon."""
        z = raetsel()
        gelesen = {n: QuizTeil.model_validate(t) for n, t in teile.items()}
        fertig = {n: t for n, t in gelesen.items() if t.start and t.ende}
        naechste: dict[int, float] = {}
        for i, g in enumerate(z.fragen):
            if g.typ != "schaetzung":
                continue
            geschaetzt = [t.antworten[i].zahl for t in fertig.values() if i < len(t.antworten)]
            abstaende = [abs(x - (g.loesung.zahl or 0)) for x in geschaetzt if x is not None]
            if abstaende:
                naechste[i] = min(abstaende)
        werte: dict[str, Tageswert] = {}
        for name, t in gelesen.items():
            if t.start is None:
                werte[name] = Tageswert(fertig=False, text="noch nicht gespielt")
                continue
            if t.ende is None:
                werte[name] = Tageswert(fertig=False, text="spielt noch")
                continue
            richtig = 0
            for i, g in enumerate(z.fragen):
                if i >= len(t.antworten):
                    continue
                a = t.antworten[i]
                wert = _richtig(g, a)
                if wert is None and a.zahl is not None and i in naechste:
                    wert = abs(a.zahl - (g.loesung.zahl or 0)) <= naechste[i]
                richtig += bool(wert)
            sekunden = (t.ende - t.start).total_seconds()
            werte[name] = Tageswert(
                fertig=True,
                geschafft=True,
                fehler=len(z.fragen) - richtig,
                sekunden=sekunden,
                text=f"{richtig} von {len(z.fragen)} richtig · {dauer(sekunden)}",
            )
        return werte

    def ergebnis(self, zustand: QuizZustand) -> Ergebnis | None:
        if not (self._fertig(zustand, 1) and self._fertig(zustand, 2)):
            return None
        a, b = self._punkte(zustand)
        zeit_a, zeit_b = self._dauer(zustand, 1) or 0, self._dauer(zustand, 2) or 0
        if a != b:
            return Ergebnis(
                gewinner=1 if a > b else 2, grund=f"{max(a, b)} gegen {min(a, b)} richtig"
            )
        zeiten = f"{dauer(zeit_a)} gegen {dauer(zeit_b)}"
        if zeit_a == zeit_b:
            return Ergebnis(gewinner=None, grund=f"{a} gegen {b} richtig, gleich schnell")
        return Ergebnis(
            gewinner=1 if zeit_a < zeit_b else 2,
            grund=f"{a} gegen {b} richtig - {zeiten}",
        )

    def am_zug(self, zustand: QuizZustand) -> frozenset[int]:
        return frozenset(s for s in (1, 2) if not self._fertig(zustand, s))

    def ziehen(
        self, zustand: QuizZustand, sitz: int, zug: Mapping[str, Any], zufall: random.Random
    ) -> QuizZustand:
        if sitz not in (1, 2):
            raise Regelverstoss("Du spielst bei dieser Partie nicht mit.")
        roh = zug.get("jetzt")
        if not isinstance(roh, str):
            raise Regelverstoss("Ohne Uhr geht es nicht.")
        jetzt = dt.datetime.fromisoformat(roh)
        try:
            gelesen = _ZUG.validate_python({k: v for k, v in zug.items() if k != "jetzt"})
        except ValidationError as fehler:
            raise Regelverstoss("Diese Antwort passt nicht zur Frage.") from fehler
        if self._fertig(zustand, sitz):
            raise Regelverstoss("Du bist schon fertig - jetzt ist der andere dran.")
        z = zustand.model_copy(deep=True)
        i = sitz - 1
        if isinstance(gelesen, LosZug):
            if z.start[i] is not None:
                raise Regelverstoss("Deine Uhr läuft schon.")
            z.start[i] = jetzt
            return z
        if z.start[i] is None:
            raise Regelverstoss("Erst auf Los tippen - dann läuft deine Uhr.")
        offen = len(z.antworten[i])
        if gelesen.nummer != offen + 1:
            raise Regelverstoss("Diese Frage hast du schon beantwortet.")
        _pruefe_antwort(z.fragen[offen], gelesen.antwort)
        z.antworten[i].append(gelesen.antwort)
        if len(z.antworten[i]) == len(z.fragen):
            z.ende[i] = jetzt
        return z

    def sicht(self, zustand: QuizZustand, sitz: int | None) -> QuizTagSicht:
        z = zustand
        anzahl = len(z.fragen)
        stand: list[Literal["offen", "laeuft", "fertig"]] = [
            "fertig" if z.ende[p] else "laeuft" if z.start[p] else "offen" for p in (0, 1)
        ]
        beide = stand == ["fertig", "fertig"]
        frage = None
        auswertung: list[Rueckblick] = []
        if sitz in (1, 2):
            i = sitz - 1
            if stand[i] == "laeuft":
                n = len(z.antworten[i])
                frage = _sicht(z.fragen[n], n + 1, anzahl, mit_loesung=False)
            if stand[i] == "fertig":
                richtig = self._richtig(z)
                for n, g in enumerate(z.fragen):
                    auswertung.append(
                        Rueckblick(
                            frage=_sicht(g, n + 1, anzahl, mit_loesung=True),
                            meine=antwort_text(g, z.antworten[i][n]),
                            richtig=richtig[i][n],
                            andere=antwort_text(g, z.antworten[1 - i][n]) if beide else None,
                            andere_richtig=richtig[1 - i][n] if beide else None,
                        )
                    )
        return QuizTagSicht(
            quelle=z.quelle,
            anzahl=anzahl,
            stand=stand,
            start=z.start[sitz - 1] if sitz in (1, 2) else None,
            dauer=[self._dauer(z, 1), self._dauer(z, 2)],
            frage=frage,
            punkte=self._punkte(z) if beide else None,
            auswertung=auswertung,
            am_zug=sorted(self.am_zug(z)),
        )


QUIZTAG = Quiztag()
