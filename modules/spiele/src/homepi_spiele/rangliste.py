"""Die Rangliste des Tages: alle, die heute ein Spiel des Tages gespielt
haben - an welchem Tisch auch immer.

Rein wie ``dienst.py``: Die Teile kommen aus der Datenbank (je Spiel und
kleingeschriebenem Namen, ``spiele_tagesteile``), hier wird nur gewertet.

- **Je Spiel** gilt, was die Regeln als ``Tageswert`` liefern: geschafft
  vor gescheitert, weniger Züge vor mehr, erst dann die kürzere Zeit.
  Gleiche Werte teilen sich den Platz. Wer noch spielt, steht ohne Platz
  unten - und ist noch von niemandem geschlagen.
- **Über alle Spiele** gibt es einen Punkt für jeden, den man in einem
  Spiel hinter sich lässt. Zu zweit ist das die Zahl der Siege; wer ein
  Spiel allein spielt, schlägt darin niemanden.
"""

from __future__ import annotations

import datetime as dt
import random
from collections.abc import Mapping
from typing import Any

from pydantic import BaseModel

from . import dienst
from .regeln import Tageswert


class Eintrag(BaseModel):
    #: ``None``: spielt noch.
    platz: int | None
    name: str
    text: str
    geschafft: bool


class Spielrang(BaseModel):
    kennung: str
    titel: str
    eintraege: list[Eintrag]


class Gesamtrang(BaseModel):
    platz: int
    name: str
    punkte: int
    #: In wie vielen Spielen des Tages er heute fertig ist.
    gespielt: int


class Tagesrangliste(BaseModel):
    datum: dt.date
    spiele: list[Spielrang]
    gesamt: list[Gesamtrang]


def anzeigename(name: str) -> str:
    """Gespeichert ist der Name kleingeschrieben - „lisa" wird „Lisa"."""
    return name[:1].upper() + name[1:]


def _plaetze(werte: Mapping[str, Tageswert]) -> dict[str, int | None]:
    fertig = sorted((w.rang(), n) for n, w in werte.items() if w.fertig)
    plaetze: dict[str, int | None] = dict.fromkeys(werte)
    for stelle, (rang, name) in enumerate(fertig):
        vorher = fertig[stelle - 1] if stelle else None
        if vorher is not None and vorher[0] == rang:
            plaetze[name] = plaetze[vorher[1]]
        else:
            plaetze[name] = stelle + 1
    return plaetze


def tagesrangliste(
    datum: dt.date,
    teile: Mapping[str, Mapping[str, Mapping[str, Any]]],
    vorgaben: Mapping[str, Any] | None = None,
) -> Tagesrangliste:
    """``teile``: je Spiel und kleingeschriebenem Namen der aufgehobene Teil.
    ``vorgaben``: was ein Spiel aus der Datenbank braucht, um das Rätsel des
    Tages zu legen (das Quiz seine Fragen)."""
    vorgaben = vorgaben or {}
    spiele: list[Spielrang] = []
    punkte: dict[str, int] = {}
    gespielt: dict[str, int] = {}
    for kennung, spiel in dienst.SPIELE.items():
        je_name = teile.get(kennung)
        if not je_name or not dienst.ist_tagesspiel(kennung):
            continue

        def raetsel(kennung: str = kennung) -> Any:
            partie = dienst.neue_partie(
                kennung,
                None,
                besetzt={1, 2},
                zufall=random.Random(0),
                heute=datum,
                vorgabe=vorgaben.get(kennung),
            )
            return dienst.SPIELE[kennung].laden(partie.zustand)

        werte = spiel.tageswerte(je_name, raetsel)
        plaetze = _plaetze(werte)
        for name, wert in werte.items():
            punkte.setdefault(name, 0)
            gespielt.setdefault(name, 0)
            if not wert.fertig:
                continue
            gespielt[name] += 1
            punkte[name] += sum(1 for w in werte.values() if w.fertig and w.rang() > wert.rang())
        reihenfolge = sorted(
            werte,
            key=lambda n: (plaetze[n] is None, plaetze[n] or 0, anzeigename(n)),
        )
        spiele.append(
            Spielrang(
                kennung=kennung,
                titel=spiel.titel,
                eintraege=[
                    Eintrag(
                        platz=plaetze[n],
                        name=anzeigename(n),
                        text=werte[n].text,
                        geschafft=werte[n].geschafft,
                    )
                    for n in reihenfolge
                ],
            )
        )
    namen = sorted(punkte, key=lambda n: (-punkte[n], -gespielt[n], anzeigename(n)))
    gesamt: list[Gesamtrang] = []
    for stelle, name in enumerate(namen):
        vorher = gesamt[-1] if gesamt else None
        gleich = vorher is not None and punkte[name] == vorher.punkte
        gesamt.append(
            Gesamtrang(
                platz=vorher.platz if gleich and vorher else stelle + 1,
                name=anzeigename(name),
                punkte=punkte[name],
                gespielt=gespielt[name],
            )
        )
    return Tagesrangliste(datum=datum, spiele=spiele, gesamt=gesamt)
