"""Fachlogik des Vorkochens. Rein: keine Datenbank, kein Netz, kein ``await``.

Gekocht wird in Bausteinen. Eine Box fuer die Person mit dem Baukasten ist
Eiweiss + Beilage + Gemuese + Sosse; aus wenigen Bausteinen entstehen so viele
verschiedene Boxen. Wer eigene Gerichte isst, bekommt ganze Rezepte in
Portionen.

Gerechnet wird mit gekochtem Gewicht: Gewogen und eingefuellt wird, was aus dem
Topf kommt. Nahrwerte stehen im BLS aber je 100 g roh. Der Ertrag eines
Rezepts (gekocht / roh) verbindet beides - geschaetzt, bis jemand wiegt.

Nur Bewaehrtes fuellt die Woche. Neues wird erst in zwei Boxen probiert
(``PROBE_BOXEN``), damit niemand eine ganze Woche lang ein schlechtes Essen
testen muss.
"""

from __future__ import annotations

import datetime as dt
import itertools
import math
import random
from collections import Counter, defaultdict
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, field, replace
from typing import Literal, get_args

from homepi_core import ServiceError

Art = Literal["eiweiss", "beilage", "gemuese", "sosse", "gericht"]
ARTEN: tuple[Art, ...] = get_args(Art)
BAUKASTEN: tuple[Art, ...] = ("eiweiss", "beilage", "gemuese", "sosse")
ARTNAME: dict[Art, str] = {
    "eiweiss": "Eiweiß",
    "beilage": "Beilage",
    "gemuese": "Gemüse",
    "sosse": "Soße",
    "gericht": "Gericht",
}

Status = Literal["neu", "probe", "bewaehrt", "verworfen"]
STATUS: tuple[Status, ...] = get_args(Status)

Geraet = Literal[
    "ofen", "herd", "schnellkochtopf", "airfryer", "mixer", "mikrowelle", "wasserkocher", "hand"
]
GERAETE: tuple[Geraet, ...] = get_args(Geraet)

Essweise = Literal["baukasten", "gerichte"]

#: So viele verschiedene Bausteine je Art und Woche.
BAUKASTEN_ANZAHL: dict[Art, int] = {"eiweiss": 2, "beilage": 2, "gemuese": 2, "sosse": 4}
#: So viele verschiedene Gerichte je Woche, wenn nichts probiert wird.
GERICHTE_ANZAHL = 2
#: Gekocht, je Box. Gemuese und Sosse sind fest, Eiweiss und Beilage richten
#: sich nach dem Ziel.
GEMUESE_G = 150
SOSSE_G = 50
#: Was noch eine Mahlzeit ist und kein Unfall beim Rechnen.
EIWEISS_G = (100, 350)
BEILAGE_G = (80, 600)
#: Ohne Ziel: eine normale Portion.
OHNE_ZIEL_G = {"eiweiss": 150, "beilage": 200}
#: Wo etwas Neues probiert wird.
PROBE_BOXEN = 2
PROBE_PORTIONEN = 2
#: Hoechstens so viel Neues in einer Woche, je Person.
PROBEN_JE_WOCHE = 2
#: Lebensmittel in Deutschland, ermaessigter Satz.
MWST = 0.07


# --- Grunddaten --------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class Naehrwerte:
    """Je 100 g, je Gramm oder absolut - was gemeint ist, sagt die Stelle."""

    kcal: float = 0.0
    eiweiss: float = 0.0
    fett: float = 0.0
    kh: float = 0.0

    def mal(self, faktor: float) -> Naehrwerte:
        return Naehrwerte(
            self.kcal * faktor, self.eiweiss * faktor, self.fett * faktor, self.kh * faktor
        )

    def __add__(self, andere: Naehrwerte) -> Naehrwerte:
        return Naehrwerte(
            self.kcal + andere.kcal,
            self.eiweiss + andere.eiweiss,
            self.fett + andere.fett,
            self.kh + andere.kh,
        )


NULL = Naehrwerte()


@dataclass(frozen=True, slots=True)
class Zutat:
    id: str
    name: str
    #: Je 100 g roh. ``None``: noch keinem Lebensmittel zugeordnet.
    naehrwerte: Naehrwerte | None
    packung_g: int | None = None
    packung_preis: float | None = None
    preis_netto: bool = False
    #: Salz, Oel, Gewuerze: steht nicht von selbst auf der Einkaufsliste.
    vorrat: bool = False


@dataclass(frozen=True, slots=True)
class RezeptZutat:
    zutat: str
    gramm: float


@dataclass(frozen=True, slots=True)
class Schritt:
    text: str
    geraet: Geraet
    #: Haende am Topf.
    aktiv_min: int
    #: Laeuft von selbst: Ofen, Schnellkochtopf, Ziehen lassen.
    passiv_min: int = 0
    temperatur: int | None = None


@dataclass(frozen=True, slots=True)
class Rezept:
    id: str
    name: str
    art: Art
    kueche: str
    status: Status
    #: Fuer so viele Portionen sind die Mengen gedacht.
    portionen: int
    #: Gekochtes Gewicht durch rohes.
    ertrag_faktor: float
    zutaten: list[RezeptZutat]
    schritte: list[Schritt]

    @property
    def roh_g(self) -> float:
        return sum(z.gramm for z in self.zutaten)

    @property
    def gekocht_g(self) -> float:
        return self.roh_g * self.ertrag_faktor


@dataclass(frozen=True, slots=True)
class Person:
    name: str
    art: Essweise
    #: Boxen bzw. Portionen je Woche.
    portionen: int
    #: Ziel je Box. ``None``: normale Portionen.
    kcal: float | None = None
    eiweiss: float | None = None


# --- Naehrwerte und Preise ----------------------------------------------------------


def naehrwerte_je_g(rezept: Rezept, zutaten: Mapping[str, Zutat]) -> Naehrwerte | None:
    """Je Gramm gekocht. ``None``, sobald eine Zutat keine Werte hat - ausser
    Vorrat wie Gewuerze: Die stehen nicht im BLS und fallen nicht ins Gewicht."""
    summe = NULL
    for rz in rezept.zutaten:
        z = zutaten.get(rz.zutat)
        if z is not None and z.naehrwerte is None and z.vorrat:
            continue
        if z is None or z.naehrwerte is None:
            return None
        summe += z.naehrwerte.mal(rz.gramm / 100)
    gekocht = rezept.gekocht_g
    return summe.mal(1 / gekocht) if gekocht > 0 else None


def preis_je_g(zutat: Zutat) -> float | None:
    """Brutto. Grosshandelspreise stehen netto auf dem Schild."""
    if not zutat.packung_g or zutat.packung_preis is None:
        return None
    brutto = zutat.packung_preis * (1 + MWST) if zutat.preis_netto else zutat.packung_preis
    return brutto / zutat.packung_g


def kosten_fuer(
    rezept: Rezept, gekocht_g: float, zutaten: Mapping[str, Zutat]
) -> tuple[float, bool]:
    """Was ``gekocht_g`` dieses Rezepts kosten. Dazu: fehlt ein Preis?"""
    if rezept.gekocht_g <= 0:
        return 0.0, True
    anteil = gekocht_g / rezept.gekocht_g
    summe, fehlt = 0.0, False
    for rz in rezept.zutaten:
        z = zutaten.get(rz.zutat)
        preis = preis_je_g(z) if z is not None else None
        if preis is None:
            # Vorrat wie Salz faellt nicht ins Gewicht, alles andere schon.
            fehlt = fehlt or z is None or not z.vorrat
            continue
        summe += rz.gramm * anteil * preis
    return summe, fehlt


def wochenbudget(monat: float) -> float:
    return monat * 12 / 52


# --- Portionen ----------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class Portion:
    gramm: dict[Art, float]
    naehrwerte: Naehrwerte | None
    kosten: float
    preise_fehlen: bool


def _auf5(gramm: float) -> float:
    return float(round(gramm / 5) * 5)


def _klemme(wert: float, grenzen: tuple[int, int]) -> float:
    return min(max(wert, grenzen[0]), grenzen[1])


def portioniere(
    teile: Mapping[Art, Rezept], person: Person, zutaten: Mapping[str, Zutat]
) -> Portion:
    """Gramm je Baustein, damit die Box Kalorien und Eiweiss trifft.

    Gemuese und Sosse sind fest. Fuer Eiweiss und Beilage bleiben zwei
    Gleichungen mit zwei Unbekannten; liegt die Loesung ausserhalb dessen, was
    noch eine Mahlzeit ist, gilt die Grenze und das Ziel wird verfehlt -
    sichtbar an den Naehrwerten der Box.
    """
    je_g = {art: naehrwerte_je_g(r, zutaten) for art, r in teile.items()}
    gramm: dict[Art, float] = {"gemuese": GEMUESE_G, "sosse": SOSSE_G}
    e, b = je_g.get("eiweiss"), je_g.get("beilage")
    fest = NULL
    for art in ("gemuese", "sosse"):
        fest_je_g = je_g.get(art)
        if fest_je_g is not None:
            fest += fest_je_g.mal(gramm[art])

    if person.kcal is None or person.eiweiss is None or e is None or b is None:
        menge_e, menge_b = float(OHNE_ZIEL_G["eiweiss"]), float(OHNE_ZIEL_G["beilage"])
    else:
        p_rest, k_rest = person.eiweiss - fest.eiweiss, person.kcal - fest.kcal
        det = e.eiweiss * b.kcal - b.eiweiss * e.kcal
        if abs(det) > 1e-9:
            menge_e = (p_rest * b.kcal - b.eiweiss * k_rest) / det
        else:
            menge_e = p_rest / e.eiweiss if e.eiweiss > 0 else OHNE_ZIEL_G["eiweiss"]
        menge_e = _klemme(menge_e, EIWEISS_G)
        menge_b = (k_rest - e.kcal * menge_e) / b.kcal if b.kcal > 0 else OHNE_ZIEL_G["beilage"]
        menge_b = _klemme(menge_b, BEILAGE_G)
    gramm["eiweiss"], gramm["beilage"] = _auf5(menge_e), _auf5(menge_b)

    werte: Naehrwerte | None = NULL
    kosten, fehlt = 0.0, False
    for art, rezept in teile.items():
        g = gramm[art]
        teilwerte = je_g[art]
        werte = None if werte is None or teilwerte is None else werte + teilwerte.mal(g)
        k, f = kosten_fuer(rezept, g, zutaten)
        kosten, fehlt = kosten + k, fehlt or f
    return Portion(
        gramm={a: gramm[a] for a in teile}, naehrwerte=werte, kosten=kosten, preise_fehlen=fehlt
    )


# --- Wochenplan ---------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class Luecke:
    """Fuer diese Person fehlt Bewaehrtes dieser Art."""

    person: str
    art: Art


@dataclass(frozen=True, slots=True)
class Box:
    person: str
    teile: dict[Art, str]
    probe: bool
    gramm: dict[Art, float]
    naehrwerte: Naehrwerte | None
    kosten: float
    preise_fehlen: bool


@dataclass(frozen=True, slots=True)
class Gericht:
    person: str
    rezept: str
    portionen: int
    probe: bool
    #: Je Portion.
    naehrwerte: Naehrwerte | None
    kosten: float
    preise_fehlen: bool


@dataclass(frozen=True, slots=True)
class Plan:
    boxen: list[Box] = field(default_factory=list)
    gerichte: list[Gericht] = field(default_factory=list)
    luecken: list[Luecke] = field(default_factory=list)
    #: Person -> Art -> gewaehlte Rezepte, in dieser Reihenfolge.
    auswahl: dict[str, dict[Art, list[str]]] = field(default_factory=dict)


def _zuletzt(rezept: str, verlauf: Sequence[set[str]]) -> int:
    """Wie viele Wochen es her ist; nie Gekochtes zuerst."""
    for woche, gekocht in enumerate(verlauf):
        if rezept in gekocht:
            return woche
    return len(verlauf) + 1


def _waehle(
    kandidaten: Sequence[Rezept],
    anzahl: int,
    verlauf: Sequence[set[str]],
    zufall: random.Random,
    bevorzugt: set[str] = frozenset(),  # type: ignore[assignment]
    zutaten_bevorzugt: set[str] = frozenset(),  # type: ignore[assignment]
) -> list[Rezept]:
    """Lange nicht Gekochtes zuerst, verschiedene Kuechen, sonst Zufall."""
    gemischt = list(kandidaten)
    zufall.shuffle(gemischt)
    gemischt.sort(
        key=lambda r: (
            r.id not in bevorzugt,
            -_zuletzt(r.id, verlauf),
            -len({z.zutat for z in r.zutaten} & zutaten_bevorzugt),
        )
    )
    gewaehlt: list[Rezept] = []
    for r in gemischt:
        if len(gewaehlt) < anzahl and r.kueche not in {g.kueche for g in gewaehlt}:
            gewaehlt.append(r)
    for r in gemischt:
        if len(gewaehlt) < anzahl and r not in gewaehlt:
            gewaehlt.append(r)
    return gewaehlt


def _kombiniere(
    auswahl: Mapping[Art, Sequence[str]], anzahl: int, zufall: random.Random
) -> list[dict[Art, str]]:
    """``anzahl`` Boxen, moeglichst verschieden, und zwei am Tag mit
    verschiedenem Eiweiss."""
    alle = [
        dict(zip(BAUKASTEN, k, strict=True))
        for k in itertools.product(*(auswahl[a] for a in BAUKASTEN))
    ]
    zufall.shuffle(alle)
    benutzt: Counter[tuple[Art, str]] = Counter()
    boxen: list[dict[Art, str]] = []
    while len(boxen) < anzahl:
        frei = [k for k in alle if k not in boxen] or alle
        beste = min(frei, key=lambda k: sum(benutzt[(a, k[a])] for a in BAUKASTEN))
        boxen.append(beste)
        benutzt.update((a, beste[a]) for a in BAUKASTEN)
    # Reissverschluss ueber das Eiweiss: Box 1 und 2 eines Tages unterscheiden sich.
    reihen: dict[str, list[dict[Art, str]]] = {}
    for box in boxen:
        reihen.setdefault(box["eiweiss"], []).append(box)
    geordnet: list[dict[Art, str]] = []
    while any(reihen.values()):
        for eiweiss in sorted(reihen, key=lambda e: -len(reihen[e])):
            if reihen[eiweiss]:
                geordnet.append(reihen[eiweiss].pop(0))
    return geordnet


def _probestellen(anzahl: int, schon: set[int]) -> list[int]:
    """Verteilt ueber die Woche, nicht zwei an einem Tag."""
    stellen: list[int] = []
    schritt = max(1, anzahl // PROBE_BOXEN)
    for start in range(anzahl):
        for i in range(start, anzahl, schritt):
            if i not in schon and i not in stellen and len(stellen) < PROBE_BOXEN:
                stellen.append(i)
        if len(stellen) == PROBE_BOXEN:
            break
    return stellen


def _plane_baukasten(
    person: Person,
    bibliothek: Sequence[Rezept],
    zutaten: Mapping[str, Zutat],
    verlauf: Sequence[set[str]],
    zufall: int,
    ohne: set[str],
) -> tuple[list[Box], list[Luecke], dict[Art, list[str]]]:
    nach_id = {r.id: r for r in bibliothek}
    auswahl: dict[Art, list[str]] = {}
    luecken: list[Luecke] = []
    for art in BAUKASTEN:
        bewaehrt = [r for r in bibliothek if r.art == art and r.status == "bewaehrt"]
        frei = [r for r in bewaehrt if r.id not in ohne] or bewaehrt
        if not frei:
            luecken.append(Luecke(person.name, art))
            continue
        rng = random.Random(f"{zufall}/{person.name}/{art}")
        auswahl[art] = [r.id for r in _waehle(frei, BAUKASTEN_ANZAHL[art], verlauf, rng)]
    if luecken:
        return [], luecken, auswahl

    rng = random.Random(f"{zufall}/{person.name}/boxen")
    kombis = _kombiniere(auswahl, person.portionen, rng)
    probe_an: dict[int, tuple[Art, str]] = {}
    proben = [r for r in bibliothek if r.art in BAUKASTEN and r.status == "probe"]
    for probe in proben[:PROBEN_JE_WOCHE]:
        for stelle in _probestellen(len(kombis), set(probe_an)):
            probe_an[stelle] = (probe.art, probe.id)
    boxen: list[Box] = []
    for i, kombi in enumerate(kombis):
        teile = dict(kombi)
        if i in probe_an:
            art, rid = probe_an[i]
            teile[art] = rid
        portion = portioniere({a: nach_id[teile[a]] for a in BAUKASTEN}, person, zutaten)
        boxen.append(
            Box(
                person=person.name,
                teile=teile,
                probe=i in probe_an,
                gramm=portion.gramm,
                naehrwerte=portion.naehrwerte,
                kosten=portion.kosten,
                preise_fehlen=portion.preise_fehlen,
            )
        )
    return boxen, [], auswahl


def _verteile(gesamt: int, teile: int) -> list[int]:
    """5 auf 2 -> [3, 2]."""
    return [gesamt // teile + (i < gesamt % teile) for i in range(teile)]


def _gericht(
    person: Person, rezept: Rezept, portionen: int, probe: bool, zutaten: Mapping[str, Zutat]
) -> Gericht:
    je_portion = rezept.gekocht_g / max(rezept.portionen, 1)
    je_g = naehrwerte_je_g(rezept, zutaten)
    kosten, fehlt = kosten_fuer(rezept, je_portion, zutaten)
    return Gericht(
        person=person.name,
        rezept=rezept.id,
        portionen=portionen,
        probe=probe,
        naehrwerte=je_g.mal(je_portion) if je_g is not None else None,
        kosten=kosten,
        preise_fehlen=fehlt,
    )


def _plane_gerichte(
    person: Person,
    bibliothek: Sequence[Rezept],
    zutaten: Mapping[str, Zutat],
    verlauf: Sequence[set[str]],
    zufall: int,
    ohne: set[str],
    gemeinsam: set[str],
) -> tuple[list[Gericht], list[Luecke], list[str]]:
    proben = [r for r in bibliothek if r.art == "gericht" and r.status == "probe"][:1]
    bewaehrt = [r for r in bibliothek if r.art == "gericht" and r.status == "bewaehrt"]
    frei = [r for r in bewaehrt if r.id not in ohne] or bewaehrt
    rest = person.portionen - PROBE_PORTIONEN * len(proben)
    if not frei and not proben:
        return [], [Luecke(person.name, "gericht")], []
    gerichte = [_gericht(person, p, PROBE_PORTIONEN, True, zutaten) for p in proben]
    if frei and rest > 0:
        anzahl = max(1, GERICHTE_ANZAHL - len(proben))
        rng = random.Random(f"{zufall}/{person.name}/gerichte")
        gewaehlt = _waehle(frei, anzahl, verlauf, rng, zutaten_bevorzugt=gemeinsam)
        for r, n in zip(gewaehlt, _verteile(rest, len(gewaehlt)), strict=True):
            if n > 0:
                gerichte.append(_gericht(person, r, n, False, zutaten))
    return gerichte, [], [g.rezept for g in gerichte]


def plane(
    bibliothek: Sequence[Rezept],
    zutaten: Mapping[str, Zutat],
    personen: Sequence[Person],
    *,
    verlauf: Sequence[set[str]],
    zufall: int,
    ohne: Iterable[str] = (),
) -> Plan:
    """Der Plan einer Woche. Gleiche Eingabe, gleicher Plan.

    ``verlauf``: die Rezepte der vergangenen Wochen, die juengste zuerst.
    ``ohne``: diese Rezepte bitte nicht - so tauscht man einen Baustein aus.
    """
    ohne_ = set(ohne)
    plan = Plan()
    gemeinsam: set[str] = set()
    for person in sorted(personen, key=lambda p: p.art != "baukasten"):
        if person.art == "baukasten":
            boxen, luecken, auswahl = _plane_baukasten(
                person, bibliothek, zutaten, verlauf, zufall, ohne_
            )
            plan.boxen.extend(boxen)
            plan.luecken.extend(luecken)
            plan.auswahl[person.name] = auswahl
            nach_id = {r.id: r for r in bibliothek}
            gemeinsam |= {
                z.zutat for ids in auswahl.values() for i in ids for z in nach_id[i].zutaten
            }
        else:
            gerichte, luecken, ids = _plane_gerichte(
                person, bibliothek, zutaten, verlauf, zufall, ohne_, gemeinsam
            )
            plan.gerichte.extend(gerichte)
            plan.luecken.extend(luecken)
            plan.auswahl[person.name] = {"gericht": ids}
    return plan


def rezepte_im_plan(plan: Plan) -> set[str]:
    return {i for b in plan.boxen for i in b.teile.values()} | {g.rezept for g in plan.gerichte}


# --- Mengen und Einkauf --------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class Menge:
    """Was von einem Rezept gekocht wird."""

    rezept: str
    art: Art
    gramm_gekocht: float
    #: Vielfaches der Rezeptmengen.
    faktor: float
    roh: dict[str, float]


def mengen(plan: Plan, rezepte: Mapping[str, Rezept]) -> list[Menge]:
    gekocht: defaultdict[str, float] = defaultdict(float)
    for box in plan.boxen:
        for art, rid in box.teile.items():
            gekocht[rid] += box.gramm[art]
    for g in plan.gerichte:
        r = rezepte[g.rezept]
        gekocht[g.rezept] += r.gekocht_g * g.portionen / max(r.portionen, 1)
    ergebnis = []
    for rid, gramm in gekocht.items():
        r = rezepte[rid]
        faktor = gramm / r.gekocht_g if r.gekocht_g > 0 else 0.0
        roh: defaultdict[str, float] = defaultdict(float)
        for rz in r.zutaten:
            roh[rz.zutat] += rz.gramm * faktor
        ergebnis.append(Menge(rid, r.art, gramm, faktor, dict(roh)))
    return sorted(ergebnis, key=lambda m: (ARTEN.index(m.art), m.rezept))


def bedarf(mengen_: Iterable[Menge]) -> dict[str, float]:
    summe: Counter[str] = Counter()
    for m in mengen_:
        summe.update(m.roh)
    return dict(summe)


@dataclass(frozen=True, slots=True)
class Posten:
    zutat: str
    name: str
    gramm: float
    packungen: int
    #: So steht es auf der Einkaufsliste.
    text: str
    #: Brutto, fuer ganze Packungen. ``None``: Preis unbekannt.
    kosten: float | None
    vorrat: bool


def menge_lesbar(gramm: float) -> str:
    """Aufgerundet, damit es reicht: 45 -> 50 g, 1240 -> 1,25 kg."""
    if gramm < 1000:
        return f"{math.ceil(gramm / 10) * 10} g"
    kg = math.ceil(gramm / 50) * 50 / 1000
    return f"{kg:.2f}".rstrip("0").rstrip(".").replace(".", ",") + " kg"


def einkauf(bedarf_: Mapping[str, float], zutaten: Mapping[str, Zutat]) -> list[Posten]:
    posten = []
    for zid, gramm in bedarf_.items():
        z = zutaten[zid]
        if z.packung_g:
            packungen = max(1, math.ceil(gramm / z.packung_g - 1e-9))
            text = f"{z.name} {menge_lesbar(z.packung_g)}"
            preis = preis_je_g(z)
            kosten = packungen * z.packung_g * preis if preis is not None else None
        else:
            packungen, text, kosten = 1, f"{z.name} {menge_lesbar(gramm)}", None
        posten.append(Posten(zid, z.name, gramm, packungen, text[:100], kosten, z.vorrat))
    return sorted(posten, key=lambda p: (p.vorrat, p.name.casefold()))


# --- Gewogen, bewertet, Woche ---------------------------------------------------------


def ertrag(rezept: Rezept, *, roh_g: float, gewogen_g: float | None) -> float:
    """Wer gewogen hat, weiss es genau."""
    if gewogen_g is None or roh_g <= 0:
        return rezept.ertrag_faktor
    return gewogen_g / roh_g


def gelernter_ertrag(bisher: float, gemessen: float) -> float:
    """Nicht einfach ersetzen: Ein verkochter Reis soll nicht fuer immer gelten."""
    return (bisher + gemessen) / 2


def mit_ertrag(rezept: Rezept, faktor: float) -> Rezept:
    return replace(rezept, ertrag_faktor=faktor)


def nach_bewertung(status: Status, gut: bool, *, schlechte_bisher: int = 0) -> Status:
    """Probiertes wird bewaehrt oder verworfen. Bewaehrtes faellt erst beim
    zweiten Daumen nach unten - ein schlechter Tag ist kein Urteil."""
    if gut:
        return "bewaehrt"
    if status == "bewaehrt" and schlechte_bisher < 1:
        return "bewaehrt"
    return "verworfen"


def naechster_kochtag(heute: dt.date, *, kochtag: int) -> dt.date:
    """``kochtag``: 0 = Montag ... 6 = Sonntag. Heute zaehlt mit."""
    return heute + dt.timedelta(days=(kochtag - heute.weekday()) % 7)


# --- Fehler --------------------------------------------------------------------------


class Unbekannt(ServiceError):
    status = 404
    title = "Nicht gefunden"


class Unpassend(ServiceError):
    status = 409
    title = "Passt gerade nicht"


#: Woran man Vorrat erkennt, den man nicht jede Woche kauft.
_VORRAT = (
    "salz",
    "pfeffer",
    "öl",
    "gewürz",
    "pulver",
    "gemahlen",
    "getrocknet",
    "essig",
    "wasser",
    "brühe",
    "zucker",
    "backpulver",
    "senf",
    "chili",
    "kreuzkümmel",
    "kurkuma",
    "zimt",
    "oregano",
    "thymian",
    "paprikapulver",
    "garam",
    "masala",
    "sojaso",
    "honig",
)


def ist_vorrat(name: str) -> bool:
    """Nur eine Voreinstellung fuer neue Zutaten; aendern laesst sie sich an der Zutat."""
    klein = name.casefold()
    return any(w in klein for w in _VORRAT)


def neue_zutat_gramm(gramm: float) -> float:
    return round(gramm, 1)


@dataclass(frozen=True, slots=True)
class PlanKopf:
    kochtag: dt.date
    status: str


def aktiver_plan(plaene: Sequence[PlanKopf], *, naechster: dt.date) -> dt.date:
    """Welche Woche vorn steht: eine eingekaufte, noch nicht gekochte zuerst,
    sonst die naechste."""
    offen = [p.kochtag for p in plaene if p.status == "einkauf"]
    return min(offen) if offen else naechster


def gekochte_woche(plaene: Sequence[PlanKopf], *, heute: dt.date) -> dt.date | None:
    """Die Woche, aus der gerade gegessen wird. Wer frueher kocht als geplant,
    isst auch frueher daraus."""
    gekocht = [p.kochtag for p in plaene if p.status == "gekocht" and (heute - p.kochtag).days < 7]
    return max(gekocht, default=None)
