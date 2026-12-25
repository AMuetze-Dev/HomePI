"""Backgammon.

24 Zungen, je 15 Steine. Platz 1 zieht von Zunge 24 Richtung 1 und traegt
aus seinem Haus (Zunge 1 bis 6) ab, Platz 2 genau andersherum. Gewuerfelt
wird vom Server, sobald jemand dran ist; ein Pasch zaehlt viermal.

- Gezogen wird je Wuerfel ein Stein um dessen Augen.
- Wo zwei oder mehr gegnerische Steine stehen, ist gesperrt. Ein einzelner
  wird geschlagen und muss auf die Bar.
- Wer auf der Bar sitzt, muss zuerst wieder hinein.
- Abtragen darf, wer alle Steine im Haus hat; mit einem hoeheren Wurf nur
  den hintersten.
- Es muessen so viele Wuerfel gesetzt werden wie moeglich; geht nur einer
  von zweien, der hoehere.

Wer nicht ziehen kann, setzt aus - das geschieht von selbst. Wer alle
Steine abgetragen hat, gewinnt; hat der andere dann noch keinen, ist es ein
Gammon, steht er zudem noch auf der Bar oder im Haus des Siegers, ein
Backgammon.

Intern zaehlt jeder Platz in **Augen bis zum Ziel**: 1 bis 24 auf dem Brett,
25 auf der Bar, 0 abgetragen. Nach aussen gehen Indizes: Zunge ``i + 1``
aus Sicht von Platz 1, ``"bar"`` und ``"aus"``.
"""

from __future__ import annotations

import random
from collections.abc import Mapping
from typing import Any, ClassVar, Literal

from pydantic import BaseModel, Field, TypeAdapter

from . import Ergebnis, Regelverstoss, Spiel, gegner, lies_zug, pruefe_dran

STEINE = 15
BAR = 25
#: Wie oft hintereinander gewuerfelt wird, wenn keiner ziehen kann - in der
#: Praxis kommt das nie ueber zwei.
AUSSETZEN_HOECHSTENS = 20

Ort = int | Literal["bar", "aus"]


class BackgammonZustand(BaseModel):
    #: Positiv: Steine von Platz 1, negativ: von Platz 2.
    brett: list[int]
    bar: list[int]
    ab: list[int]
    dran: int
    beginner: int
    wurf: list[int]
    #: Was von diesem Wurf noch zu setzen ist.
    wuerfel: list[int]
    #: Die Zuege des laufenden (oder zuletzt beendeten) Wurfs als [von, nach].
    letzte: list[list[Ort]] = Field(default_factory=list)
    #: Wer beim letzten Wechsel nicht ziehen konnte.
    verfallen: list[int] = Field(default_factory=list)


class BackgammonZug(BaseModel):
    art: Literal["zug"]
    von: int | Literal["bar"]
    nach: int | Literal["aus"]


_ZUG: TypeAdapter[BackgammonZug] = TypeAdapter(BackgammonZug)


class BackgammonZiele(BaseModel):
    von: int | Literal["bar"]
    nach: list[int | Literal["aus"]]


class BackgammonSicht(BaseModel):
    spiel: Literal["backgammon"] = "backgammon"
    brett: list[int]
    bar: list[int]
    ab: list[int]
    dran: int | None
    wurf: list[int]
    wuerfel: list[int]
    zuege: list[BackgammonZiele]
    letzte: list[list[Ort]]
    verfallen: list[int]


# Eine Stellung aus Sicht eines Platzes: eigene und fremde Steine je Augenzahl
# (Index 0 = abgetragen, 1..24 Brett, 25 Bar).
_Stellung = tuple[tuple[int, ...], tuple[int, ...]]


def _index(augen: int, sitz: int) -> int:
    return augen - 1 if sitz == 1 else 24 - augen


def _augen(index: int, sitz: int) -> int:
    return index + 1 if sitz == 1 else 24 - index


def _stellung(z: BackgammonZustand, sitz: int) -> _Stellung:
    eigen = [0] * 26
    fremd = [0] * 26
    for i, n in enumerate(z.brett):
        besitzer = 1 if n > 0 else 2
        if n == 0:
            continue
        if besitzer == sitz:
            eigen[_augen(i, sitz)] = abs(n)
        else:
            fremd[_augen(i, besitzer)] = abs(n)
    eigen[BAR] = z.bar[sitz - 1]
    eigen[0] = z.ab[sitz - 1]
    fremd[0] = z.ab[gegner(sitz) - 1]
    fremd[BAR] = z.bar[gegner(sitz) - 1]
    return tuple(eigen), tuple(fremd)


def _schritte(s: _Stellung, wurf: int) -> list[tuple[int, int]]:
    """Alle Einzelzuege mit einem Wuerfel als (von, nach) in Augen."""
    eigen, fremd = s

    # Die fremden Steine liegen in deren Zaehlung; auf unserer Zunge a stehen
    # sie bei 25 - a.
    def frei(a: int) -> bool:
        return fremd[25 - a] < 2

    if eigen[BAR]:
        ziel = BAR - wurf
        return [(BAR, ziel)] if frei(ziel) else []
    zuhause = all(eigen[a] == 0 for a in range(7, BAR + 1))
    hinterster = max((a for a in range(1, 25) if eigen[a]), default=0)
    schritte = []
    for a in range(1, 25):
        if not eigen[a]:
            continue
        ziel = a - wurf
        if ziel >= 1:
            if frei(ziel):
                schritte.append((a, ziel))
        elif zuhause and (ziel == 0 or a == hinterster):
            schritte.append((a, 0))
    return schritte


def _setze(s: _Stellung, von: int, nach: int) -> _Stellung:
    eigen, fremd = list(s[0]), list(s[1])
    eigen[von] -= 1
    eigen[nach] += 1
    if nach and fremd[25 - nach] == 1:
        fremd[25 - nach] = 0
        fremd[BAR] += 1
    return tuple(eigen), tuple(fremd)


def _erste_schritte(s: _Stellung, wuerfel: list[int]) -> set[tuple[int, int, int]]:
    """Die erlaubten naechsten Einzelzuege als (von, nach, wurf) - nur solche,
    mit denen sich so viele Wuerfel setzen lassen wie ueberhaupt moeglich."""
    bester: dict[tuple[int, int, int], int] = {}

    def tiefe(stellung: _Stellung, rest: tuple[int, ...], gesehen: dict[Any, int]) -> int:
        schluessel = (stellung, rest)
        if schluessel in gesehen:
            return gesehen[schluessel]
        weitest = 0
        for w in set(rest):
            uebrig = list(rest)
            uebrig.remove(w)
            for von, nach in _schritte(stellung, w):
                weitest = max(
                    weitest, 1 + tiefe(_setze(stellung, von, nach), tuple(uebrig), gesehen)
                )
        gesehen[schluessel] = weitest
        return weitest

    gesehen: dict[Any, int] = {}
    for w in set(wuerfel):
        uebrig = list(wuerfel)
        uebrig.remove(w)
        for von, nach in _schritte(s, w):
            bester[(von, nach, w)] = 1 + tiefe(_setze(s, von, nach), tuple(uebrig), gesehen)
    if not bester:
        return set()
    weitest = max(bester.values())
    erlaubt = {k for k, v in bester.items() if v == weitest}
    if weitest == 1 and len(set(wuerfel)) > 1:
        hoechster = max(k[2] for k in erlaubt)
        erlaubt = {k for k in erlaubt if k[2] == hoechster}
    return erlaubt


def _nach_aussen(augen: int, sitz: int) -> Ort:
    if augen == BAR:
        return "bar"
    if augen == 0:
        return "aus"
    return _index(augen, sitz)


def _nach_innen(ort: Ort, sitz: int) -> int:
    if ort == "bar":
        return BAR
    if ort == "aus":
        return 0
    if not 0 <= ort < 24:
        raise Regelverstoss("Diese Zunge gibt es nicht.")
    return _augen(ort, sitz)


def _wuerfeln(zufall: random.Random) -> tuple[list[int], list[int]]:
    a, b = zufall.randint(1, 6), zufall.randint(1, 6)
    return sorted([a, b]), [a] * 4 if a == b else [a, b]


def _fertig(z: BackgammonZustand) -> bool:
    return STEINE in z.ab


def _wechsel(z: BackgammonZustand, zufall: random.Random) -> None:
    """Der andere ist dran und wuerfelt. Kann er nicht ziehen, setzt er aus."""
    z.verfallen = []
    for _ in range(AUSSETZEN_HOECHSTENS):
        z.dran = gegner(z.dran)
        z.wurf, z.wuerfel = _wuerfeln(zufall)
        if _erste_schritte(_stellung(z, z.dran), z.wuerfel):
            return
        z.verfallen.append(z.dran)


class Backgammon(Spiel[BackgammonZustand]):
    kennung: ClassVar[str] = "backgammon"
    titel: ClassVar[str] = "Backgammon"
    familie = "brett"
    beschreibung: ClassVar[str] = "Würfeln, ziehen, schlagen. Wer zuerst alle abträgt, gewinnt."
    ziel: ClassVar[str] = "Als Erster alle 15 Steine ins eigene Haus bringen und abtragen."
    ablauf: ClassVar[tuple[str, ...]] = (
        (
            "Gewürfelt wird von selbst. Je Würfel zieht ein Stein um dessen Augen; ein "
            "Pasch zählt viermal."
        ),
        (
            "Wo zwei gegnerische Steine stehen, ist gesperrt. Ein einzelner wird "
            "geschlagen und muss auf die Bar."
        ),
        "Wer auf der Bar steht, muss zuerst wieder hinein.",
        (
            "Abtragen darf, wer alle Steine im Haus hat. Wer gewinnt, während der andere "
            "noch keinen abgetragen hat, holt ein Gammon."
        ),
    )
    zustand_typ: ClassVar[type[BaseModel]] = BackgammonZustand

    def neu(self, beginner: int, zufall: random.Random) -> BackgammonZustand:
        brett = [0] * 24
        for augen, n in ((24, 2), (13, 5), (8, 3), (6, 5)):
            brett[_index(augen, 1)] = n
            brett[_index(augen, 2)] = -n
        wurf, wuerfel = _wuerfeln(zufall)
        return BackgammonZustand(
            brett=brett,
            bar=[0, 0],
            ab=[0, 0],
            dran=beginner,
            beginner=beginner,
            wurf=wurf,
            wuerfel=wuerfel,
        )

    def ergebnis(self, zustand: BackgammonZustand) -> Ergebnis | None:
        for sitz in (1, 2):
            if zustand.ab[sitz - 1] < STEINE:
                continue
            anderer = gegner(sitz)
            if zustand.ab[anderer - 1] > 0:
                return Ergebnis(gewinner=sitz, grund="Alle Steine abgetragen")
            fremd = _stellung(zustand, sitz)[1]
            im_haus = any(fremd[25 - a] for a in range(1, 7))
            if zustand.bar[anderer - 1] or im_haus:
                return Ergebnis(gewinner=sitz, grund="Backgammon")
            return Ergebnis(gewinner=sitz, grund="Gammon")
        return None

    def am_zug(self, zustand: BackgammonZustand) -> frozenset[int]:
        return frozenset() if self.ergebnis(zustand) else frozenset({zustand.dran})

    def ziehen(
        self, zustand: BackgammonZustand, sitz: int, zug: Mapping[str, Any], zufall: random.Random
    ) -> BackgammonZustand:
        z_ = lies_zug(_ZUG, zug)
        pruefe_dran(self, zustand, sitz)
        von, nach = _nach_innen(z_.von, sitz), _nach_innen(z_.nach, sitz)
        erlaubt = sorted(
            w
            for v, n, w in _erste_schritte(_stellung(zustand, sitz), zustand.wuerfel)
            if v == von and n == nach
        )
        if not erlaubt:
            raise Regelverstoss("Dieser Zug ist nicht erlaubt.")
        z = zustand.model_copy(deep=True)
        if len(z.wuerfel) == len(_wurf_voll(z)):
            z.letzte = []
            z.verfallen = []
        z.wuerfel.remove(erlaubt[0])
        eigen, fremd = _setze(_stellung(z, sitz), von, nach)
        _schreibe(z, sitz, eigen, fremd)
        z.letzte.append([z_.von, z_.nach])
        if not _fertig(z) and (not z.wuerfel or not _erste_schritte(_stellung(z, sitz), z.wuerfel)):
            _wechsel(z, zufall)
        return z

    def sicht(self, zustand: BackgammonZustand, sitz: int | None) -> BackgammonSicht:
        dran = None if self.ergebnis(zustand) else zustand.dran
        ziele: dict[Ort, list[Ort]] = {}
        if dran is not None and sitz == dran:
            for v, n, _ in sorted(_erste_schritte(_stellung(zustand, sitz), zustand.wuerfel)):
                liste = ziele.setdefault(_nach_aussen(v, sitz), [])
                ort = _nach_aussen(n, sitz)
                if ort not in liste:
                    liste.append(ort)
        return BackgammonSicht(
            brett=zustand.brett,
            bar=zustand.bar,
            ab=zustand.ab,
            dran=dran,
            wurf=zustand.wurf,
            wuerfel=zustand.wuerfel,
            zuege=[
                BackgammonZiele(von=v, nach=n)  # type: ignore[arg-type]
                for v, n in ziele.items()
            ],
            letzte=zustand.letzte,
            verfallen=zustand.verfallen,
        )


def _wurf_voll(z: BackgammonZustand) -> list[int]:
    a, b = z.wurf
    return [a] * 4 if a == b else [a, b]


def _schreibe(
    z: BackgammonZustand, sitz: int, eigen: tuple[int, ...], fremd: tuple[int, ...]
) -> None:
    anderer = gegner(sitz)
    z.brett = [0] * 24
    for a in range(1, 25):
        if eigen[a]:
            z.brett[_index(a, sitz)] = eigen[a] if sitz == 1 else -eigen[a]
        if fremd[a]:
            z.brett[_index(a, anderer)] = fremd[a] if anderer == 1 else -fremd[a]
    z.bar[sitz - 1], z.bar[anderer - 1] = eigen[BAR], fremd[BAR]
    z.ab[sitz - 1], z.ab[anderer - 1] = eigen[0], fremd[0]


BACKGAMMON = Backgammon()
