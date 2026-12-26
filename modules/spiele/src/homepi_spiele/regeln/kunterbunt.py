"""Kunterbunt - ein Ablegespiel mit eigenem, bunten Blatt.

100 Karten: vier Farben (rot, gelb, grün, blau) mit je einer Null, zweimal
eins bis neun, zweimal **Aussetzen** und zweimal **Plus 2**; dazu vier bunte
**Wunschkarten** und vier bunte **Plus 4**. Eine Karte heißt
``"<farbe>-<wert>-<nummer>"`` - ``"rot-7-2"``, ``"bunt-plus4-3"`` -, damit
zwei gleiche Karten zwei verschiedene Karten sind.

- Gelegt wird, was in Farbe oder Wert zur obersten passt; bunte Karten
  gehen immer und bestimmen die Farbe.
- Aussetzen: Zu zweit heißt das - noch einmal.
- Plus 2 und Plus 4 stapeln sich: Wer dran ist, legt selbst eine Plus-Karte
  drauf (Plus 2 nur auf Plus 2, Plus 4 auf jede) oder zieht alles.
- Wer zieht, darf danach nur die gezogene Karte legen - oder gibt weiter.
- **Letzte!** Wer bei einer Karte steht, ruft. Wer es vergisst und erwischt
  wird, zieht zwei. Rufen und Erwischen gehen auch außer der Reihe.
"""

from __future__ import annotations

import random
from collections.abc import Mapping
from typing import Any, ClassVar, Literal

from pydantic import BaseModel, TypeAdapter

from . import Ergebnis, Regelverstoss, Spiel, lies_zug
from .karten import nachmischen

KARTEN_AM_ANFANG = 7
STRAFE_ERWISCHT = 2

FARBEN = ("rot", "gelb", "gruen", "blau")
FARBNAME = {"rot": "Rot", "gelb": "Gelb", "gruen": "Grün", "blau": "Blau"}
WERTE = ("0", "1", "2", "3", "4", "5", "6", "7", "8", "9", "aus", "plus2", "wunsch", "plus4")
WERTNAME = {"aus": "Aussetzen", "plus2": "Plus 2", "wunsch": "Wunschkarte", "plus4": "Plus 4"}

Farbe = Literal["rot", "gelb", "gruen", "blau"]


def farbe(karte: str) -> str:
    return karte.split("-")[0]


def wert(karte: str) -> str:
    teile = karte.split("-")
    return teile[1] if len(teile) > 1 else ""


def ist_bunt(karte: str) -> bool:
    return farbe(karte) == "bunt"


def name(karte: str) -> str:
    w = wert(karte)
    if ist_bunt(karte):
        return WERTNAME[w]
    return f"{FARBNAME.get(farbe(karte), farbe(karte))} {WERTNAME.get(w, w)}"


def blatt(zufall: random.Random) -> list[str]:
    karten = [f"{f}-0-1" for f in FARBEN]
    for f in FARBEN:
        for w in ("1", "2", "3", "4", "5", "6", "7", "8", "9", "aus", "plus2"):
            karten += [f"{f}-{w}-1", f"{f}-{w}-2"]
    for w in ("wunsch", "plus4"):
        karten += [f"bunt-{w}-{n}" for n in range(1, 5)]
    zufall.shuffle(karten)
    return karten


def sortiert(hand: list[str]) -> list[str]:
    reihe = (*FARBEN, "bunt")

    def schluessel(k: str) -> tuple[int, int, str]:
        f, w = farbe(k), wert(k)
        return (
            reihe.index(f) if f in reihe else 9,
            WERTE.index(w) if w in WERTE else 99,
            k,
        )

    return sorted(hand, key=schluessel)


class BuntZustand(BaseModel):
    stapel: list[str]
    ablage: list[str]
    haende: list[list[str]]
    dran: int
    beginner: int
    #: Die Farbe, die gilt - nach einer bunten Karte die gewünschte.
    farbe: str
    #: So viele Karten zieht, wer dran ist - aus gestapelten Plus-Karten.
    strafe: int = 0
    #: Wer dran ist, hat schon gezogen ...
    hat_gezogen: bool = False
    #: ... und zwar diese Karte (``None``: der Stapel war leer).
    gezogen: str | None = None
    #: „Letzte!“ gerufen - je Platz.
    gerufen: list[bool] = [False, False]
    #: Was zuletzt geschah, für die Tafel: [Platz, Satz].
    letztes: tuple[int, str] | None = None


class LegenZug(BaseModel):
    art: Literal["legen"]
    karte: str
    wunsch: Farbe | None = None
    #: „Letzte!“ gleich mit dem Legen der vorletzten Karte.
    ruf: bool = False


class ZiehenZug(BaseModel):
    art: Literal["ziehen"]


class WeiterZug(BaseModel):
    art: Literal["weiter"]


class RufZug(BaseModel):
    art: Literal["ruf"]


class ErwischtZug(BaseModel):
    art: Literal["erwischt"]


_BuntZug = LegenZug | ZiehenZug | WeiterZug | RufZug | ErwischtZug
_ZUG: TypeAdapter[_BuntZug] = TypeAdapter(_BuntZug)


class BuntSicht(BaseModel):
    spiel: Literal["kunterbunt"] = "kunterbunt"
    #: Die eigene Hand; die Tafel bekommt keine.
    hand: list[str] | None
    spielbar: list[str]
    karten: list[int]
    oben: str
    farbe: str
    strafe: int
    stapel: int
    dran: int | None
    hat_gezogen: bool
    #: Nur für den, der gezogen hat - der andere erfährt nicht, welche.
    gezogen: str | None
    gerufen: list[bool]
    #: Der andere hat eine Karte und nicht gerufen: jetzt erwischen!
    erwischbar: bool
    letztes: tuple[int, str] | None


def _passt(z: BuntZustand, karte: str) -> str | None:
    """Warum die Karte nicht gelegt werden darf - oder ``None``."""
    oben = z.ablage[-1]
    if z.hat_gezogen and karte != z.gezogen:
        return "Nach dem Ziehen darf nur die gezogene Karte gelegt werden."
    if z.strafe:
        if wert(karte) == "plus4" or (wert(karte) == "plus2" and wert(oben) == "plus2"):
            return None
        return "Erst ziehen - oder selbst eine passende Plus-Karte drauflegen."
    if ist_bunt(karte):
        return None
    if farbe(karte) == z.farbe or (not ist_bunt(oben) and wert(karte) == wert(oben)):
        return None
    return "Die Karte passt nicht - Farbe oder Wert muss stimmen."


def _ziehe(z: BuntZustand, sitz: int, anzahl: int, zufall: random.Random) -> list[str]:
    gezogen: list[str] = []
    for _ in range(anzahl):
        nachmischen(z.stapel, z.ablage, zufall)
        if not z.stapel:
            break
        karte = z.stapel.pop()
        z.haende[sitz - 1].append(karte)
        gezogen.append(karte)
    if len(z.haende[sitz - 1]) > 1:
        z.gerufen[sitz - 1] = False
    return gezogen


def _karten(n: int) -> str:
    return "eine Karte" if n == 1 else f"{n} Karten"


class Kunterbunt(Spiel[BuntZustand]):
    kennung: ClassVar[str] = "kunterbunt"
    titel: ClassVar[str] = "Kunterbunt"
    familie = "karten"
    beschreibung: ClassVar[str] = "Farbe oder Wert ablegen, Plus-Karten stapeln, Letzte! rufen."
    ziel: ClassVar[str] = "Als Erster alle Karten loswerden."
    ablauf: ClassVar[tuple[str, ...]] = (
        "Leg eine Karte, die in Farbe oder Wert zur obersten passt - oder zieh eine.",
        "Nach dem Ziehen darfst du nur die gezogene Karte legen, sonst gibst du weiter.",
        "Aussetzen: Der andere setzt aus, du bist gleich noch einmal dran.",
        (
            "Plus 2 und Plus 4: Der andere zieht - außer er legt selbst eine Plus-Karte"
            " drauf, dann zieht der Nächste alles zusammen."
        ),
        "Bunte Karten gehen immer. Du wünschst dir damit eine Farbe.",
        "Hast du nur noch eine Karte, drück „Letzte!“. Vergessen und erwischt: zwei ziehen.",
    )
    zustand_typ: ClassVar[type[BaseModel]] = BuntZustand

    #: Zu zweit oder zu viert - dann spielen 1 und 3 gegen 2 und 4.
    plaetze: ClassVar[int] = 2

    def _naechster(self, sitz: int) -> int:
        return sitz % self.plaetze + 1

    def _gewinner(self, sitz: int) -> int:
        """Zu zweit der Platz, zu viert sein Team."""
        return sitz if self.plaetze == 2 else (1 if sitz % 2 else 2)

    def _gegner(self, sitz: int) -> list[int]:
        return [p for p in range(1, self.plaetze + 1) if self._gewinner(p) != self._gewinner(sitz)]

    def neu(self, beginner: int, zufall: random.Random) -> BuntZustand:
        karten = blatt(zufall)
        n = self.plaetze
        haende = [karten[i * KARTEN_AM_ANFANG : (i + 1) * KARTEN_AM_ANFANG] for i in range(n)]
        stapel = karten[n * KARTEN_AM_ANFANG :]
        # Die erste offene Karte ist eine Zahl - eine Aktion zum Anfang
        # wäre für den, der beginnt, Glück oder Pech ohne eigenes Zutun.
        while not wert(stapel[-1]).isdigit():
            stapel.insert(0, stapel.pop())
        oben = stapel.pop()
        return BuntZustand(
            stapel=stapel,
            ablage=[oben],
            haende=haende,
            dran=beginner,
            beginner=beginner,
            farbe=farbe(oben),
            gerufen=[False] * n,
        )

    def ergebnis(self, zustand: BuntZustand) -> Ergebnis | None:
        for sitz in range(1, self.plaetze + 1):
            if not zustand.haende[sitz - 1]:
                rest = sum(len(zustand.haende[p - 1]) for p in self._gegner(sitz))
                wer = "der andere hält" if self.plaetze == 2 else "die anderen halten"
                return Ergebnis(
                    gewinner=self._gewinner(sitz), grund=f"Blank - {wer} noch {_karten(rest)}"
                )
        return None

    def am_zug(self, zustand: BuntZustand) -> frozenset[int]:
        return frozenset() if self.ergebnis(zustand) else frozenset({zustand.dran})

    def ziehen(
        self, zustand: BuntZustand, sitz: int, zug: Mapping[str, Any], zufall: random.Random
    ) -> BuntZustand:
        gelesen = lies_zug(_ZUG, zug)
        if self.ergebnis(zustand) is not None:
            raise Regelverstoss("Die Partie ist vorbei.")
        z = zustand.model_copy(deep=True)
        # Rufen und Erwischen gehen außer der Reihe.
        if isinstance(gelesen, RufZug):
            if len(z.haende[sitz - 1]) > 1:
                raise Regelverstoss("„Letzte!“ ruft man erst bei der letzten Karte.")
            z.gerufen[sitz - 1] = True
            z.letztes = (sitz, "ruft „Letzte!“")
            return z
        if isinstance(gelesen, ErwischtZug):
            anderer = self._erwischbar(z, sitz)
            if anderer is None:
                raise Regelverstoss("Da gibt es nichts zu erwischen.")
            _ziehe(z, anderer, STRAFE_ERWISCHT, zufall)
            z.letztes = (sitz, "erwischt den anderen - zwei Karten ziehen")
            return z
        if sitz != z.dran:
            raise Regelverstoss("Du bist nicht dran.")
        if isinstance(gelesen, ZiehenZug):
            return self._ziehen(z, sitz, zufall)
        if isinstance(gelesen, WeiterZug):
            if not z.hat_gezogen:
                raise Regelverstoss("Erst ziehen, dann weitergeben.")
            z.hat_gezogen, z.gezogen = False, None
            z.letztes = (sitz, "gibt weiter")
            z.dran = self._naechster(sitz)
            return z
        return self._legen(z, sitz, gelesen)

    def _ziehen(self, z: BuntZustand, sitz: int, zufall: random.Random) -> BuntZustand:
        if z.strafe:
            anzahl = len(_ziehe(z, sitz, z.strafe, zufall))
            z.strafe = 0
            z.letztes = (sitz, f"zieht {_karten(anzahl)}")
            z.dran = self._naechster(sitz)
            return z
        if z.hat_gezogen:
            raise Regelverstoss("Du hast schon gezogen - leg die Karte oder gib weiter.")
        gezogen = _ziehe(z, sitz, 1, zufall)
        z.hat_gezogen = True
        z.gezogen = gezogen[0] if gezogen else None
        z.letztes = (sitz, "zieht eine Karte" if gezogen else "findet keine Karte mehr")
        return z

    def _legen(self, z: BuntZustand, sitz: int, zug: LegenZug) -> BuntZustand:
        hand = z.haende[sitz - 1]
        karte = zug.karte
        if karte not in hand:
            raise Regelverstoss("Diese Karte hast du nicht auf der Hand.")
        grund = _passt(z, karte)
        if grund:
            raise Regelverstoss(grund)
        if ist_bunt(karte) and zug.wunsch is None:
            raise Regelverstoss("Mit der bunten Karte wünschst du dir eine Farbe.")
        hand.remove(karte)
        z.ablage.append(karte)
        z.hat_gezogen, z.gezogen = False, None
        z.farbe = zug.wunsch if ist_bunt(karte) and zug.wunsch else farbe(karte)
        if len(hand) == 1 and zug.ruf:
            z.gerufen[sitz - 1] = True
        satz = f"legt {name(karte)}"
        nochmal = False
        match wert(karte):
            case "aus" if self.plaetze == 2:
                nochmal = True
                satz += " - nochmal"
            case "aus":
                aussetzer = self._naechster(sitz)
                z.dran = self._naechster(aussetzer)
                z.letztes = (sitz, f"{satz} - der Nächste setzt aus")
                return z
            case "plus2":
                z.strafe += 2
                satz += f" - {z.strafe} ziehen"
            case "plus4":
                z.strafe += 4
                satz += f", wünscht {FARBNAME[z.farbe]} - {z.strafe} ziehen"
            case "wunsch":
                satz += f", wünscht {FARBNAME[z.farbe]}"
        z.letztes = (sitz, satz)
        if not nochmal:
            z.dran = self._naechster(sitz)
        return z

    def _erwischbar(self, z: BuntZustand, sitz: int) -> int | None:
        """Wer aus dem anderen Team bei einer Karte steht und nicht gerufen hat."""
        for p in self._gegner(sitz):
            if len(z.haende[p - 1]) == 1 and not z.gerufen[p - 1]:
                return p
        return None

    def sicht(self, zustand: BuntZustand, sitz: int | None) -> BuntSicht:
        vorbei = self.ergebnis(zustand) is not None
        hand = sortiert(zustand.haende[sitz - 1]) if sitz else None
        dran = hand is not None and zustand.dran == sitz and not vorbei
        spielbar = [k for k in hand if _passt(zustand, k) is None] if hand and dran else []
        return BuntSicht(
            hand=hand,
            spielbar=spielbar,
            karten=[len(h) for h in zustand.haende],
            oben=zustand.ablage[-1],
            farbe=zustand.farbe,
            strafe=zustand.strafe,
            stapel=len(zustand.stapel),
            dran=None if vorbei else zustand.dran,
            hat_gezogen=zustand.hat_gezogen,
            gezogen=zustand.gezogen if dran else None,
            gerufen=list(zustand.gerufen),
            erwischbar=sitz is not None
            and not vorbei
            and self._erwischbar(zustand, sitz) is not None,
            letztes=zustand.letztes,
        )


class TeamKunterbunt(Kunterbunt):
    kennung: ClassVar[str] = "teambunt"
    titel: ClassVar[str] = "Kunterbunt im Team"
    modus = "teams"
    plaetze: ClassVar[int] = 4
    beschreibung: ClassVar[str] = "Zu viert ablegen - wird einer blank, gewinnt sein Team."
    ziel: ClassVar[str] = "Mit deinem Team als Erste eine Hand leer bekommen."
    ablauf: ClassVar[tuple[str, ...]] = (
        "Platz 1 und 3 spielen gegen 2 und 4. Gelegt wird reihum: 1, 2, 3, 4.",
        "Leg eine Karte, die in Farbe oder Wert zur obersten passt - oder zieh eine.",
        "Aussetzen: Der Nächste setzt aus. Plus 2 und Plus 4 treffen den Nächsten.",
        "Bunte Karten gehen immer. Du wünschst dir damit eine Farbe.",
        "Wird einer von euch blank, gewinnt euer Team.",
        "Bei der letzten Karte „Letzte!“ drücken - sonst erwischt euch das andere Team.",
    )


KUNTERBUNT = Kunterbunt()
TEAMBUNT = TeamKunterbunt()
