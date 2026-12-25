"""Fünf in einer Reihe."""

from __future__ import annotations

import random

import pytest

from homepi_spiele.regeln import Regelverstoss
from homepi_spiele.regeln.fuenf import FUENF, GROESSE, FuenfZustand


def neu(beginner: int = 1) -> FuenfZustand:
    return FUENF.neu(beginner, random.Random(1))


def tu(z: FuenfZustand, sitz: int, x: int, y: int) -> FuenfZustand:
    return FUENF.ziehen(z, sitz, {"art": "setzen", "feld": y * GROESSE + x}, random.Random(1))


def test_abwechselnd_setzen_auf_freie_punkte() -> None:
    z = tu(neu(), 1, 7, 7)
    assert z.brett[7 * GROESSE + 7] == 1
    assert z.dran == 2
    with pytest.raises(Regelverstoss, match="besetzt"):
        tu(z, 2, 7, 7)
    with pytest.raises(Regelverstoss, match="nicht dran"):
        tu(z, 1, 0, 0)


def test_fuenf_schraeg_gewinnt_und_wird_gezeigt() -> None:
    z = neu()
    for i in range(4):
        z = tu(z, 1, i, i)
        z = tu(z, 2, i, 10)
    assert FUENF.ergebnis(z) is None
    z = tu(z, 1, 4, 4)
    ergebnis = FUENF.ergebnis(z)
    assert ergebnis is not None and ergebnis.gewinner == 1
    assert FUENF.sicht(z, None).reihe == [i * GROESSE + i for i in range(5)]


def test_auch_sechs_in_einer_reihe_gewinnen() -> None:
    z = neu()
    z.brett[0:5] = [2, 2, 0, 2, 2]
    z.brett[5] = 2
    z.dran = 2
    z = tu(z, 2, 2, 0)
    ergebnis = FUENF.ergebnis(z)
    assert ergebnis is not None and ergebnis.gewinner == 2


def test_volles_brett_ohne_reihe_ist_unentschieden() -> None:
    z = neu()
    # Ein Muster ohne fuenf gleiche in irgendeiner Richtung.
    z.brett = [1 if ((x // 2) + y) % 2 == 0 else 2 for y in range(GROESSE) for x in range(GROESSE)]
    ergebnis = FUENF.ergebnis(z)
    assert ergebnis is not None and ergebnis.gewinner is None
