"""Wettläufe: dasselbe Rätsel für beide, jeder löst es für sich.

- **Sudoku-Rennen:** ein Rätsel, jeder füllt sein eigenes Gitter. Wer zuerst
  richtig voll ist, gewinnt. Vom anderen sieht man nur, wie weit er ist.
- **Wortrennen:** dasselbe geheime Wort, jeder rät für sich, sechs Versuche.
  Wer es zuerst hat, gewinnt.
- **Tageswort:** ein Wort pro Tag (``tagesgebunden``: der Dienst mischt mit
  dem Datum). Jeder rät, wann er will - morgens im Zug, abends auf dem Sofa.
  Weniger Versuche gewinnen, nicht das Tempo.

Was der andere rät, bleibt bis zum Ende verborgen - beim gleichen Wort wäre
jeder seiner Versuche ein Hinweis.
"""

from __future__ import annotations

import random
from collections.abc import Callable, Mapping
from typing import Any, ClassVar, Literal

from pydantic import BaseModel, Field, TypeAdapter

from . import Ergebnis, Regelverstoss, Spiel, Stufe, Tageswert, lies_zug
from .sudoku import STUFEN_TEXT as SUDOKU_STUFEN
from .sudoku import VORGABEN, raetsel
from .wortduell import LAENGE, VERSUCHE, Versuch, bewerte
from .wortduell import _normal as normal

#: Die Wörter, aus denen das Spiel wählt - geläufig, ohne Umlaut, ohne ß.
#: Raten darf man jedes Wort aus fünf Buchstaben.
WORTLISTE: tuple[str, ...] = (
    "ABEND", "ACKER", "ADLER", "AFFEN", "ANGEL", "APFEL", "ARENA", "BACKE", "BANDE", "BAUCH",
    "BEERE", "BIRNE", "BLATT", "BLITZ", "BLUME", "BODEN", "BOHNE", "BRETT", "BRIEF", "BUDEN",
    "DACHS", "DAMPF", "DECKE", "DOSEN", "DRAHT", "EIMER", "ELFEN", "ENGEL", "ERBSE", "ESSIG",
    "FABEL", "FADEN", "FAHNE", "FARBE", "FEDER", "FEIER", "FELGE", "FERNE", "FEUER", "FIBEL",
    "FILME", "FISCH", "FOKUS", "FROST", "FUCHS", "GABEL", "GEIGE", "GEIST", "GLANZ", "GRUBE",
    "GURKE", "HAFEN", "HAGEL", "HECKE", "HONIG", "HOTEL", "HUMOR", "HUNDE", "INSEL", "JACKE",
    "KABEL", "KAKAO", "KAMEL", "KAMIN", "KANNE", "KANTE", "KARTE", "KATZE", "KERZE", "KETTE",
    "KISTE", "KLANG", "KLEID", "KNOPF", "KOMET", "KRAFT", "KRONE", "KUGEL", "LAMPE", "LANZE",
    "LEHRE", "LEINE", "LICHT", "LINSE", "MAGEN", "MANGO", "MARKT", "MAUER", "MEISE", "MESSE",
    "MILCH", "MOTOR", "MUSIK", "NADEL", "NEBEL", "NUDEL", "OLIVE", "ORGEL", "PALME", "PAUSE",
    "PERLE", "PILOT", "PIRAT", "PLATZ", "POKAL", "PUDEL", "PUPPE", "QUARK", "RADIO", "RASEN",
    "REGEN", "REISE", "RINDE", "ROBBE", "ROLLE", "ROSEN", "RUDER", "SAITE", "SALAT", "SALBE",
    "SAUNA", "SCHAF", "SEIFE", "SOCKE", "SONNE", "SPIEL", "SPORT", "STADT", "STALL", "STERN",
    "STOFF", "STROM", "STUHL", "SUPPE", "TAFEL", "TANNE", "TASSE", "TINTE", "TISCH", "TORTE",
    "TRAUM", "TULPE", "VOGEL", "WAGEN", "WALZE", "WANNE", "WEIDE", "WELLE", "WIESE", "WOLKE",
    "WURST", "ZANGE", "ZEBRA", "ZIEGE", "ZWERG",
)  # fmt: skip


# ------------------------------------------------------------ Sudoku-Rennen


class RennZustand(BaseModel):
    vorgabe: list[int]
    loesung: list[int]
    #: Je Platz ein eigenes Gitter.
    eintraege: list[list[int]]
    #: Wer zuerst richtig voll war.
    sieger: int | None = None


class Eintragen(BaseModel):
    art: Literal["eintragen"]
    feld: int = Field(ge=0, lt=81)
    zahl: int = Field(ge=0, le=9)


_SUDOKU_ZUG: TypeAdapter[Eintragen] = TypeAdapter(Eintragen)


class RennSicht(BaseModel):
    spiel: Literal["sudokurennen"] = "sudokurennen"
    vorgabe: list[int]
    #: Das eigene Gitter; die Tafel bekommt ein leeres.
    eintraege: list[int]
    #: Je Platz, wie viele Felder schon gefüllt sind - nicht welche.
    fortschritt: list[int]
    offen: int
    konflikte: list[int]
    loesung: list[int] | None


def _konflikte(gitter: list[int]) -> list[int]:
    from .sudoku import _NACHBARN

    return [i for i, v in enumerate(gitter) if v and any(gitter[j] == v for j in _NACHBARN[i])]


class SudokuRennen(Spiel[RennZustand]):
    kennung: ClassVar[str] = "sudokurennen"
    titel: ClassVar[str] = "Sudoku-Rennen"
    familie = "raten"
    beschreibung: ClassVar[str] = "Dasselbe Sudoku für beide - wer ist zuerst fertig?"
    ziel: ClassVar[str] = "Das Sudoku schneller richtig ausfüllen als der andere."
    ablauf: ClassVar[tuple[str, ...]] = (
        "Beide bekommen dasselbe Rätsel, jeder füllt sein eigenes Gitter.",
        "Vom anderen siehst du nur, wie viele Felder er schon hat.",
        "Doppelte Zahlen in Zeile, Spalte oder Block werden rot.",
        "Wer zuerst alles richtig hat, gewinnt.",
    )
    zustand_typ: ClassVar[type[BaseModel]] = RennZustand
    stufen = SUDOKU_STUFEN

    def neu(self, beginner: int, zufall: random.Random) -> RennZustand:
        return self.neu_auf("mittel", beginner, zufall)

    def neu_auf(self, stufe: Stufe, beginner: int, zufall: random.Random) -> RennZustand:
        vorgabe, loesung = raetsel(zufall, VORGABEN[stufe])
        return RennZustand(vorgabe=vorgabe, loesung=loesung, eintraege=[[0] * 81, [0] * 81])

    def ergebnis(self, zustand: RennZustand) -> Ergebnis | None:
        if zustand.sieger is None:
            return None
        return Ergebnis(gewinner=zustand.sieger, grund="Als Erster richtig ausgefüllt")

    def am_zug(self, zustand: RennZustand) -> frozenset[int]:
        return frozenset() if zustand.sieger else frozenset({1, 2})

    def ziehen(
        self, zustand: RennZustand, sitz: int, zug: Mapping[str, Any], zufall: random.Random
    ) -> RennZustand:
        gelesen = lies_zug(_SUDOKU_ZUG, zug)
        if self.ergebnis(zustand) is not None:
            raise Regelverstoss("Die Partie ist vorbei.")
        if zustand.vorgabe[gelesen.feld]:
            raise Regelverstoss("Dieses Feld ist vorgegeben.")
        z = zustand.model_copy(deep=True)
        gitter = z.eintraege[sitz - 1]
        gitter[gelesen.feld] = gelesen.zahl
        if all((z.vorgabe[i] or gitter[i]) == z.loesung[i] for i in range(81)):
            z.sieger = sitz
        return z

    def sicht(self, zustand: RennZustand, sitz: int | None) -> RennSicht:
        vorbei = zustand.sieger is not None
        eigene = zustand.eintraege[sitz - 1] if sitz else [0] * 81
        voll = [list(map(max, zustand.vorgabe, e)) for e in zustand.eintraege]
        offen_zahl = sum(1 for v in zustand.vorgabe if not v)
        return RennSicht(
            vorgabe=zustand.vorgabe,
            eintraege=eigene,
            fortschritt=[
                sum(1 for i, v in enumerate(e) if v and not zustand.vorgabe[i])
                for e in zustand.eintraege
            ],
            offen=offen_zahl,
            konflikte=_konflikte(voll[sitz - 1]) if sitz else [],
            loesung=zustand.loesung if vorbei else None,
        )


# ------------------------------------------------------------- Wortrennen


class WortRennZustand(BaseModel):
    wort: str
    versuche: list[list[Versuch]]
    #: In welcher Reihenfolge erraten wurde: die Plätze.
    erraten: list[int] = []


class RatenZug(BaseModel):
    art: Literal["raten"]
    wort: str


_WORT_ZUG: TypeAdapter[RatenZug] = TypeAdapter(RatenZug)


class WortRennSicht(BaseModel):
    spiel: Literal["wortrennen"] = "wortrennen"
    laenge: int = LAENGE
    hoechstens: int = VERSUCHE
    #: Eigene Versuche; die des anderen erst am Ende.
    versuche: list[list[Versuch]]
    anzahl: list[int]
    erraten: list[int]
    fertig: list[bool]
    wort: str | None
    tageswort: bool


def _fertig(z: WortRennZustand, sitz: int) -> bool:
    return sitz in z.erraten or len(z.versuche[sitz - 1]) >= VERSUCHE


class Wortrennen(Spiel[WortRennZustand]):
    kennung: ClassVar[str] = "wortrennen"
    titel: ClassVar[str] = "Wortrennen"
    familie = "raten"
    beschreibung: ClassVar[str] = "Dasselbe geheime Wort für beide - wer hat es zuerst?"
    ziel: ClassVar[str] = "Das Wort schneller erraten als der andere."
    ablauf: ClassVar[tuple[str, ...]] = (
        "Beide raten dasselbe Wort aus fünf Buchstaben, jeder für sich, sechs Versuche.",
        "Grün: richtig an dieser Stelle. Gelb: kommt vor, steht woanders. Grau: kommt nicht vor.",
        "Was der andere rät, siehst du erst am Ende.",
        "Wer es zuerst hat, gewinnt.",
    )
    zustand_typ: ClassVar[type[BaseModel]] = WortRennZustand
    #: Zählt das Tempo - oder nur die Anzahl der Versuche?
    nach_versuchen: ClassVar[bool] = False

    def neu(self, beginner: int, zufall: random.Random) -> WortRennZustand:
        return WortRennZustand(wort=zufall.choice(WORTLISTE), versuche=[[], []])

    def ergebnis(self, zustand: WortRennZustand) -> Ergebnis | None:
        if not self.nach_versuchen and zustand.erraten:
            n = len(zustand.versuche[zustand.erraten[0] - 1])
            return Ergebnis(
                gewinner=zustand.erraten[0], grund=f"Als Erster erraten, in {n} Versuchen"
            )
        if not (_fertig(zustand, 1) and _fertig(zustand, 2)):
            return None
        if not zustand.erraten:
            return Ergebnis(gewinner=None, grund=f"Keiner hat {zustand.wort} erraten")
        anzahl = [
            len(zustand.versuche[s - 1]) if s in zustand.erraten else VERSUCHE + 1 for s in (1, 2)
        ]
        if anzahl[0] == anzahl[1]:
            return Ergebnis(gewinner=None, grund=f"Beide in {anzahl[0]} Versuchen")
        sieger = 1 if anzahl[0] < anzahl[1] else 2
        return Ergebnis(gewinner=sieger, grund=f"Erraten in {anzahl[sieger - 1]} Versuchen")

    def am_zug(self, zustand: WortRennZustand) -> frozenset[int]:
        if self.ergebnis(zustand):
            return frozenset()
        return frozenset(s for s in (1, 2) if not _fertig(zustand, s))

    def ziehen(
        self, zustand: WortRennZustand, sitz: int, zug: Mapping[str, Any], zufall: random.Random
    ) -> WortRennZustand:
        gelesen = lies_zug(_WORT_ZUG, zug)
        if self.ergebnis(zustand) is not None:
            raise Regelverstoss("Die Partie ist vorbei.")
        if sitz in zustand.erraten:
            raise Regelverstoss("Du hast es schon erraten.")
        if len(zustand.versuche[sitz - 1]) >= VERSUCHE:
            raise Regelverstoss("Du hast keine Versuche mehr.")
        wort = normal(gelesen.wort)
        z = zustand.model_copy(deep=True)
        z.versuche[sitz - 1].append(Versuch(wort=wort, wertung=bewerte(z.wort, wort)))
        if wort == z.wort:
            z.erraten.append(sitz)
        return z

    def sicht(self, zustand: WortRennZustand, sitz: int | None) -> WortRennSicht:
        vorbei = self.ergebnis(zustand) is not None
        return WortRennSicht(
            versuche=[
                v if vorbei or s == sitz else [] for s, v in enumerate(zustand.versuche, start=1)
            ],
            anzahl=[len(v) for v in zustand.versuche],
            erraten=list(zustand.erraten),
            fertig=[_fertig(zustand, s) for s in (1, 2)],
            wort=zustand.wort if vorbei else None,
            tageswort=self.nach_versuchen,
        )


class Tageswort(Wortrennen):
    kennung: ClassVar[str] = "tageswort"
    titel: ClassVar[str] = "Tageswort"
    beschreibung: ClassVar[str] = (
        "Ein Wort pro Tag. Jeder rät, wann er will - weniger Versuche gewinnen."
    )
    ziel: ClassVar[str] = "Das Wort des Tages mit weniger Versuchen erraten als der andere."
    ablauf: ClassVar[tuple[str, ...]] = (
        "Heute gibt es für euch beide dasselbe Wort aus fünf Buchstaben.",
        "Rate, wann du willst - auch allein. Unter „Heute“ steht die Rangliste aller.",
        "Sechs Versuche.",
        "Grün: richtig an dieser Stelle. Gelb: kommt vor, steht woanders. Grau: kommt nicht vor.",
        "Wer weniger Versuche braucht, gewinnt. Das Tempo zählt nicht.",
    )
    tagesgebunden: ClassVar[bool] = True
    nach_versuchen: ClassVar[bool] = True

    def tagesteil(self, zustand: WortRennZustand, sitz: int) -> dict[str, Any] | None:
        versuche = zustand.versuche[sitz - 1]
        if not versuche:
            return None
        return WortTeil(versuche=versuche, erraten=sitz in zustand.erraten).model_dump(mode="json")

    def tageswerte(
        self, teile: Mapping[str, Mapping[str, Any]], raetsel: Callable[[], WortRennZustand]
    ) -> dict[str, Tageswert]:
        """Nur die Versuche zählen - das Tageswort hat keine Uhr."""
        werte: dict[str, Tageswert] = {}
        for name, roh in teile.items():
            t = WortTeil.model_validate(roh)
            n = len(t.versuche)
            if not t.erraten and n < VERSUCHE:
                werte[name] = Tageswert(fertig=False, text="spielt noch")
            elif not t.erraten:
                werte[name] = Tageswert(fertig=True, fehler=n, text="nicht erraten")
            else:
                text = "1 Versuch" if n == 1 else f"{n} Versuche"
                werte[name] = Tageswert(fertig=True, geschafft=True, fehler=n, text=text)
        return werte

    def mit_tagesteil(
        self, zustand: WortRennZustand, sitz: int, teil: Mapping[str, Any]
    ) -> WortRennZustand:
        t = WortTeil.model_validate(teil)
        z = zustand.model_copy(deep=True)
        z.versuche[sitz - 1] = t.versuche
        z.erraten = [s for s in z.erraten if s != sitz] + ([sitz] if t.erraten else [])
        return z


class WortTeil(BaseModel):
    versuche: list[Versuch]
    erraten: bool


SUDOKU_RENNEN = SudokuRennen()
WORTRENNEN = Wortrennen()
TAGESWORT = Tageswort()
