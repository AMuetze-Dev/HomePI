"""Entschärfen.

Zusammen gegen die Uhr, mit getrenntem Wissen: Einer hat das **Gerät** vor
sich - Drähte, ein Wortschloss, eine Reihe Schalter -, der andere das
**Handbuch**, das sagt, was zu tun ist. Keiner sieht, was der andere sieht;
nur im Gespräch kommt ihr durch.

Drei Module, fünf Minuten, drei Fehler. Das Handbuch ist je Partie neu
gemischt - wer es einmal auswendig kann, hat beim nächsten Mal nichts davon.
Wer das Gerät hat, wechselt mit jeder Partie.

Die Uhr: Das Spiel ist rein und kennt keine Zeit. Der Dienst gibt jedem Zug
den Zeitpunkt mit (``zeitgebunden``), und wer nach Ablauf noch zieht, findet
das Gerät schon explodiert. Läuft die Zeit ab, ohne dass jemand zieht, meldet
die Oberfläche das mit dem Zug ``zeit`` - der Server prüft selbst nach.
"""

from __future__ import annotations

import datetime as dt
import random
from collections import Counter
from collections.abc import Mapping
from typing import Any, ClassVar, Literal

from pydantic import BaseModel, Field, TypeAdapter

from . import Ergebnis, Regelverstoss, Spiel, lies_zug

MINUTEN = 5
FEHLER = 3
DRAHTFARBEN = ("rot", "blau", "gelb", "weiß", "schwarz")
#: Klingen gleich, schreiben sich anders - das Wortschloss lebt davon.
WOERTER = ("SAITE", "SEITE", "MEER", "MEHR", "LEERE", "LEHRE", "WAHR", "WAR", "MALEN", "MAHLEN")
LAMPEN = ("rot", "grün", "blau", "gelb")
SCHALTER = 5

DRAHTREGELN: tuple[tuple[int, tuple[str, ...]], ...] = (
    (
        3,
        (
            "Haben alle drei verschiedene Farben: den mittleren.",
            "Kommt eine Farbe nur einmal vor: genau diesen.",
            "Sonst den ersten.",
        ),
    ),
    (
        4,
        (
            "Gibt es genau einen gelben: den gelben.",
            "Ist der erste schwarz: den letzten.",
            "Sonst den zweiten.",
        ),
    ),
    (
        5,
        (
            "Endet die Seriennummer gerade: den vierten.",
            "Gibt es mehr blaue als rote: den ersten blauen.",
            "Sonst den dritten.",
        ),
    ),
    (
        6,
        (
            "Gibt es keinen weißen: den fünften.",
            "Gibt es genau zwei schwarze: den zweiten schwarzen.",
            "Sonst den letzten.",
        ),
    ),
)


def _gerade(seriennummer: str) -> bool:
    return int(seriennummer[-1]) % 2 == 0


def richtiger_draht(draehte: list[str], seriennummer: str) -> int:
    """Welcher Draht nach dem Handbuch durchgeschnitten wird (ab 0)."""
    zahl = Counter(draehte)
    match len(draehte):
        case 3:
            if len(zahl) == 3:
                return 1
            if len(zahl) == 2:
                return next(i for i, d in enumerate(draehte) if zahl[d] == 1)
            return 0
        case 4:
            if zahl["gelb"] == 1:
                return draehte.index("gelb")
            return 3 if draehte[0] == "schwarz" else 1
        case 5:
            if _gerade(seriennummer):
                return 3
            if zahl["blau"] > zahl["rot"]:
                return draehte.index("blau")
            return 2
        case _:
            if zahl["weiß"] == 0:
                return 4
            if zahl["schwarz"] == 2:
                return [i for i, d in enumerate(draehte) if d == "schwarz"][1]
            return 5


class Modul(BaseModel):
    art: Literal["draehte", "wort", "schalter"]
    draehte: list[str] = []
    geschnitten: list[int] = []
    wort: str | None = None
    lampe: str | None = None
    stellung: list[bool] = []
    geloest: bool = False


class BombenZustand(BaseModel):
    seriennummer: str
    module: list[Modul]
    #: Das Handbuch dieser Partie: Wort -> Zahl, Lampe -> [gerade, ungerade].
    woerter: dict[str, int]
    muster: dict[str, list[list[bool]]]
    #: Wer das Gerät hat.
    geraet: int
    beginner: int
    beginn: dt.datetime | None = None
    fehler: int = 0
    ende: Literal["entschaerft", "explodiert", "aufgeloest"] | None = None
    grund: str | None = None


class StartZug(BaseModel):
    art: Literal["start", "zeit"]
    jetzt: dt.datetime


class SchneidenZug(BaseModel):
    art: Literal["schneiden"]
    modul: int = Field(ge=0)
    draht: int = Field(ge=0)
    jetzt: dt.datetime


class EinstellenZug(BaseModel):
    art: Literal["einstellen"]
    modul: int = Field(ge=0)
    zahl: int = Field(ge=0, le=9)
    jetzt: dt.datetime


class SchaltenZug(BaseModel):
    art: Literal["schalten"]
    modul: int = Field(ge=0)
    stellung: list[bool] = Field(min_length=SCHALTER, max_length=SCHALTER)
    jetzt: dt.datetime


_ZUG: TypeAdapter[StartZug | SchneidenZug | EinstellenZug | SchaltenZug] = TypeAdapter(
    StartZug | SchneidenZug | EinstellenZug | SchaltenZug
)


class ModulSicht(BaseModel):
    art: Literal["draehte", "wort", "schalter"]
    geloest: bool
    #: Nur wer das Gerät hat (und am Ende alle), sieht, was darauf ist.
    draehte: list[str] | None = None
    geschnitten: list[int] | None = None
    wort: str | None = None
    lampe: str | None = None
    stellung: list[bool] | None = None


class Schaltermuster(BaseModel):
    lampe: str
    gerade: list[bool]
    ungerade: list[bool]


class Handbuch(BaseModel):
    draehte: list[tuple[int, list[str]]]
    woerter: list[tuple[str, int]]
    schalter: list[Schaltermuster]


class BombenSicht(BaseModel):
    spiel: Literal["entschaerfen"] = "entschaerfen"
    rolle: Literal["geraet", "handbuch"] | None
    geraet: int
    seriennummer: str | None
    module: list[ModulSicht]
    handbuch: Handbuch | None
    fehler: int
    fehler_max: int = FEHLER
    #: Wann die Uhr abläuft - ``None``, solange nicht gestartet ist.
    frist: dt.datetime | None
    sekunden: int = MINUTEN * 60
    ende: Literal["entschaerft", "explodiert", "aufgeloest"] | None
    #: Am Ende, je Modul in einem Satz, was richtig gewesen wäre.
    loesung: list[str] | None


def _frist(z: BombenZustand) -> dt.datetime | None:
    return z.beginn + dt.timedelta(minutes=MINUTEN) if z.beginn else None


def _richtig(z: BombenZustand, m: Modul) -> str:
    if m.art == "draehte":
        return f"Drähte: den {richtiger_draht(m.draehte, z.seriennummer) + 1}. schneiden"
    if m.art == "wort":
        return f"Wortschloss {m.wort}: {z.woerter[m.wort or '']}"
    stellung = z.muster[m.lampe or ""][0 if _gerade(z.seriennummer) else 1]
    zeichen = "".join("▲" if s else "▼" for s in stellung)
    return f"Schalter bei {m.lampe}er Lampe: {zeichen}"


def _modulsicht(m: Modul, sieht: bool) -> ModulSicht:
    if not sieht:
        return ModulSicht(art=m.art, geloest=m.geloest)
    draehte = m.art == "draehte"
    return ModulSicht(
        art=m.art,
        geloest=m.geloest,
        draehte=m.draehte if draehte else None,
        geschnitten=m.geschnitten if draehte else None,
        wort=m.wort,
        lampe=m.lampe,
        stellung=m.stellung if m.art == "schalter" else None,
    )


def _dauer(sekunden: float) -> str:
    ganz = int(sekunden)
    return f"{ganz // 60}:{ganz % 60:02d}"


class Entschaerfen(Spiel[BombenZustand]):
    kennung: ClassVar[str] = "entschaerfen"
    titel: ClassVar[str] = "Entschärfen"
    beschreibung: ClassVar[str] = "Gemeinsam: Einer hat das Gerät, der andere das Handbuch."
    gemeinsam: ClassVar[bool] = True
    zeitgebunden: ClassVar[bool] = True
    ziel: ClassVar[str] = "Gemeinsam drei Module entschärfen - in fünf Minuten, mit wenig Fehlern."
    ablauf: ClassVar[tuple[str, ...]] = (
        (
            "Einer sieht das Gerät, der andere das Handbuch. Zeigt euch die Handys nicht"
            " - redet miteinander!"
        ),
        (
            "Wer das Gerät hat, beschreibt, was zu sehen ist: Drähte, Wörter, Lampen,"
            " die Seriennummer."
        ),
        "Wer das Handbuch hat, sucht die passende Regel und sagt, was zu tun ist.",
        "Wenn ihr bereit seid, startet die Uhr. Drei Fehler oder fünf Minuten, und es knallt.",
        "Das Handbuch ist jedes Mal neu gemischt, und das Gerät wechselt mit jeder Partie.",
    )
    zustand_typ: ClassVar[type[BaseModel]] = BombenZustand

    def neu(self, beginner: int, zufall: random.Random) -> BombenZustand:
        zeichen = "ABCDEFGHKLMNPRSTUVWXZ23456789"
        serie = "".join(zufall.choice(zeichen) for _ in range(4)) + str(zufall.randint(0, 9))
        ziffern = list(range(10))
        zufall.shuffle(ziffern)
        woerter = dict(zip(WOERTER, ziffern, strict=True))
        muster = {
            lampe: [[zufall.random() < 0.5 for _ in range(SCHALTER)] for _ in range(2)]
            for lampe in LAMPEN
        }
        anzahl = zufall.randint(3, 6)
        module = [
            Modul(art="draehte", draehte=[zufall.choice(DRAHTFARBEN) for _ in range(anzahl)]),
            Modul(art="wort", wort=zufall.choice(WOERTER)),
            Modul(
                art="schalter",
                lampe=zufall.choice(LAMPEN),
                stellung=[zufall.random() < 0.5 for _ in range(SCHALTER)],
            ),
        ]
        zufall.shuffle(module)
        return BombenZustand(
            seriennummer=serie,
            module=module,
            woerter=woerter,
            muster=muster,
            geraet=beginner,
            beginner=beginner,
        )

    def ergebnis(self, zustand: BombenZustand) -> Ergebnis | None:
        if zustand.ende is None:
            return None
        return Ergebnis(
            gewinner=None,
            grund=zustand.grund or "Aufgelöst",
            gemeinsam=True,
            geschafft=zustand.ende == "entschaerft",
        )

    def am_zug(self, zustand: BombenZustand) -> frozenset[int]:
        return frozenset() if zustand.ende else frozenset({1, 2})

    def aufloesen(self, zustand: BombenZustand) -> BombenZustand:
        return zustand.model_copy(update={"ende": "aufgeloest", "grund": "Aufgelöst"})

    def ziehen(
        self, zustand: BombenZustand, sitz: int, zug: Mapping[str, Any], zufall: random.Random
    ) -> BombenZustand:
        gelesen = lies_zug(_ZUG, zug)
        if zustand.ende:
            raise Regelverstoss("Die Partie ist vorbei.")
        z = zustand.model_copy(deep=True)
        if gelesen.art == "start":
            if z.beginn is not None:
                raise Regelverstoss("Die Uhr läuft schon.")
            z.beginn = gelesen.jetzt
            return z
        frist = _frist(z)
        if frist is None:
            raise Regelverstoss("Erst die Uhr starten.")
        if gelesen.jetzt >= frist:
            z.ende, z.grund = "explodiert", "Die Zeit ist um"
            return z
        if isinstance(gelesen, StartZug):
            raise Regelverstoss("Die Uhr läuft noch.")
        if sitz != z.geraet:
            raise Regelverstoss("Am Gerät arbeitet nur, wer es vor sich hat.")
        if gelesen.modul >= len(z.module):
            raise Regelverstoss("Dieses Modul gibt es nicht.")
        m = z.module[gelesen.modul]
        if m.geloest:
            raise Regelverstoss("Dieses Modul ist schon entschärft.")
        if isinstance(gelesen, SchneidenZug):
            if m.art != "draehte" or gelesen.draht >= len(m.draehte):
                raise Regelverstoss("Hier gibt es keinen solchen Draht.")
            if gelesen.draht in m.geschnitten:
                raise Regelverstoss("Der ist schon durch.")
            m.geschnitten.append(gelesen.draht)
            richtig = gelesen.draht == richtiger_draht(m.draehte, z.seriennummer)
        elif isinstance(gelesen, EinstellenZug):
            if m.art != "wort":
                raise Regelverstoss("Das ist kein Wortschloss.")
            richtig = gelesen.zahl == z.woerter[m.wort or ""]
        else:
            if m.art != "schalter":
                raise Regelverstoss("Das sind keine Schalter.")
            m.stellung = list(gelesen.stellung)
            soll = z.muster[m.lampe or ""][0 if _gerade(z.seriennummer) else 1]
            richtig = m.stellung == soll
        if richtig:
            m.geloest = True
            if all(x.geloest for x in z.module):
                dauer = (gelesen.jetzt - (z.beginn or gelesen.jetzt)).total_seconds()
                z.ende, z.grund = "entschaerft", f"Entschärft nach {_dauer(dauer)}"
        else:
            z.fehler += 1
            if z.fehler >= FEHLER:
                z.ende, z.grund = "explodiert", f"{FEHLER} Fehler - es knallt"
        return z

    def sicht(self, zustand: BombenZustand, sitz: int | None) -> BombenSicht:
        vorbei = zustand.ende is not None
        rolle: Literal["geraet", "handbuch"] | None = None
        if sitz is not None:
            rolle = "geraet" if sitz == zustand.geraet else "handbuch"
        sieht_geraet = vorbei or rolle == "geraet"
        sieht_handbuch = vorbei or rolle == "handbuch"
        module = [_modulsicht(m, sieht_geraet) for m in zustand.module]
        handbuch = None
        if sieht_handbuch:
            handbuch = Handbuch(
                draehte=[(n, list(regeln)) for n, regeln in DRAHTREGELN],
                woerter=sorted(zustand.woerter.items()),
                schalter=[
                    Schaltermuster(lampe=lampe, gerade=paar[0], ungerade=paar[1])
                    for lampe, paar in zustand.muster.items()
                ],
            )
        return BombenSicht(
            rolle=rolle,
            geraet=zustand.geraet,
            seriennummer=zustand.seriennummer if sieht_geraet else None,
            module=module,
            handbuch=handbuch,
            fehler=zustand.fehler,
            frist=_frist(zustand),
            ende=zustand.ende,
            loesung=[_richtig(zustand, m) for m in zustand.module] if vorbei else None,
        )


ENTSCHAERFEN = Entschaerfen()
