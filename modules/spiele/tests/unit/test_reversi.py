"""Reversi: setzen, umdrehen, aussetzen, zählen."""

from __future__ import annotations

import random

import pytest

from homepi_spiele.regeln import Regelverstoss
from homepi_spiele.regeln.reversi import REVERSI, ReversiZustand, ziele


def neu(beginner: int = 1) -> ReversiZustand:
    return REVERSI.neu(beginner, random.Random(1))


def f(x: int, y: int) -> int:
    return y * 8 + x


def tu(z: ReversiZustand, sitz: int, x: int, y: int) -> ReversiZustand:
    return REVERSI.ziehen(z, sitz, {"art": "setzen", "feld": f(x, y)}, random.Random(1))


def test_die_aufstellung_und_vier_moegliche_zuege() -> None:
    z = neu(1)
    assert sorted(i for i, s in enumerate(z.brett) if s) == [f(3, 3), f(4, 3), f(3, 4), f(4, 4)]
    assert len(ziele(z.brett, 1)) == 4


def test_setzen_dreht_die_eingeschlossenen_steine() -> None:
    z = neu(1)
    zug = sorted(ziele(z.brett, 1))[0]
    z = REVERSI.ziehen(z, 1, {"art": "setzen", "feld": zug}, random.Random(1))
    assert sum(1 for s in z.brett if s == 1) == 4
    assert sum(1 for s in z.brett if s == 2) == 1
    assert len(z.gedreht) == 1
    assert z.dran == 2


def test_ohne_umdrehen_ist_kein_zug() -> None:
    z = neu(1)
    with pytest.raises(Regelverstoss, match="umgedreht"):
        tu(z, 1, 0, 0)
    with pytest.raises(Regelverstoss, match="besetzt"):
        tu(z, 1, 3, 3)


def test_wer_nicht_setzen_kann_setzt_aus() -> None:
    z = neu(1)
    z.brett = [0] * 64
    # Unten eine volle Reihe von 1, in der Ecke eine 2: Sie schliesst nichts ein.
    z.brett[56:64] = [1] * 7 + [2]
    z.brett[f(0, 0)], z.brett[f(1, 0)] = 1, 2
    z.brett[f(0, 2)], z.brett[f(1, 2)] = 1, 2
    z = tu(z, 1, 2, 0)
    assert ziele(z.brett, 2) == []
    assert ziele(z.brett, 1) == [f(2, 2)]
    assert z.dran == 1
    assert z.ausgesetzt == 2


def test_wenn_keiner_mehr_setzen_kann_zaehlt_die_mehrheit() -> None:
    z = neu(1)
    z.brett = [1] * 64
    z.brett[0] = 2
    ergebnis = REVERSI.ergebnis(z)
    assert ergebnis is not None and ergebnis.gewinner == 1
    assert ergebnis.grund == "63 zu 1"
    sicht = REVERSI.sicht(z, 1)
    assert sicht.zaehler == [63, 1]
    assert sicht.dran is None


def test_gleichstand_ist_unentschieden() -> None:
    z = neu(1)
    z.brett = [1] * 32 + [2] * 32
    ergebnis = REVERSI.ergebnis(z)
    assert ergebnis is not None and ergebnis.gewinner is None
