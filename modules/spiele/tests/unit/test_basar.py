"""Basar: nehmen, tauschen, verkaufen - und die Preise fallen."""

from __future__ import annotations

import random
from typing import Any

import pytest

from homepi_spiele.regeln import Regelverstoss
from homepi_spiele.regeln.basar import BASAR, BasarZustand

B = BASAR


def zug(z: BasarZustand, sitz: int, **daten: Any) -> BasarZustand:
    return B.ziehen(z, sitz, daten, random.Random(1))


def test_aufbau() -> None:
    z = B.neu(1, random.Random(2))
    assert len(z.markt) == 5 and [len(h) for h in z.haende] == [5, 5] and len(z.stapel) == 25
    assert B.sicht(z, None).hand is None and B.sicht(z, 2).hand == z.haende[1]


def test_nehmen_und_tauschen() -> None:
    z = B.neu(1, random.Random(2))
    z.markt = ["safran", "tee", "salz", "wolle", "seide"]
    z.haende[0] = ["tee", "salz", "wolle", "wolle", "wolle"]
    z = zug(z, 1, art="nehmen", index=0)
    assert "safran" in z.haende[0] and len(z.markt) == 5 and z.dran == 2
    z.dran = 1
    with pytest.raises(Regelverstoss, match="zwei oder mehr"):
        zug(z, 1, art="tauschen", hand=[0], markt=[1])
    hand = z.haende[0]
    w = [i for i, k in enumerate(hand) if k == "wolle"][:2]
    z = zug(z, 1, art="tauschen", hand=w, markt=[4, 1])
    assert z.haende[0].count("wolle") == 1 and z.markt[4] == "wolle"


def test_verkaufen_preise_sinken_und_bonus() -> None:
    z = B.neu(1, random.Random(2))
    z.haende[0] = ["tee", "tee", "tee", "safran", "wolle"]
    with pytest.raises(Regelverstoss, match="zu zweit"):
        zug(z, 1, art="verkaufen", ware="safran", anzahl=1)
    z = zug(z, 1, art="verkaufen", ware="tee", anzahl=3)
    # 5 + 4 + 3 und 2 Bonus für drei Karten.
    assert z.muenzen == [14, 0] and z.preise["tee"] == [3, 2, 1]
    z.haende[1] = ["tee", "salz"]
    z = zug(z, 2, art="verkaufen", ware="tee", anzahl=1)
    assert z.muenzen == [14, 3]


def test_drei_waren_ausverkauft_beenden_den_basar() -> None:
    z = B.neu(1, random.Random(2))
    z.preise["safran"], z.preise["seide"], z.preise["tee"] = [], [], [1]
    z.haende[0] = ["tee", "salz"]
    z = zug(z, 1, art="verkaufen", ware="tee", anzahl=1)
    erg = B.ergebnis(z)
    assert erg is not None and erg.gewinner == 1 and "ausverkauft" in erg.grund
    assert B.am_zug(z) == frozenset()
