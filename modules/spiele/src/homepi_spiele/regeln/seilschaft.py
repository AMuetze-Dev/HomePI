"""Seilschaft - zu zweit auf den Gipfel, mit Würfeln und ohne Worte.

Sieben Etappen. In jeder würfelt jeder vier Würfel, die nur er sieht. Auf
der Tafel stehen vier Aufgaben: "Summe 7", "Pasch", "Summe höchstens 5" ...
Jede Aufgabe braucht einen Würfel von jedem. Abwechselnd legt jeder einen
seiner Würfel an eine Aufgabe - offen, so dass der andere ihn sieht. Mehr
verrät man sich nicht: Während der Etappe wird nicht geredet, nur gelegt.

Liegen alle acht Würfel, zählt die Etappe: Jede erfüllte Aufgabe bringt
eine Seillänge nach oben. Eine Aufgabe je Etappe ist die **Sicherung** -
geht sie schief, reißt eines der drei Seile. Ohne Seil ist die Tour vorbei.

**Haken** helfen: Drei hat die Seilschaft zusammen. Wer einen setzt, dreht
einen eigenen, noch nicht gelegten Würfel um ein Auge weiter oder zurück.
"""

from __future__ import annotations

import random
from collections.abc import Mapping
from typing import Annotated, Any, ClassVar, Literal

from pydantic import BaseModel, Field, TypeAdapter

from . import Ergebnis, Regelverstoss, Spiel, gegner, lies_zug

ETAPPEN = 7
AUFGABEN = 4
WUERFEL = 4
ZIEL = 18
SEILE = 3
HAKEN = 3

Art = Literal["summe", "mindestens", "hoechstens", "pasch", "nachbarn", "weit", "gleichart"]

#: Die ersten Etappen sind gnädiger: großzügige Grenzen statt genauer Summen.
_LEICHT: tuple[tuple[Art, int], ...] = (
    ("mindestens", 7),
    ("mindestens", 8),
    ("hoechstens", 6),
    ("hoechstens", 7),
    ("gleichart", 0),
    ("weit", 2),
    ("summe", 7),
)
_SCHWER: tuple[tuple[Art, int], ...] = (
    ("summe", 5),
    ("summe", 6),
    ("summe", 7),
    ("summe", 8),
    ("summe", 9),
    ("mindestens", 9),
    ("mindestens", 10),
    ("hoechstens", 5),
    ("hoechstens", 4),
    ("pasch", 0),
    ("nachbarn", 0),
    ("weit", 3),
    ("gleichart", 0),
)
#: Die Abschnitte des Wegs - nur der Name, fürs Gefühl.
ABSCHNITTE = (
    "Almwiese",
    "Geröllfeld",
    "Bergwald",
    "Gletscher",
    "Felsband",
    "Grat",
    "Gipfelhang",
)


def erfuellt(art: Art, wert: int, a: int, b: int) -> bool:
    match art:
        case "summe":
            return a + b == wert
        case "mindestens":
            return a + b >= wert
        case "hoechstens":
            return a + b <= wert
        case "pasch":
            return a == b
        case "nachbarn":
            return abs(a - b) == 1
        case "weit":
            return abs(a - b) >= wert
        case "gleichart":
            return a % 2 == b % 2


def text(art: Art, wert: int) -> str:
    match art:
        case "summe":
            return f"Summe genau {wert}"
        case "mindestens":
            return f"Summe mindestens {wert}"
        case "hoechstens":
            return f"Summe höchstens {wert}"
        case "pasch":
            return "Pasch - beide gleich"
        case "nachbarn":
            return "Nachbarn - genau eins auseinander"
        case "weit":
            return f"Mindestens {wert} auseinander"
        case "gleichart":
            return "Beide gerade oder beide ungerade"


class Meldung(BaseModel):
    #: Wer es getan hat; ``None``, wenn das Spiel selbst spricht.
    wer: int | None = None
    satz: str


class Aufgabe(BaseModel):
    art: Art
    wert: int = 0
    sicherung: bool = False
    #: Je Platz der gelegte Würfel (Augen), solange keiner liegt ``None``.
    wuerfel: list[int | None] = [None, None]


class SeilZustand(BaseModel):
    etappe: int = 1
    etappen: int = ETAPPEN
    hoehe: int = 0
    ziel: int = ZIEL
    seile: int = SEILE
    haken: int = HAKEN
    aufgaben: list[Aufgabe]
    #: Je Platz die Würfel dieser Etappe; gelegte werden ``None``.
    wuerfel: list[list[int | None]]
    dran: int
    #: Wer die Etappe eröffnet - wechselt jede Etappe.
    eroeffner: int
    phase: Literal["legen", "auswertung"] = "legen"
    letztes: Meldung | None = None


class LegenZug(BaseModel):
    art: Literal["legen"]
    wuerfel: int = Field(ge=0, lt=WUERFEL)
    aufgabe: int = Field(ge=0, lt=AUFGABEN)


class HakenZug(BaseModel):
    art: Literal["haken"]
    wuerfel: int = Field(ge=0, lt=WUERFEL)
    um: Literal[-1, 1]


class WeiterZug(BaseModel):
    art: Literal["weiter"]
    #: Welche Etappe abgeschlossen wird - zweimal gedrückt bleibt einmal.
    etappe: int


_ZUG: TypeAdapter[LegenZug | HakenZug | WeiterZug] = TypeAdapter(
    Annotated[LegenZug | HakenZug | WeiterZug, Field(discriminator="art")]
)


class AufgabeSicht(BaseModel):
    text: str
    sicherung: bool
    wuerfel: list[int | None]
    #: Erst wenn beide Würfel liegen: geschafft oder nicht.
    erfuellt: bool | None


class SeilSicht(BaseModel):
    spiel: Literal["seilschaft"] = "seilschaft"
    etappe: int
    etappen: int
    abschnitt: str
    hoehe: int
    ziel: int
    seile: int
    haken: int
    aufgaben: list[AufgabeSicht]
    #: Die eigenen Würfel; gelegte sind ``None``. Die Tafel hat keine.
    meine: list[int | None] | None
    #: Wie viele Würfel jeder noch in der Hand hat.
    offen: list[int]
    dran: int | None
    phase: Literal["legen", "auswertung"]
    letztes: Meldung | None
    am_zug: list[int]


def _wurf(zufall: random.Random) -> list[int | None]:
    return [zufall.randint(1, 6) for _ in range(WUERFEL)]


def _aufgaben(etappe: int, zufall: random.Random) -> list[Aufgabe]:
    vorrat = _LEICHT if etappe <= 2 else _SCHWER
    gezogen = zufall.sample(vorrat, AUFGABEN)
    sicherung = zufall.randrange(AUFGABEN)
    return [
        Aufgabe(art=art, wert=wert, sicherung=i == sicherung)
        for i, (art, wert) in enumerate(gezogen)
    ]


def _geschafft(a: Aufgabe) -> bool | None:
    x, y = a.wuerfel
    if x is None or y is None:
        return None
    return erfuellt(a.art, a.wert, x, y)


class Seilschaft(Spiel[SeilZustand]):
    kennung: ClassVar[str] = "seilschaft"
    titel: ClassVar[str] = "Seilschaft"
    familie = "karten"
    modus = "gemeinsam"
    beschreibung: ClassVar[str] = "Verdeckte Würfel, gemeinsame Aufgaben - und kein Wort dabei."
    ziel: ClassVar[str] = (
        f"In sieben Etappen {ZIEL} Seillängen schaffen, ohne alle Seile zu verlieren."
    )
    ablauf: ClassVar[tuple[str, ...]] = (
        "Jeder würfelt vier Würfel. Deine siehst nur du.",
        "Auf der Tafel stehen vier Aufgaben. Jede braucht einen Würfel von jedem von euch.",
        "Abwechselnd legt ihr einen Würfel offen an eine Aufgabe. Reden ist dabei verboten.",
        "Ein Haken dreht einen eigenen Würfel um ein Auge - drei habt ihr zusammen.",
        "Jede erfüllte Aufgabe bringt eine Seillänge. Geht die Sicherung schief, reißt ein Seil.",
        "Zwischen den Etappen dürft ihr euch absprechen.",
    )
    zustand_typ: ClassVar[type[BaseModel]] = SeilZustand

    def neu(self, beginner: int, zufall: random.Random) -> SeilZustand:
        return SeilZustand(
            aufgaben=_aufgaben(1, zufall),
            wuerfel=[_wurf(zufall), _wurf(zufall)],
            dran=beginner,
            eroeffner=beginner,
        )

    def ergebnis(self, zustand: SeilZustand) -> Ergebnis | None:
        if zustand.hoehe >= zustand.ziel:
            return Ergebnis(
                gewinner=None,
                grund=f"Gipfel! {zustand.hoehe} Seillängen",
                gemeinsam=True,
                geschafft=True,
            )
        if zustand.seile <= 0:
            return Ergebnis(gewinner=None, grund="Alle Seile gerissen", gemeinsam=True)
        if zustand.phase == "auswertung" and zustand.etappe >= zustand.etappen:
            fehlen = zustand.ziel - zustand.hoehe
            return Ergebnis(
                gewinner=None,
                grund=f"{fehlen} Seillänge{'n' if fehlen != 1 else ''} unter dem Gipfel",
                gemeinsam=True,
            )
        return None

    def am_zug(self, zustand: SeilZustand) -> frozenset[int]:
        if self.ergebnis(zustand) is not None:
            return frozenset()
        if zustand.phase == "auswertung":
            return frozenset({1, 2})
        return frozenset({zustand.dran})

    def ziehen(
        self, zustand: SeilZustand, sitz: int, zug: Mapping[str, Any], zufall: random.Random
    ) -> SeilZustand:
        befehl = lies_zug(_ZUG, zug)
        if self.ergebnis(zustand) is not None:
            raise Regelverstoss("Die Tour ist vorbei.")
        if sitz not in (1, 2):
            raise Regelverstoss("Du gehst bei dieser Tour nicht mit.")
        z = zustand.model_copy(deep=True)
        match befehl:
            case WeiterZug(etappe=etappe):
                if etappe != z.etappe:
                    return zustand  # Der andere war schneller.
                if z.phase != "auswertung":
                    raise Regelverstoss("Erst müssen alle Würfel liegen.")
                self._naechste(z, zufall)
            case HakenZug(wuerfel=i, um=um):
                self._pruefe_legen(z, sitz)
                augen = z.wuerfel[sitz - 1][i]
                if augen is None:
                    raise Regelverstoss("Dieser Würfel liegt schon.")
                if z.haken <= 0:
                    raise Regelverstoss("Ihr habt keinen Haken mehr.")
                neu = augen + um
                if not 1 <= neu <= 6:
                    raise Regelverstoss("Weiter als bis 1 oder 6 lässt sich kein Würfel drehen.")
                z.wuerfel[sitz - 1][i] = neu
                z.haken -= 1
                z.letztes = Meldung(wer=sitz, satz=f"setzt einen Haken: {augen} wird {neu}")
            case LegenZug(wuerfel=i, aufgabe=k):
                self._pruefe_legen(z, sitz)
                augen = z.wuerfel[sitz - 1][i]
                if augen is None:
                    raise Regelverstoss("Dieser Würfel liegt schon.")
                aufgabe = z.aufgaben[k]
                if aufgabe.wuerfel[sitz - 1] is not None:
                    raise Regelverstoss("An dieser Aufgabe liegt schon dein Würfel.")
                aufgabe.wuerfel[sitz - 1] = augen
                z.wuerfel[sitz - 1][i] = None
                z.letztes = Meldung(
                    wer=sitz, satz=f"legt eine {augen} an „{text(aufgabe.art, aufgabe.wert)}“"
                )
                self._nach_dem_legen(z, sitz)
        return z

    def _pruefe_legen(self, z: SeilZustand, sitz: int) -> None:
        if z.phase != "legen":
            raise Regelverstoss("Die Etappe ist schon gelegt - weiter geht's mit „Weiter“.")
        if z.dran != sitz:
            raise Regelverstoss("Du bist nicht dran - der andere legt gerade.")

    def _nach_dem_legen(self, z: SeilZustand, sitz: int) -> None:
        andere = gegner(sitz)
        if any(w is not None for w in z.wuerfel[andere - 1]):
            z.dran = andere
        elif any(w is not None for w in z.wuerfel[sitz - 1]):
            z.dran = sitz
        else:
            self._werte(z)

    def _werte(self, z: SeilZustand) -> None:
        z.phase = "auswertung"
        geschafft = [bool(_geschafft(a)) for a in z.aufgaben]
        z.hoehe += sum(geschafft)
        sicherung_hielt = all(g for a, g in zip(z.aufgaben, geschafft, strict=True) if a.sicherung)
        if not sicherung_hielt:
            z.seile -= 1
        satz = f"{sum(geschafft)} von {AUFGABEN} geschafft"
        if not sicherung_hielt:
            satz += " - die Sicherung hat nicht gehalten, ein Seil ist gerissen"
        z.letztes = Meldung(satz=satz)

    def _naechste(self, z: SeilZustand, zufall: random.Random) -> None:
        z.etappe += 1
        z.eroeffner = gegner(z.eroeffner)
        z.dran = z.eroeffner
        z.aufgaben = _aufgaben(z.etappe, zufall)
        z.wuerfel = [_wurf(zufall), _wurf(zufall)]
        z.phase = "legen"
        z.letztes = None

    def sicht(self, zustand: SeilZustand, sitz: int | None) -> SeilSicht:
        vorbei = self.ergebnis(zustand) is not None
        return SeilSicht(
            etappe=zustand.etappe,
            etappen=zustand.etappen,
            abschnitt=ABSCHNITTE[min(zustand.etappe, len(ABSCHNITTE)) - 1],
            hoehe=zustand.hoehe,
            ziel=zustand.ziel,
            seile=zustand.seile,
            haken=zustand.haken,
            aufgaben=[
                AufgabeSicht(
                    text=text(a.art, a.wert),
                    sicherung=a.sicherung,
                    wuerfel=list(a.wuerfel),
                    erfuellt=_geschafft(a),
                )
                for a in zustand.aufgaben
            ],
            meine=list(zustand.wuerfel[sitz - 1]) if sitz in (1, 2) else None,
            offen=[sum(w is not None for w in ws) for ws in zustand.wuerfel],
            dran=None if vorbei or zustand.phase != "legen" else zustand.dran,
            phase=zustand.phase,
            letztes=zustand.letztes,
            am_zug=sorted(self.am_zug(zustand)),
        )


SEILSCHAFT = Seilschaft()
