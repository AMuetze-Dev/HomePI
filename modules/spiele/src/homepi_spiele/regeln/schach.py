"""Schach nach den FIDE-Regeln.

Vollstaendig: Rochade (nicht aus, durch oder in ein Schach), en passant nur
im unmittelbar folgenden Zug, Umwandlung in Dame, Turm, Laeufer oder
Springer, Schachmatt und Patt. Unentschieden ausserdem bei zu wenig
Material, dreifacher Stellungswiederholung, nach 50 Zuegen ohne Bauernzug
und ohne Schlagen, und wenn beide sich auf Remis einigen.

Abweichend vom Turnier: Wiederholung und 50 Zuege werden nicht reklamiert,
sie beenden die Partie von selbst - zu zweit am Abend reklamiert niemand.

Das Brett ist eine Zeichenkette aus 64 Feldern, a1 zuerst, h8 zuletzt.
Grossbuchstaben sind Weiss (KQRBNP), Kleinbuchstaben Schwarz, ``.`` leer.
"""

from __future__ import annotations

import random
from collections.abc import Iterator, Mapping
from dataclasses import dataclass
from typing import Annotated, Any, ClassVar, Literal

from pydantic import BaseModel, Field, TypeAdapter

from . import Ergebnis, Regelverstoss, Spiel, gegner, lies_zug

START_FEN = "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1"

SPRINGER = ((1, 2), (2, 1), (2, -1), (1, -2), (-1, -2), (-2, -1), (-2, 1), (-1, 2))
KOENIG = ((1, 0), (1, 1), (0, 1), (-1, 1), (-1, 0), (-1, -1), (0, -1), (1, -1))
GERADE = ((1, 0), (-1, 0), (0, 1), (0, -1))
SCHRAEG = ((1, 1), (1, -1), (-1, 1), (-1, -1))

#: Umwandlung, wie sie auf einem deutschen Brett heisst.
UMWANDLUNG = {"D": "Q", "T": "R", "L": "B", "S": "N"}
ZURUECK = {v: k for k, v in UMWANDLUNG.items()}


def feldname(i: int) -> str:
    return "abcdefgh"[i % 8] + str(i // 8 + 1)


def feldnummer(name: str) -> int:
    if len(name) != 2 or name[0] not in "abcdefgh" or name[1] not in "12345678":
        raise Regelverstoss(f"Ein Feld „{name}“ gibt es nicht.")
    return (int(name[1]) - 1) * 8 + "abcdefgh".index(name[0])


def _weiss(figur: str) -> bool:
    return figur.isupper()


# ------------------------------------------------------------ Stellung


@dataclass(frozen=True, slots=True)
class ZugDaten:
    von: int
    nach: int
    #: Grossbuchstabe der neuen Figur (Q, R, B, N) bei einer Umwandlung.
    umwandlung: str | None = None


@dataclass(frozen=True, slots=True)
class Stellung:
    """Was fuer die Regeln zaehlt - schlank, damit die Zugerzeugung schnell
    bleibt. Der gespeicherte Zustand traegt dazu noch Verlauf und Uhr."""

    brett: str
    weiss: bool
    rochade: str
    ep: int | None


def _auf(x: int, y: int) -> int | None:
    return y * 8 + x if 0 <= x < 8 and 0 <= y < 8 else None


def angegriffen(brett: str, feld: int, durch_weiss: bool) -> bool:
    x, y = feld % 8, feld // 8

    def ist(i: int | None, figuren: str) -> bool:
        if i is None:
            return False
        f = brett[i]
        return f != "." and _weiss(f) == durch_weiss and f.upper() in figuren

    richtung = -1 if durch_weiss else 1  # von wo ein Bauer schlaegt
    if ist(_auf(x - 1, y + richtung), "P") or ist(_auf(x + 1, y + richtung), "P"):
        return True
    if any(ist(_auf(x + dx, y + dy), "N") for dx, dy in SPRINGER):
        return True
    if any(ist(_auf(x + dx, y + dy), "K") for dx, dy in KOENIG):
        return True
    for richtungen, figuren in ((GERADE, "RQ"), (SCHRAEG, "BQ")):
        for dx, dy in richtungen:
            nx, ny = x + dx, y + dy
            while (i := _auf(nx, ny)) is not None:
                if brett[i] != ".":
                    if ist(i, figuren):
                        return True
                    break
                nx, ny = nx + dx, ny + dy
    return False


def _koenig(brett: str, weiss: bool) -> int:
    return brett.index("K" if weiss else "k")


def im_schach(s: Stellung) -> bool:
    return angegriffen(s.brett, _koenig(s.brett, s.weiss), not s.weiss)


def _pseudo(s: Stellung) -> Iterator[ZugDaten]:
    brett, weiss = s.brett, s.weiss
    for von, figur in enumerate(brett):
        if figur == "." or _weiss(figur) != weiss:
            continue
        x, y = von % 8, von // 8
        art = figur.upper()

        def frei_oder_fremd(i: int) -> bool:
            return brett[i] == "." or _weiss(brett[i]) != weiss

        if art == "P":
            vor = 1 if weiss else -1
            grund = 1 if weiss else 6
            letzte = 7 if weiss else 0
            ziele: list[int] = []
            eins = _auf(x, y + vor)
            if eins is not None and brett[eins] == ".":
                ziele.append(eins)
                zwei = _auf(x, y + 2 * vor)
                if y == grund and zwei is not None and brett[zwei] == ".":
                    ziele.append(zwei)
            for dx in (-1, 1):
                schlag = _auf(x + dx, y + vor)
                if schlag is None:
                    continue
                if (brett[schlag] != "." and _weiss(brett[schlag]) != weiss) or schlag == s.ep:
                    ziele.append(schlag)
            for nach in ziele:
                if nach // 8 == letzte:
                    for neu in "QRBN":
                        yield ZugDaten(von, nach, neu)
                else:
                    yield ZugDaten(von, nach)
        elif art in "NK":
            for dx, dy in SPRINGER if art == "N" else KOENIG:
                nach_ = _auf(x + dx, y + dy)
                if nach_ is not None and frei_oder_fremd(nach_):
                    yield ZugDaten(von, nach_)
        else:
            richtungen = {"R": GERADE, "B": SCHRAEG, "Q": GERADE + SCHRAEG}[art]
            for dx, dy in richtungen:
                nx, ny = x + dx, y + dy
                while (i := _auf(nx, ny)) is not None:
                    if brett[i] == ".":
                        yield ZugDaten(von, i)
                    else:
                        if _weiss(brett[i]) != weiss:
                            yield ZugDaten(von, i)
                        break
                    nx, ny = nx + dx, ny + dy

    # Rochade: Rechte da, Weg frei, nicht aus, durch oder in ein Schach.
    reihe = 0 if weiss else 7
    koenig = reihe * 8 + 4
    if brett[koenig] == ("K" if weiss else "k") and not angegriffen(brett, koenig, not weiss):
        turm = "R" if weiss else "r"
        kurz, lang = ("K", "Q") if weiss else ("k", "q")
        if (
            kurz in s.rochade
            and brett[reihe * 8 + 7] == turm
            and brett[koenig + 1] == brett[koenig + 2] == "."
            and not angegriffen(brett, koenig + 1, not weiss)
            and not angegriffen(brett, koenig + 2, not weiss)
        ):
            yield ZugDaten(koenig, koenig + 2)
        if (
            lang in s.rochade
            and brett[reihe * 8] == turm
            and brett[koenig - 1] == brett[koenig - 2] == brett[koenig - 3] == "."
            and not angegriffen(brett, koenig - 1, not weiss)
            and not angegriffen(brett, koenig - 2, not weiss)
        ):
            yield ZugDaten(koenig, koenig - 2)


def mache(s: Stellung, zug: ZugDaten) -> Stellung:
    brett = list(s.brett)
    figur = brett[zug.von]
    art = figur.upper()
    brett[zug.von] = "."
    # en passant: der geschlagene Bauer steht neben dem Ziel, nicht darauf.
    if art == "P" and zug.nach == s.ep:
        brett[zug.nach + (-8 if s.weiss else 8)] = "."
    if art == "K" and abs(zug.nach - zug.von) == 2:
        if zug.nach > zug.von:
            brett[zug.von + 1], brett[zug.von + 3] = brett[zug.von + 3], "."
        else:
            brett[zug.von - 1], brett[zug.von - 4] = brett[zug.von - 4], "."
    if zug.umwandlung:
        figur = zug.umwandlung if s.weiss else zug.umwandlung.lower()
    brett[zug.nach] = figur

    rochade = s.rochade
    for feld, rechte in ((4, "KQ"), (60, "kq"), (0, "Q"), (7, "K"), (56, "q"), (63, "k")):
        if zug.von == feld or zug.nach == feld:
            rochade = "".join(r for r in rochade if r not in rechte)
    ep = (zug.von + zug.nach) // 2 if art == "P" and abs(zug.nach - zug.von) == 16 else None
    return Stellung(brett="".join(brett), weiss=not s.weiss, rochade=rochade, ep=ep)


def zuege(s: Stellung) -> list[ZugDaten]:
    """Alle legalen Zuege: kein eigener Koenig bleibt im Schach stehen."""
    return [
        z
        for z in _pseudo(s)
        if not angegriffen((n := mache(s, z)).brett, _koenig(n.brett, s.weiss), not s.weiss)
    ]


def perft(zustand: SchachZustand, tiefe: int) -> int:
    def zaehle(s: Stellung, t: int) -> int:
        alle = zuege(s)
        if t == 1:
            return len(alle)
        return sum(zaehle(mache(s, z), t - 1) for z in alle)

    return zaehle(_stellung(zustand), tiefe)


def _schluessel(s: Stellung) -> str:
    """Fuer die Wiederholung: gleiche Stellung, gleiche Rechte, gleicher Zug.
    Ein en-passant-Feld zaehlt nur, wenn dort wirklich geschlagen werden kann."""
    ep = s.ep if s.ep is not None and any(z.nach == s.ep for z in zuege(s)) else None
    return f"{s.brett} {'w' if s.weiss else 'b'} {s.rochade} {ep}"


def zu_wenig_material(brett: str) -> bool:
    rest = sorted(f for f in brett if f not in ".Kk")
    if not rest:
        return True
    if len(rest) == 1 and rest[0].upper() in "BN":
        return True
    # Je ein Laeufer, beide auf derselben Farbe.
    if sorted(f.upper() for f in rest) == ["B", "B"] and rest[0] != rest[1]:
        felder = [i for i, f in enumerate(brett) if f in "Bb"]
        return len({(i % 8 + i // 8) % 2 for i in felder}) == 1
    return False


# ---------------------------------------------------------- Zustand


class SchachZustand(BaseModel):
    brett: str
    weiss_am_zug: bool
    rochade: str
    ep: int | None = None
    halbzuege: int = 0
    zugnummer: int = 1
    #: Welcher Platz Weiss spielt - wer die Partie beginnt.
    weiss: int = 1
    stellungen: list[str] = Field(default_factory=list)
    letzter: list[int] | None = None
    notation: list[str] = Field(default_factory=list)
    geschlagen: list[str] = Field(default_factory=list)
    remis_angeboten: int | None = None
    remis_vereinbart: bool = False


def _stellung(z: SchachZustand) -> Stellung:
    return Stellung(brett=z.brett, weiss=z.weiss_am_zug, rochade=z.rochade, ep=z.ep)


def aus_fen(fen: str, weiss: int = 1) -> SchachZustand:
    teile = fen.split()
    reihen = teile[0].split("/")
    brett = ["."] * 64
    for r, reihe in enumerate(reihen):
        y = 7 - r
        x = 0
        for zeichen in reihe:
            if zeichen.isdigit():
                x += int(zeichen)
            else:
                brett[y * 8 + x] = zeichen
                x += 1
    s = Stellung(
        brett="".join(brett),
        weiss=teile[1] == "w",
        rochade="" if teile[2] == "-" else teile[2],
        ep=None if teile[3] == "-" else feldnummer(teile[3]),
    )
    return SchachZustand(
        brett=s.brett,
        weiss_am_zug=s.weiss,
        rochade=s.rochade,
        ep=s.ep,
        halbzuege=int(teile[4]) if len(teile) > 4 else 0,
        zugnummer=int(teile[5]) if len(teile) > 5 else 1,
        weiss=weiss,
        stellungen=[_schluessel(s)],
    )


def legale_zuege(z: SchachZustand) -> list[ZugDaten]:
    return zuege(_stellung(z))


# ------------------------------------------------------------- Zuege


class Ziehen(BaseModel):
    art: Literal["zug"]
    von: str
    nach: str
    umwandlung: Literal["D", "T", "L", "S"] | None = None


class RemisAnbieten(BaseModel):
    art: Literal["remis_anbieten"]


class RemisAnnehmen(BaseModel):
    art: Literal["remis_annehmen"]


class RemisAblehnen(BaseModel):
    art: Literal["remis_ablehnen"]


_ZUG: TypeAdapter[Ziehen | RemisAnbieten | RemisAnnehmen | RemisAblehnen] = TypeAdapter(
    Annotated[
        Ziehen | RemisAnbieten | RemisAnnehmen | RemisAblehnen,
        Field(discriminator="art"),
    ]
)


class SchachSicht(BaseModel):
    spiel: Literal["schach"] = "schach"
    #: 64 Felder, a1 zuerst: "wK", "bP" oder leer.
    felder: list[str]
    #: Der Platz, der Weiss spielt.
    weiss: int
    dran: int | None
    schach: bool
    #: Der letzte Zug als zwei Feldnamen.
    letzter: list[str] | None
    #: Nur fuer den Platz am Zug: von welchem Feld wohin es geht.
    zuege: dict[str, list[str]]
    geschlagen: list[str]
    notation: list[str]
    remis_angeboten: int | None


def _code(figur: str) -> str:
    return ("w" if _weiss(figur) else "b") + figur.upper()


class Schach(Spiel[SchachZustand]):
    kennung: ClassVar[str] = "schach"
    titel: ClassVar[str] = "Schach"
    familie = "brett"
    beschreibung: ClassVar[str] = "Mit allem: Rochade, en passant, Umwandlung, Patt."
    ziel: ClassVar[str] = "Den König des anderen schachmatt setzen - angegriffen und ohne Ausweg."
    ablauf: ClassVar[tuple[str, ...]] = (
        (
            "Weiß beginnt. Jede Figur zieht auf ihre Art: Turm gerade, Läufer schräg, "
            "Dame beides, Springer im Haken, König ein Feld, Bauer nach vorn und schlägt "
            "schräg."
        ),
        "Tipp eine eigene Figur an - die erlaubten Felder leuchten auf. Dann tipp das Ziel.",
        (
            "Sonderzüge gehen auch: Rochade, en passant und die Umwandlung eines Bauern "
            "auf der letzten Reihe."
        ),
        (
            "Kann der König nicht ziehen, steht aber nicht im Schach, ist es Patt und "
            "damit unentschieden."
        ),
    )
    zustand_typ: ClassVar[type[BaseModel]] = SchachZustand

    def neu(self, beginner: int, zufall: random.Random) -> SchachZustand:
        return aus_fen(START_FEN, weiss=beginner)

    def _platz(self, z: SchachZustand, weiss: bool) -> int:
        return z.weiss if weiss else gegner(z.weiss)

    def ergebnis(self, zustand: SchachZustand) -> Ergebnis | None:
        if zustand.remis_vereinbart:
            return Ergebnis(gewinner=None, grund="Remis vereinbart")
        s = _stellung(zustand)
        if not zuege(s):
            if im_schach(s):
                return Ergebnis(gewinner=self._platz(zustand, not s.weiss), grund="Schachmatt")
            return Ergebnis(gewinner=None, grund="Patt")
        if zu_wenig_material(s.brett):
            return Ergebnis(gewinner=None, grund="Zu wenig Material")
        if zustand.stellungen and zustand.stellungen.count(zustand.stellungen[-1]) >= 3:
            return Ergebnis(gewinner=None, grund="Dreifache Wiederholung")
        if zustand.halbzuege >= 100:
            return Ergebnis(gewinner=None, grund="50-Züge-Regel")
        return None

    def am_zug(self, zustand: SchachZustand) -> frozenset[int]:
        if self.ergebnis(zustand) is not None:
            return frozenset()
        return frozenset({self._platz(zustand, zustand.weiss_am_zug)})

    def ziehen(
        self, zustand: SchachZustand, sitz: int, zug: Mapping[str, Any], zufall: random.Random
    ) -> SchachZustand:
        gelesen = lies_zug(_ZUG, zug)
        if self.ergebnis(zustand) is not None:
            raise Regelverstoss("Die Partie ist vorbei.")
        z = zustand.model_copy(deep=True)

        if isinstance(gelesen, RemisAnbieten):
            z.remis_angeboten = sitz
            return z
        if isinstance(gelesen, RemisAnnehmen | RemisAblehnen):
            if z.remis_angeboten is None or z.remis_angeboten == sitz:
                raise Regelverstoss("Es liegt kein Remisangebot des anderen vor.")
            z.remis_angeboten = None
            z.remis_vereinbart = isinstance(gelesen, RemisAnnehmen)
            return z

        if self._platz(z, z.weiss_am_zug) != sitz:
            raise Regelverstoss("Du bist nicht dran.")
        von, nach = feldnummer(gelesen.von), feldnummer(gelesen.nach)
        s = _stellung(z)
        moeglich = [m for m in zuege(s) if m.von == von and m.nach == nach]
        if not moeglich:
            raise Regelverstoss("Dieser Zug ist nicht erlaubt.")
        umwandlung = UMWANDLUNG[gelesen.umwandlung] if gelesen.umwandlung else None
        if moeglich[0].umwandlung is not None:
            if umwandlung is None:
                raise Regelverstoss("Worin soll sich der Bauer umwandeln?")
            gewaehlt = ZugDaten(von, nach, umwandlung)
        else:
            gewaehlt = moeglich[0]

        figur = s.brett[von]
        ziel = s.brett[nach]
        en_passant = figur.upper() == "P" and nach == s.ep
        geschlagen = ("p" if s.weiss else "P") if en_passant else (ziel if ziel != "." else None)
        neu = mache(s, gewaehlt)

        z.brett, z.weiss_am_zug, z.rochade, z.ep = neu.brett, neu.weiss, neu.rochade, neu.ep
        z.halbzuege = 0 if figur.upper() == "P" or geschlagen else z.halbzuege + 1
        if not s.weiss:
            z.zugnummer += 1
        z.letzter = [von, nach]
        if geschlagen:
            z.geschlagen.append(_code(geschlagen))
        z.remis_angeboten = None
        z.stellungen.append(_schluessel(neu))
        z.notation.append(self._notation(s, gewaehlt, geschlagen is not None, neu))
        return z

    @staticmethod
    def _notation(s: Stellung, zug: ZugDaten, schlag: bool, neu: Stellung) -> str:
        figur = s.brett[zug.von].upper()
        if figur == "K" and abs(zug.nach - zug.von) == 2:
            text = "0-0" if zug.nach > zug.von else "0-0-0"
        else:
            vor = "" if figur == "P" else {"K": "K", "Q": "D", "R": "T", "B": "L", "N": "S"}[figur]
            text = f"{vor}{feldname(zug.von)}{'x' if schlag else '-'}{feldname(zug.nach)}"
            if zug.umwandlung:
                text += ZURUECK[zug.umwandlung]
        if im_schach(neu):
            text += "#" if not zuege(neu) else "+"
        return text

    def sicht(self, zustand: SchachZustand, sitz: int | None) -> SchachSicht:
        s = _stellung(zustand)
        dran = next(iter(self.am_zug(zustand)), None)
        moegliche: dict[str, list[str]] = {}
        if sitz is not None and sitz == dran:
            for m in zuege(s):
                ziele = moegliche.setdefault(feldname(m.von), [])
                if feldname(m.nach) not in ziele:
                    ziele.append(feldname(m.nach))
        return SchachSicht(
            felder=["" if f == "." else _code(f) for f in zustand.brett],
            weiss=zustand.weiss,
            dran=dran,
            schach=im_schach(s),
            letzter=[feldname(i) for i in zustand.letzter] if zustand.letzter else None,
            zuege=moegliche,
            geschlagen=zustand.geschlagen,
            notation=zustand.notation,
            remis_angeboten=zustand.remis_angeboten,
        )


SCHACH = Schach()
