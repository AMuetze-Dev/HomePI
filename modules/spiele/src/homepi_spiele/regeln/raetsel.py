"""Knobeleien: Nonogramm, Steckbrett und Schiebepuzzle.

- **Nonogramm:** Zahlen am Rand sagen, wie lange Blöcke in jeder Zeile und
  Spalte gefüllt sind. Jedes Rätsel ist allein mit diesen Zahlen eindeutig
  lösbar, ohne Raten - das prüft ``loese``, bevor es ausgeteilt wird.
  Zu zweit malen beide gleichzeitig am selben Bild.
- **Steckbrett:** 32 Stifte im Kreuz, die Mitte frei. Ein Stift springt
  über einen Nachbarn in das freie Loch dahinter; der übersprungene geht
  weg. Am Ende soll einer übrig sein - am besten in der Mitte.
- **Schiebepuzzle:** Steine in eine Lücke schieben, bis die Zahlen der
  Reihe nach liegen. Gemischt wird mit erlaubten Zügen - es ist immer lösbar.
"""

from __future__ import annotations

import random
from collections.abc import Mapping
from typing import Any, ClassVar, Literal

from pydantic import BaseModel, Field, TypeAdapter

from . import Ergebnis, Modus, Regelverstoss, Stufe, lies_zug
from . import Spiel as _Spiel


def _pruefe_spieler(spieler: int | None, sitz: int) -> None:
    if spieler is not None and sitz != spieler:
        raise Regelverstoss("Das ist nicht dein Spiel - du schaust zu.")


# ---------------------------------------------------------------- Nonogramm

SEITE = 10
#: Wie viele Felder ungefähr gefüllt sind - dichter heißt leichter.
DICHTE = 0.6
#: Je Stufe die Seitenlänge des Bildes.
NONO_SEITEN: dict[Stufe, int] = {"leicht": 7, "mittel": SEITE, "schwer": 15}
SCHIEBE_SEITEN: dict[Stufe, int] = {"leicht": 3, "mittel": 4, "schwer": 5}


def hinweise(linie: list[int]) -> list[int]:
    """Die Längen der gefüllten Blöcke, von links nach rechts."""
    bloecke: list[int] = []
    laenge = 0
    for feld in [*linie, 0]:
        if feld == 1:
            laenge += 1
        elif laenge:
            bloecke.append(laenge)
            laenge = 0
    return bloecke


def _legungen(hinweis: list[int], laenge: int) -> list[list[int]]:
    """Alle Arten, die Blöcke in eine Linie dieser Länge zu legen."""
    if not hinweis:
        return [[0] * laenge]
    erster, rest = hinweis[0], hinweis[1:]
    platz_rest = sum(rest) + len(rest)
    alle: list[list[int]] = []
    for start in range(laenge - platz_rest - erster + 1):
        kopf = [0] * start + [1] * erster
        if rest:
            kopf.append(0)
        for schwanz in _legungen(rest, laenge - len(kopf)):
            alle.append(kopf + schwanz)
    return alle


def loese(zeilen: list[list[int]], spalten: list[list[int]]) -> list[int] | None:
    """Löst Linie für Linie, ohne zu raten. ``None``, wenn das nicht reicht."""
    hoehe, breite = len(zeilen), len(spalten)
    feld = [-1] * (breite * hoehe)
    linien = [(list(range(y * breite, (y + 1) * breite)), zeilen[y]) for y in range(hoehe)] + [
        (list(range(x, breite * hoehe, breite)), spalten[x]) for x in range(breite)
    ]
    moeglich = [_legungen(h, len(stellen)) for stellen, h in linien]
    geaendert = True
    while geaendert:
        geaendert = False
        for n, (stellen, _) in enumerate(linien):
            bekannt = [feld[i] for i in stellen]
            passend = [
                leg
                for leg in moeglich[n]
                if all(b in (-1, w) for b, w in zip(bekannt, leg, strict=True))
            ]
            if not passend:
                return None
            moeglich[n] = passend
            for k, i in enumerate(stellen):
                if feld[i] == -1 and all(leg[k] == passend[0][k] for leg in passend):
                    feld[i] = passend[0][k]
                    geaendert = True
    return None if -1 in feld else feld


def _raetsel(zufall: random.Random, seite: int = SEITE) -> list[int]:
    """Ein zufälliges Bild, das sich ohne Raten lösen lässt."""
    while True:
        bild = [1 if zufall.random() < DICHTE else 0 for _ in range(seite * seite)]
        zeilen = [hinweise(bild[y * seite : (y + 1) * seite]) for y in range(seite)]
        spalten = [hinweise(bild[x::seite]) for x in range(seite)]
        if loese(zeilen, spalten) == bild:
            return bild


WERT = {"leer": 0, "voll": 1, "kreuz": 2}


class NonoZustand(BaseModel):
    #: Zu zweit ``None`` - dann malen beide.
    spieler: int | None
    breite: int = SEITE
    hoehe: int = SEITE
    loesung: list[int]
    #: 0 leer, 1 gefüllt, 2 als leer markiert.
    felder: list[int]
    zuege: int = 0
    aufgegeben: bool = False


class SetzZug(BaseModel):
    art: Literal["setzen"]
    feld: int = Field(ge=0)
    wert: Literal["leer", "voll", "kreuz"]


_NONO_ZUG: TypeAdapter[SetzZug] = TypeAdapter(SetzZug)


class NonoSicht(BaseModel):
    spiel: Literal["nonogramm"] = "nonogramm"
    spieler: int | None
    breite: int
    hoehe: int
    zeilen: list[list[int]]
    spalten: list[list[int]]
    felder: list[int]
    #: Stimmt die Linie schon mit ihren Zahlen überein?
    zeilen_fertig: list[bool]
    spalten_fertig: list[bool]
    #: Erst nach dem Aufgeben: das ganze Bild.
    aufgeloest: list[int] | None = None


class Nonogramm(_Spiel[NonoZustand]):
    kennung: ClassVar[str] = "nonogramm"
    titel: ClassVar[str] = "Nonogramm"
    familie = "raten"
    modus: ClassVar[Modus] = "einzel"
    beschreibung: ClassVar[str] = "Zahlen am Rand verraten ein Bild - ausmalen."
    ziel: ClassVar[str] = "Alle Felder füllen, die zum Bild gehören."
    ablauf: ClassVar[tuple[str, ...]] = (
        "Die Zahlen am Rand sagen, wie lange Blöcke in der Zeile oder Spalte gefüllt sind.",
        "Zwischen zwei Blöcken bleibt mindestens ein Feld frei.",
        "Tipp ein Feld an, um es zu füllen. Mit dem Kreuz merkst du dir, was leer bleibt.",
        "Raten musst du nie - jedes Bild lässt sich allein aus den Zahlen schließen.",
    )
    zustand_typ: ClassVar[type[BaseModel]] = NonoZustand
    stufen: ClassVar[Mapping[Stufe, str]] = {
        "leicht": "7 mal 7 Felder.",
        "mittel": "10 mal 10 Felder.",
        "schwer": "15 mal 15 Felder - für lange Abende.",
    }

    def neu(self, beginner: int, zufall: random.Random) -> NonoZustand:
        return self.neu_auf("mittel", beginner, zufall)

    def neu_auf(self, stufe: Stufe, beginner: int, zufall: random.Random) -> NonoZustand:
        seite = NONO_SEITEN[stufe]
        loesung = _raetsel(zufall, seite)
        spieler = None if self.modus == "gemeinsam" else beginner
        return NonoZustand(
            spieler=spieler, breite=seite, hoehe=seite, loesung=loesung, felder=[0] * len(loesung)
        )

    def ergebnis(self, zustand: NonoZustand) -> Ergebnis | None:
        if all(
            (f == 1) == (soll == 1) for f, soll in zip(zustand.felder, zustand.loesung, strict=True)
        ):
            return Ergebnis(
                gewinner=None, grund="Das Bild ist fertig!", gemeinsam=True, geschafft=True
            )
        if zustand.aufgegeben:
            return Ergebnis(gewinner=None, grund="Aufgegeben", gemeinsam=True)
        return None

    def am_zug(self, zustand: NonoZustand) -> frozenset[int]:
        if self.ergebnis(zustand):
            return frozenset()
        return frozenset({zustand.spieler} if zustand.spieler else {1, 2})

    def aufloesen(self, zustand: NonoZustand) -> NonoZustand:
        return zustand.model_copy(update={"aufgegeben": True})

    def ziehen(
        self, zustand: NonoZustand, sitz: int, zug: Mapping[str, Any], zufall: random.Random
    ) -> NonoZustand:
        gelesen = lies_zug(_NONO_ZUG, zug)
        if self.ergebnis(zustand) is not None:
            raise Regelverstoss("Das Bild ist schon fertig.")
        _pruefe_spieler(zustand.spieler, sitz)
        if gelesen.feld >= len(zustand.felder):
            raise Regelverstoss("Dieses Feld gibt es nicht.")
        z = zustand.model_copy(deep=True)
        z.felder[gelesen.feld] = WERT[gelesen.wert]
        z.zuege += 1
        return z

    def sicht(self, zustand: NonoZustand, sitz: int | None) -> NonoSicht:
        b, h = zustand.breite, zustand.hoehe
        zeilen = [hinweise(zustand.loesung[y * b : (y + 1) * b]) for y in range(h)]
        spalten = [hinweise(zustand.loesung[x::b]) for x in range(b)]
        voll = [1 if f == 1 else 0 for f in zustand.felder]
        return NonoSicht(
            spieler=zustand.spieler,
            breite=b,
            hoehe=h,
            zeilen=zeilen,
            spalten=spalten,
            felder=zustand.felder,
            zeilen_fertig=[hinweise(voll[y * b : (y + 1) * b]) == zeilen[y] for y in range(h)],
            spalten_fertig=[hinweise(voll[x::b]) == spalten[x] for x in range(b)],
            aufgeloest=zustand.loesung if zustand.aufgegeben else None,
        )


class NonogrammZusammen(Nonogramm):
    kennung: ClassVar[str] = "nonogrammzusammen"
    titel: ClassVar[str] = "Nonogramm zu zweit"
    modus: ClassVar[Modus] = "gemeinsam"
    beschreibung: ClassVar[str] = "Ein Bild, zwei Stifte - gleichzeitig ausmalen."
    ablauf: ClassVar[tuple[str, ...]] = (
        "Ihr malt beide gleichzeitig am selben Bild - teilt euch Zeilen oder Ecken auf.",
        *Nonogramm.ablauf,
    )


# ---------------------------------------------------------------- Steckbrett

BRETT = 7
MITTE = 24


def im_kreuz(feld: int) -> bool:
    y, x = divmod(feld, BRETT)
    return 0 <= feld < BRETT * BRETT and (2 <= x <= 4 or 2 <= y <= 4)


def _ueber(von: int, nach: int) -> int | None:
    """Das Feld dazwischen, wenn ``nach`` genau zwei gerade Schritte weg ist."""
    vy, vx = divmod(von, BRETT)
    ny, nx = divmod(nach, BRETT)
    if (abs(vx - nx), abs(vy - ny)) in ((2, 0), (0, 2)):
        return (von + nach) // 2
    return None


def spruenge(stifte: list[bool]) -> list[tuple[int, int]]:
    alle: list[tuple[int, int]] = []
    for von in range(BRETT * BRETT):
        if not (im_kreuz(von) and stifte[von]):
            continue
        y, x = divmod(von, BRETT)
        for dx, dy in ((2, 0), (-2, 0), (0, 2), (0, -2)):
            if not (0 <= x + dx < BRETT and 0 <= y + dy < BRETT):
                continue
            nach = (y + dy) * BRETT + x + dx
            mitte = (von + nach) // 2
            if im_kreuz(nach) and not stifte[nach] and stifte[mitte]:
                alle.append((von, nach))
    return alle


class SteckZustand(BaseModel):
    spieler: int
    #: 7 mal 7 Felder, nur das Kreuz zählt.
    stifte: list[bool]
    zuege: int = 0
    letzter: list[int] | None = None
    aufgegeben: bool = False


class SprungZug(BaseModel):
    art: Literal["springen"]
    von: int = Field(ge=0, lt=BRETT * BRETT)
    nach: int = Field(ge=0, lt=BRETT * BRETT)


_STECK_ZUG: TypeAdapter[SprungZug] = TypeAdapter(SprungZug)


class SteckSicht(BaseModel):
    spiel: Literal["steckbrett"] = "steckbrett"
    spieler: int
    stifte: list[bool]
    loecher: list[bool]
    #: Je Stift, wohin er springen kann.
    spruenge: dict[int, list[int]]
    uebrig: int
    letzter: list[int] | None


class Steckbrett(_Spiel[SteckZustand]):
    kennung: ClassVar[str] = "steckbrett"
    titel: ClassVar[str] = "Steckbrett"
    familie = "brett"
    modus: ClassVar[Modus] = "einzel"
    beschreibung: ClassVar[str] = "Springen und abräumen, bis ein Stift übrig ist."
    ziel: ClassVar[str] = "Nur einen Stift übrig lassen - am besten in der Mitte."
    ablauf: ClassVar[tuple[str, ...]] = (
        "Ein Stift springt gerade über einen Nachbarn in ein freies Loch dahinter.",
        "Der übersprungene Stift geht vom Brett.",
        "Schräg springen geht nicht.",
        "Geht kein Sprung mehr, ist Schluss. Geschafft hast du es mit einem Stift.",
    )
    zustand_typ: ClassVar[type[BaseModel]] = SteckZustand

    def neu(self, beginner: int, zufall: random.Random) -> SteckZustand:
        stifte = [im_kreuz(i) and i != MITTE for i in range(BRETT * BRETT)]
        return SteckZustand(spieler=beginner, stifte=stifte)

    def ergebnis(self, zustand: SteckZustand) -> Ergebnis | None:
        uebrig = sum(zustand.stifte)
        if zustand.aufgegeben:
            return Ergebnis(
                gewinner=None, grund=f"Aufgegeben - {uebrig} Stifte übrig", gemeinsam=True
            )
        if spruenge(zustand.stifte):
            return None
        if uebrig == 1:
            grund = (
                "Ein Stift übrig - genau in der Mitte!"
                if zustand.stifte[MITTE]
                else "Ein Stift übrig!"
            )
            return Ergebnis(gewinner=None, grund=grund, gemeinsam=True, geschafft=True)
        return Ergebnis(
            gewinner=None, grund=f"Kein Sprung mehr - {uebrig} Stifte übrig", gemeinsam=True
        )

    def am_zug(self, zustand: SteckZustand) -> frozenset[int]:
        return frozenset() if self.ergebnis(zustand) else frozenset({zustand.spieler})

    def aufloesen(self, zustand: SteckZustand) -> SteckZustand:
        return zustand.model_copy(update={"aufgegeben": True})

    def ziehen(
        self, zustand: SteckZustand, sitz: int, zug: Mapping[str, Any], zufall: random.Random
    ) -> SteckZustand:
        gelesen = lies_zug(_STECK_ZUG, zug)
        if self.ergebnis(zustand) is not None:
            raise Regelverstoss("Die Partie ist vorbei.")
        _pruefe_spieler(zustand.spieler, sitz)
        if (gelesen.von, gelesen.nach) not in spruenge(zustand.stifte):
            raise Regelverstoss(
                "Ein Stift springt gerade über einen Nachbarn in ein freies Loch dahinter."
            )
        mitte = _ueber(gelesen.von, gelesen.nach)
        assert mitte is not None
        z = zustand.model_copy(deep=True)
        z.stifte[gelesen.von] = z.stifte[mitte] = False
        z.stifte[gelesen.nach] = True
        z.zuege += 1
        z.letzter = [gelesen.von, gelesen.nach]
        return z

    def sicht(self, zustand: SteckZustand, sitz: int | None) -> SteckSicht:
        ziele: dict[int, list[int]] = {}
        for von, nach in spruenge(zustand.stifte):
            ziele.setdefault(von, []).append(nach)
        return SteckSicht(
            spieler=zustand.spieler,
            stifte=zustand.stifte,
            loecher=[im_kreuz(i) for i in range(BRETT * BRETT)],
            spruenge=ziele,
            uebrig=sum(zustand.stifte),
            letzter=zustand.letzter,
        )


# ------------------------------------------------------------- Schiebepuzzle


class SchiebeZustand(BaseModel):
    spieler: int
    seite: int
    #: Die Zahlen Feld für Feld, 0 ist die Lücke.
    felder: list[int]
    zuege: int = 0
    aufgegeben: bool = False


class SchiebeZug(BaseModel):
    art: Literal["schieben"]
    feld: int = Field(ge=0)


_SCHIEBE_ZUG: TypeAdapter[SchiebeZug] = TypeAdapter(SchiebeZug)


class SchiebeSicht(BaseModel):
    spiel: Literal["schiebepuzzle"] = "schiebepuzzle"
    spieler: int
    seite: int
    felder: list[int]
    #: Felder, die sich gerade schieben lassen.
    schiebbar: list[int]
    zuege: int
    richtig: int


def _schiebbar(felder: list[int], seite: int) -> list[int]:
    luecke = felder.index(0)
    ly, lx = divmod(luecke, seite)
    return [i for i in range(len(felder)) if i != luecke and (i // seite == ly or i % seite == lx)]


def _schiebe(felder: list[int], seite: int, feld: int) -> list[int]:
    neu = list(felder)
    luecke = neu.index(0)
    schritt = (1 if feld > luecke else -1) * (1 if feld // seite == luecke // seite else seite)
    while luecke != feld:
        neu[luecke] = neu[luecke + schritt]
        luecke += schritt
    neu[feld] = 0
    return neu


class Schiebepuzzle(_Spiel[SchiebeZustand]):
    kennung: ClassVar[str] = "schiebepuzzle"
    titel: ClassVar[str] = "Schiebepuzzle"
    familie = "brett"
    modus: ClassVar[Modus] = "einzel"
    seite: ClassVar[int] = 4
    stufen: ClassVar[Mapping[Stufe, str]] = {
        "leicht": "3 mal 3 - acht Steine.",
        "mittel": "4 mal 4 - fünfzehn Steine.",
        "schwer": "5 mal 5 - vierundzwanzig Steine.",
    }
    beschreibung: ClassVar[str] = "Steine und eine Lücke - schieben, bis alles stimmt."
    ziel: ClassVar[str] = "Die Zahlen der Reihe nach legen, die Lücke unten rechts."
    ablauf: ClassVar[tuple[str, ...]] = (
        "Tipp einen Stein in derselben Reihe oder Spalte wie die Lücke an.",
        "Er rutscht in Richtung Lücke - und alle Steine dazwischen mit.",
        "Geschafft, wenn die Zahlen der Reihe nach liegen und die Lücke unten rechts ist.",
    )
    zustand_typ: ClassVar[type[BaseModel]] = SchiebeZustand

    def neu(self, beginner: int, zufall: random.Random) -> SchiebeZustand:
        return self._mischen(self.seite, beginner, zufall)

    def neu_auf(self, stufe: Stufe, beginner: int, zufall: random.Random) -> SchiebeZustand:
        if not self.stufen:
            return self.neu(beginner, zufall)
        return self._mischen(SCHIEBE_SEITEN[stufe], beginner, zufall)

    def _mischen(self, seite: int, beginner: int, zufall: random.Random) -> SchiebeZustand:
        n = seite * seite
        geloest = [*range(1, n), 0]
        felder = list(geloest)
        # Mischen mit erlaubten Zügen - so bleibt es lösbar.
        for _ in range(60 * seite):
            felder = _schiebe(felder, seite, zufall.choice(_schiebbar(felder, seite)))
        if felder == geloest:
            felder = _schiebe(felder, seite, _schiebbar(felder, seite)[0])
        return SchiebeZustand(spieler=beginner, seite=seite, felder=felder)

    def ergebnis(self, zustand: SchiebeZustand) -> Ergebnis | None:
        if zustand.felder == [*range(1, len(zustand.felder)), 0]:
            zuege = "1 Zug" if zustand.zuege == 1 else f"{zustand.zuege} Zügen"
            return Ergebnis(
                gewinner=None, grund=f"Gelöst in {zuege}", gemeinsam=True, geschafft=True
            )
        if zustand.aufgegeben:
            return Ergebnis(gewinner=None, grund="Aufgegeben", gemeinsam=True)
        return None

    def am_zug(self, zustand: SchiebeZustand) -> frozenset[int]:
        return frozenset() if self.ergebnis(zustand) else frozenset({zustand.spieler})

    def aufloesen(self, zustand: SchiebeZustand) -> SchiebeZustand:
        return zustand.model_copy(update={"aufgegeben": True})

    def ziehen(
        self, zustand: SchiebeZustand, sitz: int, zug: Mapping[str, Any], zufall: random.Random
    ) -> SchiebeZustand:
        gelesen = lies_zug(_SCHIEBE_ZUG, zug)
        if self.ergebnis(zustand) is not None:
            raise Regelverstoss("Das Puzzle ist schon gelöst.")
        _pruefe_spieler(zustand.spieler, sitz)
        if gelesen.feld not in _schiebbar(zustand.felder, zustand.seite):
            raise Regelverstoss("Nur Steine in derselben Reihe oder Spalte wie die Lücke.")
        z = zustand.model_copy(deep=True)
        z.felder = _schiebe(z.felder, z.seite, gelesen.feld)
        z.zuege += 1
        return z

    def sicht(self, zustand: SchiebeZustand, sitz: int | None) -> SchiebeSicht:
        return SchiebeSicht(
            spieler=zustand.spieler,
            seite=zustand.seite,
            felder=zustand.felder,
            schiebbar=[] if self.ergebnis(zustand) else _schiebbar(zustand.felder, zustand.seite),
            zuege=zustand.zuege,
            richtig=sum(f == i + 1 for i, f in enumerate(zustand.felder)),
        )


class SchiebepuzzleKlein(Schiebepuzzle):
    kennung: ClassVar[str] = "schiebepuzzleklein"
    titel: ClassVar[str] = "Schiebepuzzle klein"
    seite: ClassVar[int] = 3
    stufen: ClassVar[Mapping[Stufe, str]] = {}
    beschreibung: ClassVar[str] = "Acht Steine, eine Lücke - zum Warmwerden."
    ablauf: ClassVar[tuple[str, ...]] = Schiebepuzzle.ablauf


NONOGRAMM = Nonogramm()
NONOGRAMM_ZUSAMMEN = NonogrammZusammen()
STECKBRETT = Steckbrett()
SCHIEBEPUZZLE = Schiebepuzzle()
SCHIEBEPUZZLE_KLEIN = SchiebepuzzleKlein()
