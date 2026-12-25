"""Schiffe versenken.

Regeln, wie sie hier gelten:

- Feld 10 x 10, Flotte: Traeger (5), Schlachtschiff (4), Kreuzer (3),
  U-Boot (3), Zerstoerer (2).
- Schiffe liegen waagrecht oder senkrecht und beruehren sich nicht, auch
  nicht ueber Eck.
- Beide stellen gleichzeitig auf. Wer fertig ist, meldet sich bereit und
  kann das zuruecknehmen, solange der andere noch aufstellt.
- Wer trifft, schiesst noch einmal. Wer ins Wasser schiesst, gibt ab.
- Ein Schiff ist versenkt, wenn jedes seiner Felder getroffen ist; dann
  sieht es auch der Gegner. Wer zuerst die ganze Flotte versenkt, gewinnt.
"""

from __future__ import annotations

import random
from collections.abc import Iterable, Mapping
from typing import Annotated, Any, ClassVar, Literal

from pydantic import BaseModel, Field, TypeAdapter

from . import Ergebnis, Regelverstoss, Spiel, gegner, lies_zug

GROESSE = 10
FLOTTE: tuple[tuple[str, int], ...] = (
    ("Träger", 5),
    ("Schlachtschiff", 4),
    ("Kreuzer", 3),
    ("U-Boot", 3),
    ("Zerstörer", 2),
)

Feld = tuple[int, int]


# ------------------------------------------------------------------ Zustand


class Schiff(BaseModel):
    x: int
    y: int
    waagrecht: bool


def _leer() -> list[Schiff | None]:
    return [None] * len(FLOTTE)


class Seite(BaseModel):
    """Das Feld eines Spielers: seine Schiffe und was darauf geschossen wurde."""

    schiffe: list[Schiff | None] = Field(default_factory=lambda: _leer())
    bereit: bool = False
    beschossen: list[Feld] = Field(default_factory=list)


class LetzterSchuss(BaseModel):
    sitz: int
    x: int
    y: int
    ergebnis: Literal["wasser", "treffer", "versenkt"]


class SchiffeZustand(BaseModel):
    seiten: list[Seite]
    beginner: int
    dran: int
    letzter: LetzterSchuss | None = None


# -------------------------------------------------------------------- Zuege


class Setzen(BaseModel):
    art: Literal["setzen"]
    schiff: int = Field(ge=0, lt=len(FLOTTE))
    x: int
    y: int
    waagrecht: bool


class Entfernen(BaseModel):
    art: Literal["entfernen"]
    schiff: int = Field(ge=0, lt=len(FLOTTE))


class Zufall(BaseModel):
    art: Literal["zufall"]


class Bereit(BaseModel):
    art: Literal["bereit"]


class Zurueck(BaseModel):
    art: Literal["zurueck"]


class Schuss(BaseModel):
    art: Literal["schuss"]
    x: int
    y: int


_ZUG: TypeAdapter[Setzen | Entfernen | Zufall | Bereit | Zurueck | Schuss] = TypeAdapter(
    Annotated[
        Setzen | Entfernen | Zufall | Bereit | Zurueck | Schuss,
        Field(discriminator="art"),
    ]
)


# -------------------------------------------------------------------- Sicht


class SchiffSicht(BaseModel):
    name: str
    laenge: int
    x: int
    y: int
    waagrecht: bool


class SchussSicht(BaseModel):
    x: int
    y: int
    ergebnis: Literal["wasser", "treffer", "versenkt"]


class FeldSicht(BaseModel):
    schiffe: list[SchiffSicht]
    schuesse: list[SchussSicht]


class FlottenEintrag(BaseModel):
    name: str
    laenge: int
    versenkt: bool
    #: Nur fuer die eigene Flotte beim Aufstellen; sonst ``None``.
    gesetzt: bool | None = None


class SchiffeSicht(BaseModel):
    spiel: Literal["schiffe"] = "schiffe"
    phase: Literal["aufstellen", "gefecht", "ende"]
    groesse: int = GROESSE
    #: ``felder[0]`` ist das Feld von Spieler 1, ``felder[1]`` das von Spieler 2.
    felder: list[FeldSicht]
    flotten: list[list[FlottenEintrag]]
    bereit: list[bool]
    dran: int | None
    letzter_schuss: LetzterSchuss | None


# ------------------------------------------------------------------- Regeln


def felder(schiff: Schiff, laenge: int) -> list[Feld]:
    if schiff.waagrecht:
        return [(schiff.x + i, schiff.y) for i in range(laenge)]
    return [(schiff.x, schiff.y + i) for i in range(laenge)]


def _im_feld(x: int, y: int) -> bool:
    return 0 <= x < GROESSE and 0 <= y < GROESSE


def _platz_frei(seite: Seite, index: int, schiff: Schiff) -> str | None:
    """Warum das Schiff dort nicht liegen darf - ``None``, wenn es darf."""
    neu = felder(schiff, FLOTTE[index][1])
    if not all(_im_feld(x, y) for x, y in neu):
        return "Das Schiff ragt aus dem Feld."
    belegt = {
        f
        for j, anderes in enumerate(seite.schiffe)
        if anderes is not None and j != index
        for f in felder(anderes, FLOTTE[j][1])
    }
    for x, y in neu:
        if any((x + dx, y + dy) in belegt for dx in (-1, 0, 1) for dy in (-1, 0, 1)):
            return "Schiffe dürfen sich nicht berühren, auch nicht über Eck."
    return None


def _vollstaendig(seite: Seite) -> bool:
    return all(s is not None for s in seite.schiffe)


def _versenkt(seite: Seite, index: int) -> bool:
    schiff = seite.schiffe[index]
    if schiff is None:
        return False
    getroffen = set(seite.beschossen)
    return all(f in getroffen for f in felder(schiff, FLOTTE[index][1]))


def _schiff_auf(seite: Seite, feld: Feld) -> int | None:
    for i, schiff in enumerate(seite.schiffe):
        if schiff is not None and feld in felder(schiff, FLOTTE[i][1]):
            return i
    return None


def _ergebnis_auf(seite: Seite, feld: Feld) -> Literal["wasser", "treffer", "versenkt"]:
    index = _schiff_auf(seite, feld)
    if index is None:
        return "wasser"
    return "versenkt" if _versenkt(seite, index) else "treffer"


def _flotte_versenkt(seite: Seite) -> bool:
    return _vollstaendig(seite) and all(_versenkt(seite, i) for i in range(len(FLOTTE)))


def _zufaellig(zufall: random.Random) -> list[Schiff | None]:
    """Eine regelgerechte Aufstellung. Laeuft sich eine Verteilung fest - auf
    einem vollen Feld findet das letzte Schiff keinen Platz mehr -, wird
    neu begonnen; bei dieser Flotte kommt das kaum vor."""
    while True:
        seite = Seite()
        for index, (_, laenge) in enumerate(FLOTTE):
            for _ in range(200):
                waagrecht = zufall.random() < 0.5
                weit = GROESSE - (laenge if waagrecht else 1)
                hoch = GROESSE - (1 if waagrecht else laenge)
                kandidat = Schiff(
                    x=zufall.randint(0, weit), y=zufall.randint(0, hoch), waagrecht=waagrecht
                )
                if _platz_frei(seite, index, kandidat) is None:
                    seite.schiffe[index] = kandidat
                    break
            else:
                break
        if _vollstaendig(seite):
            return seite.schiffe


class Schiffe(Spiel[SchiffeZustand]):
    kennung: ClassVar[str] = "schiffe"
    titel: ClassVar[str] = "Schiffe versenken"
    familie = "brett"
    beschreibung: ClassVar[str] = (
        "Flotte verdeckt aufstellen, abwechselnd schießen. Wer trifft, schießt nochmal."
    )
    ziel: ClassVar[str] = "Die ganze Flotte des anderen versenken, bevor er deine erwischt."
    ablauf: ClassVar[tuple[str, ...]] = (
        (
            "Beide stellen gleichzeitig fünf Schiffe auf ein Feld von 10 mal 10 - "
            "waagrecht oder senkrecht, ohne dass sie sich berühren, auch nicht über Eck."
        ),
        (
            "Wer fertig ist, tippt auf Bereit. Dann wird abwechselnd auf ein Feld des "
            "anderen geschossen."
        ),
        "Treffer: Du darfst gleich noch einmal. Wasser: Der andere ist dran.",
        "Ist jedes Feld eines Schiffs getroffen, ist es versenkt - dann sehen es beide.",
    )
    zustand_typ: ClassVar[type[BaseModel]] = SchiffeZustand

    def neu(self, beginner: int, zufall: random.Random) -> SchiffeZustand:
        return SchiffeZustand(seiten=[Seite(), Seite()], beginner=beginner, dran=beginner)

    @staticmethod
    def _phase(z: SchiffeZustand) -> Literal["aufstellen", "gefecht", "ende"]:
        if not all(s.bereit for s in z.seiten):
            return "aufstellen"
        if any(_flotte_versenkt(s) for s in z.seiten):
            return "ende"
        return "gefecht"

    def am_zug(self, zustand: SchiffeZustand) -> frozenset[int]:
        phase = self._phase(zustand)
        if phase == "aufstellen":
            return frozenset(i + 1 for i, s in enumerate(zustand.seiten) if not s.bereit)
        if phase == "gefecht":
            return frozenset({zustand.dran})
        return frozenset()

    def ergebnis(self, zustand: SchiffeZustand) -> Ergebnis | None:
        for i, seite in enumerate(zustand.seiten):
            if seite.bereit and _flotte_versenkt(seite):
                return Ergebnis(gewinner=gegner(i + 1), grund="Ganze Flotte versenkt")
        return None

    def ziehen(
        self,
        zustand: SchiffeZustand,
        sitz: int,
        zug: Mapping[str, Any],
        zufall: random.Random,
    ) -> SchiffeZustand:
        z = zustand.model_copy(deep=True)
        eigen = z.seiten[sitz - 1]
        gelesen = lies_zug(_ZUG, zug)
        phase = self._phase(z)

        if isinstance(gelesen, Schuss):
            if phase == "aufstellen":
                raise Regelverstoss("Erst stellen beide ihre Flotte auf.")
            if phase == "ende":
                raise Regelverstoss("Die Partie ist vorbei.")
            if z.dran != sitz:
                raise Regelverstoss("Du bist nicht dran.")
            if not _im_feld(gelesen.x, gelesen.y):
                raise Regelverstoss("Dieses Feld liegt außerhalb.")
            ziel = z.seiten[gegner(sitz) - 1]
            feld = (gelesen.x, gelesen.y)
            if feld in ziel.beschossen:
                raise Regelverstoss("Auf dieses Feld hast du schon geschossen.")
            ziel.beschossen.append(feld)
            ergebnis = _ergebnis_auf(ziel, feld)
            z.letzter = LetzterSchuss(sitz=sitz, x=feld[0], y=feld[1], ergebnis=ergebnis)
            if ergebnis == "wasser":
                z.dran = gegner(sitz)
            return z

        if phase != "aufstellen":
            raise Regelverstoss("Die Flotte steht - jetzt wird geschossen.")
        if isinstance(gelesen, Zurueck):
            eigen.bereit = False
            return z
        if eigen.bereit:
            raise Regelverstoss("Du hast dich schon bereit gemeldet.")
        if isinstance(gelesen, Setzen):
            schiff = Schiff(x=gelesen.x, y=gelesen.y, waagrecht=gelesen.waagrecht)
            grund = _platz_frei(eigen, gelesen.schiff, schiff)
            if grund is not None:
                raise Regelverstoss(grund)
            eigen.schiffe[gelesen.schiff] = schiff
        elif isinstance(gelesen, Entfernen):
            eigen.schiffe[gelesen.schiff] = None
        elif isinstance(gelesen, Zufall):
            eigen.schiffe = _zufaellig(zufall)
        else:  # Bereit
            if not _vollstaendig(eigen):
                raise Regelverstoss("Erst müssen alle Schiffe stehen.")
            eigen.bereit = True
        return z

    def sicht(self, zustand: SchiffeZustand, sitz: int | None) -> SchiffeSicht:
        phase = self._phase(zustand)

        def sichtbare(nummer: int, seite: Seite) -> Iterable[int]:
            for i in range(len(FLOTTE)):
                if seite.schiffe[i] is None:
                    continue
                if nummer == sitz or phase == "ende" or _versenkt(seite, i):
                    yield i

        felder_sicht = []
        flotten = []
        for nummer, seite in enumerate(zustand.seiten, start=1):
            schiffe = []
            for i in sichtbare(nummer, seite):
                schiff = seite.schiffe[i]
                assert schiff is not None
                name, laenge = FLOTTE[i]
                schiffe.append(
                    SchiffSicht(
                        name=name, laenge=laenge, x=schiff.x, y=schiff.y, waagrecht=schiff.waagrecht
                    )
                )
            schuesse = [
                SchussSicht(x=x, y=y, ergebnis=_ergebnis_auf(seite, (x, y)))
                for x, y in seite.beschossen
            ]
            felder_sicht.append(FeldSicht(schiffe=schiffe, schuesse=schuesse))
            flotten.append(
                [
                    FlottenEintrag(
                        name=name,
                        laenge=laenge,
                        versenkt=_versenkt(seite, i),
                        gesetzt=(seite.schiffe[i] is not None) if nummer == sitz else None,
                    )
                    for i, (name, laenge) in enumerate(FLOTTE)
                ]
            )
        return SchiffeSicht(
            phase=phase,
            felder=felder_sicht,
            flotten=flotten,
            bereit=[s.bereit for s in zustand.seiten],
            dran=zustand.dran if phase == "gefecht" else None,
            letzter_schuss=zustand.letzter,
        )


SCHIFFE = Schiffe()
