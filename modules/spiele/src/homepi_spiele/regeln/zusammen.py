"""Zu zweit gegen das Spiel: Lotse und Flucht.

- **Lotse:** Einer steuert ein Boot durch eine See voller Riffe - und sieht
  sie nicht. Der andere sieht die Karte, darf aber nicht steuern: Er sagt
  an oder schickt Zeichen. Drei Schrammen, und das Boot sinkt.
- **Flucht:** Das Wasser steigt. Beide müssen zum Turm, bevor die Flut sie
  einholt. Was als Nächstes überflutet wird, ist vorher nass - wer einen
  Sandsack legt, hält es auf.
"""

from __future__ import annotations

import random
from collections import deque
from collections.abc import Mapping
from typing import Any, ClassVar, Literal

from pydantic import BaseModel, Field, TypeAdapter

from . import Ergebnis, Modus, Regelverstoss, lies_zug
from . import Spiel as _Spiel

Richtung = Literal["hoch", "runter", "links", "rechts"]
SCHRITT = {"hoch": (0, -1), "runter": (0, 1), "links": (-1, 0), "rechts": (1, 0)}


def _nachbarn(feld: int, breite: int, hoehe: int) -> list[int]:
    y, x = divmod(feld, breite)
    return [
        (y + dy) * breite + x + dx
        for dx, dy in SCHRITT.values()
        if 0 <= x + dx < breite and 0 <= y + dy < hoehe
    ]


def _schritt(feld: int, richtung: str, breite: int, hoehe: int) -> int | None:
    y, x = divmod(feld, breite)
    dx, dy = SCHRITT[richtung]
    if 0 <= x + dx < breite and 0 <= y + dy < hoehe:
        return (y + dy) * breite + x + dx
    return None


def weg_frei(gesperrt: list[int], start: int, ziel: int, breite: int, hoehe: int = 0) -> bool:
    hoehe = hoehe or breite
    zu = set(gesperrt)
    gesehen = {start}
    offen = deque([start])
    while offen:
        feld = offen.popleft()
        if feld == ziel:
            return True
        for n in _nachbarn(feld, breite, hoehe):
            if n not in zu and n not in gesehen:
                gesehen.add(n)
                offen.append(n)
    return False


# ------------------------------------------------------------------- Lotse

SEE = 8
RIFFE = 18
SCHRAMMEN = 3


class LotsenZustand(BaseModel):
    breite: int = SEE
    steuer: int
    lotse: int
    riffe: list[int]
    boot: int
    hafen: int
    spur: list[int] = []
    #: Riffe, auf die das Boot schon gelaufen ist - die sieht dann jeder.
    getroffen: list[int] = []
    schrammen: int = 0
    zuege: int = 0
    #: Das letzte Zeichen des Lotsen und eine laufende Nummer.
    zeichen: tuple[str, int] | None = None
    aufgegeben: bool = False


class FahrZug(BaseModel):
    art: Literal["fahren"]
    richtung: Richtung


class ZeichenZug(BaseModel):
    art: Literal["zeichen"]
    richtung: Literal["hoch", "runter", "links", "rechts", "halt"]


_LOTSEN_ZUG: TypeAdapter[FahrZug | ZeichenZug] = TypeAdapter(FahrZug | ZeichenZug)


class LotsenSicht(BaseModel):
    spiel: Literal["lotse"] = "lotse"
    rolle: Literal["steuer", "lotse"] | None
    steuer: int
    lotse: int
    breite: int
    #: Für den Lotsen alle, sonst nur die schon getroffenen.
    riffe: list[int]
    boot: int
    hafen: int
    spur: list[int]
    schrammen: int
    schrammen_max: int = SCHRAMMEN
    zuege: int
    zeichen: tuple[str, int] | None


class Lotse(_Spiel[LotsenZustand]):
    kennung: ClassVar[str] = "lotse"
    titel: ClassVar[str] = "Lotse"
    familie = "raten"
    modus: ClassVar[Modus] = "gemeinsam"
    beschreibung: ClassVar[str] = "Einer sieht die Riffe, der andere steuert - blind."
    ziel: ClassVar[str] = "Das Boot in den Hafen bringen, bevor es sinkt."
    ablauf: ClassVar[tuple[str, ...]] = (
        "Wer die Partie beginnt, steuert. Er sieht nur das Boot und den Hafen.",
        "Der Lotse sieht alle Riffe, darf aber nicht steuern - er sagt an oder schickt Zeichen.",
        "Läuft das Boot auf ein Riff, bekommt es eine Schramme und bleibt stehen.",
        "Nach drei Schrammen sinkt es. Für die nächste Fahrt tauscht ihr die Rollen.",
    )
    zustand_typ: ClassVar[type[BaseModel]] = LotsenZustand

    def neu(self, beginner: int, zufall: random.Random) -> LotsenZustand:
        boot = (SEE - 1) * SEE
        hafen = SEE - 1
        frei = [f for f in range(SEE * SEE) if f not in (boot, hafen)]
        while True:
            riffe = sorted(zufall.sample(frei, RIFFE))
            if weg_frei(riffe, boot, hafen, SEE):
                break
        return LotsenZustand(
            steuer=beginner, lotse=3 - beginner, riffe=riffe, boot=boot, hafen=hafen, spur=[boot]
        )

    def ergebnis(self, zustand: LotsenZustand) -> Ergebnis | None:
        if zustand.boot == zustand.hafen:
            schrammen = (
                "ohne Schramme"
                if not zustand.schrammen
                else f"mit {zustand.schrammen} Schramme{'n' if zustand.schrammen > 1 else ''}"
            )
            return Ergebnis(
                gewinner=None,
                grund=f"Im Hafen - nach {zustand.zuege} Zügen, {schrammen}",
                gemeinsam=True,
                geschafft=True,
            )
        if zustand.schrammen >= SCHRAMMEN:
            return Ergebnis(gewinner=None, grund="Gesunken - drei Schrammen", gemeinsam=True)
        if zustand.aufgegeben:
            return Ergebnis(gewinner=None, grund="Aufgegeben", gemeinsam=True)
        return None

    def am_zug(self, zustand: LotsenZustand) -> frozenset[int]:
        return frozenset() if self.ergebnis(zustand) else frozenset({1, 2})

    def aufloesen(self, zustand: LotsenZustand) -> LotsenZustand:
        return zustand.model_copy(update={"aufgegeben": True})

    def ziehen(
        self, zustand: LotsenZustand, sitz: int, zug: Mapping[str, Any], zufall: random.Random
    ) -> LotsenZustand:
        gelesen = lies_zug(_LOTSEN_ZUG, zug)
        if self.ergebnis(zustand) is not None:
            raise Regelverstoss("Die Fahrt ist vorbei.")
        z = zustand.model_copy(deep=True)
        if isinstance(gelesen, ZeichenZug):
            if sitz != z.lotse:
                raise Regelverstoss("Zeichen gibt der Lotse - du steuerst.")
            nummer = z.zeichen[1] + 1 if z.zeichen else 1
            z.zeichen = (gelesen.richtung, nummer)
            return z
        if sitz != z.steuer:
            raise Regelverstoss("Du bist der Lotse - es steuert, wer am Ruder sitzt.")
        ziel = _schritt(z.boot, gelesen.richtung, z.breite, z.breite)
        if ziel is None:
            raise Regelverstoss("Dort ist der Rand der Karte.")
        z.zuege += 1
        if ziel in z.riffe:
            z.schrammen += 1
            if ziel not in z.getroffen:
                z.getroffen.append(ziel)
            return z
        z.boot = ziel
        z.spur.append(ziel)
        return z

    def sicht(self, zustand: LotsenZustand, sitz: int | None) -> LotsenSicht:
        rolle: Literal["steuer", "lotse"] | None = (
            "lotse" if sitz == zustand.lotse else "steuer" if sitz == zustand.steuer else None
        )
        vorbei = self.ergebnis(zustand) is not None
        # Am Ende sieht jeder, wo die Riffe lagen.
        riffe = zustand.riffe if rolle == "lotse" or vorbei else sorted(zustand.getroffen)
        return LotsenSicht(
            rolle=rolle,
            steuer=zustand.steuer,
            lotse=zustand.lotse,
            breite=zustand.breite,
            riffe=riffe,
            boot=zustand.boot,
            hafen=zustand.hafen,
            spur=zustand.spur,
            schrammen=zustand.schrammen,
            zuege=zustand.zuege,
            zeichen=zustand.zeichen,
        )


# ------------------------------------------------------------------ Flucht

INSEL = 7
AKTIONEN = 2
SAECKE = 2

Feld = Literal["land", "nass", "wasser", "damm", "turm"]


class FluchtZustand(BaseModel):
    breite: int = INSEL
    felder: list[str]
    figuren: list[int]
    turm: int
    dran: int
    aktionen: int = 0
    saecke: list[int] = [SAECKE, SAECKE]
    gerettet: list[bool] = [False, False]
    runde: int = 0
    #: Wer vom Wasser eingeholt wurde.
    ertrunken: int | None = None
    aufgegeben: bool = False


class GehZug(BaseModel):
    art: Literal["gehen", "damm"]
    feld: int = Field(ge=0)


class FertigZug(BaseModel):
    art: Literal["fertig"]


_FLUCHT_ZUG: TypeAdapter[GehZug | FertigZug] = TypeAdapter(GehZug | FertigZug)


class FluchtSicht(BaseModel):
    spiel: Literal["flucht"] = "flucht"
    breite: int
    felder: list[str]
    figuren: list[int]
    turm: int
    dran: int | None
    aktionen: int
    aktionen_max: int = AKTIONEN
    saecke: list[int]
    gerettet: list[bool]
    runde: int


def _flut(z: FluchtZustand, zufall: random.Random) -> None:
    """Nasses wird Wasser; dann werden neue Felder am Wasser nass."""
    for i, f in enumerate(z.felder):
        if f == "nass":
            z.felder[i] = "wasser"
    for s, feld in enumerate(z.figuren, 1):
        if z.felder[feld] == "wasser" and not z.gerettet[s - 1] and z.ertrunken is None:
            z.ertrunken = s
    _neu_nass(z, zufall)


def _neu_nass(z: FluchtZustand, zufall: random.Random) -> None:
    anzahl = 1 + z.runde // 3
    rand = sorted(
        {
            n
            for i, f in enumerate(z.felder)
            if f == "wasser"
            for n in _nachbarn(i, z.breite, z.breite)
            if z.felder[n] == "land"
        }
    )
    for feld in zufall.sample(rand, min(anzahl, len(rand))):
        z.felder[feld] = "nass"


class Flucht(_Spiel[FluchtZustand]):
    kennung: ClassVar[str] = "flucht"
    titel: ClassVar[str] = "Flucht"
    familie = "brett"
    modus: ClassVar[Modus] = "gemeinsam"
    beschreibung: ClassVar[str] = "Das Wasser steigt - beide müssen zum Turm."
    ziel: ClassVar[str] = "Beide erreichen den Turm, bevor die Flut sie einholt."
    ablauf: ClassVar[tuple[str, ...]] = (
        "Ihr seid abwechselnd dran, jeder mit zwei Aktionen.",
        "Eine Aktion ist ein Schritt auf ein Nachbarfeld - oder ein Sandsack.",
        "Nach jedem Zug steigt das Wasser: Nasse Felder werden überflutet, neue werden nass.",
        "Ein Sandsack auf einem Feld neben dir (oder deinem eigenen) hält es für immer trocken.",
        "Wer auf einem Feld steht, das überflutet wird, ertrinkt - dann habt ihr beide verloren.",
        "Mit der Zeit steigt das Wasser schneller.",
    )
    zustand_typ: ClassVar[type[BaseModel]] = FluchtZustand

    def neu(self, beginner: int, zufall: random.Random) -> FluchtZustand:
        n = INSEL * INSEL
        felder = ["land"] * n
        felder[0] = felder[n - 1] = "wasser"
        turm = INSEL - 1
        felder[turm] = "turm"
        start = (INSEL - 1) * INSEL
        z = FluchtZustand(felder=felder, figuren=[start, start + 1], turm=turm, dran=beginner)
        _neu_nass(z, zufall)
        return z

    def ergebnis(self, zustand: FluchtZustand) -> Ergebnis | None:
        if all(zustand.gerettet):
            return Ergebnis(
                gewinner=None,
                grund=f"Beide am Turm - nach {zustand.runde} Zügen",
                gemeinsam=True,
                geschafft=True,
            )
        if zustand.ertrunken is not None:
            return Ergebnis(gewinner=None, grund="Die Flut war schneller", gemeinsam=True)
        if zustand.aufgegeben:
            return Ergebnis(gewinner=None, grund="Aufgegeben", gemeinsam=True)
        return None

    def am_zug(self, zustand: FluchtZustand) -> frozenset[int]:
        return frozenset() if self.ergebnis(zustand) else frozenset({zustand.dran})

    def aufloesen(self, zustand: FluchtZustand) -> FluchtZustand:
        return zustand.model_copy(update={"aufgegeben": True})

    def ziehen(
        self, zustand: FluchtZustand, sitz: int, zug: Mapping[str, Any], zufall: random.Random
    ) -> FluchtZustand:
        gelesen = lies_zug(_FLUCHT_ZUG, zug)
        if self.ergebnis(zustand) is not None:
            raise Regelverstoss("Die Partie ist vorbei.")
        if sitz != zustand.dran:
            raise Regelverstoss("Du bist nicht dran.")
        z = zustand.model_copy(deep=True)
        if isinstance(gelesen, GehZug):
            hier = z.figuren[sitz - 1]
            feld = gelesen.feld
            if feld >= len(z.felder):
                raise Regelverstoss("Dieses Feld gibt es nicht.")
            nah = feld in _nachbarn(hier, z.breite, z.breite)
            if gelesen.art == "gehen":
                if not nah:
                    raise Regelverstoss("Gegangen wird auf ein Nachbarfeld - nicht schräg.")
                if z.felder[feld] == "wasser":
                    raise Regelverstoss("Dort ist schon Wasser.")
                z.figuren[sitz - 1] = feld
                if feld == z.turm:
                    z.gerettet[sitz - 1] = True
            else:
                if not (nah or feld == hier):
                    raise Regelverstoss("Ein Sandsack kommt auf dein Feld oder ein Nachbarfeld.")
                if z.saecke[sitz - 1] <= 0:
                    raise Regelverstoss("Du hast keine Sandsäcke mehr.")
                if z.felder[feld] not in ("land", "nass"):
                    raise Regelverstoss("Dort hilft kein Sandsack mehr.")
                z.felder[feld] = "damm"
                z.saecke[sitz - 1] -= 1
            z.aktionen += 1
            if z.aktionen < AKTIONEN and not z.gerettet[sitz - 1]:
                return z
            if all(z.gerettet):
                return z
        self._weiter(z, zufall)
        return z

    @staticmethod
    def _weiter(z: FluchtZustand, zufall: random.Random) -> None:
        _flut(z, zufall)
        z.runde += 1
        z.aktionen = 0
        anderer = 3 - z.dran
        if not z.gerettet[anderer - 1]:
            z.dran = anderer

    def sicht(self, zustand: FluchtZustand, sitz: int | None) -> FluchtSicht:
        return FluchtSicht(
            breite=zustand.breite,
            felder=zustand.felder,
            figuren=zustand.figuren,
            turm=zustand.turm,
            dran=None if self.ergebnis(zustand) else zustand.dran,
            aktionen=zustand.aktionen,
            saecke=zustand.saecke,
            gerettet=zustand.gerettet,
            runde=zustand.runde,
        )


LOTSE = Lotse()
FLUCHT = Flucht()
