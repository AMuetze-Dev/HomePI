"""Vier gewinnt: Einwerfen, vier in einer Reihe, volles Brett."""

from __future__ import annotations

import random

import pytest

from homepi_spiele.regeln import Regelverstoss
from homepi_spiele.regeln.viergewinnt import BREITE, HOEHE, VIER, VierZustand


def neu(beginner: int = 1) -> VierZustand:
    return VIER.neu(beginner, random.Random(1))


def wirf(z: VierZustand, sitz: int, spalte: int) -> VierZustand:
    return VIER.ziehen(z, sitz, {"art": "einwurf", "spalte": spalte}, random.Random(1))


def folge(z: VierZustand, spalten: list[int]) -> VierZustand:
    """Abwechselnd einwerfen, beginnend mit dem, der dran ist."""
    for s in spalten:
        z = wirf(z, z.dran, s)
    return z


def test_der_stein_faellt_nach_unten() -> None:
    z = wirf(neu(), 1, 3)
    sicht = VIER.sicht(z, None)
    assert sicht.brett[HOEHE - 1][3] == 1
    assert sicht.letzter == [3, HOEHE - 1]
    z = wirf(z, 2, 3)
    assert VIER.sicht(z, None).brett[HOEHE - 2][3] == 2


def test_abwechselnd() -> None:
    z = wirf(neu(), 1, 0)
    assert VIER.am_zug(z) == frozenset({2})
    with pytest.raises(Regelverstoss, match="nicht dran"):
        wirf(z, 1, 0)


def test_volle_spalte() -> None:
    z = folge(neu(), [0] * HOEHE)
    with pytest.raises(Regelverstoss, match="voll"):
        wirf(z, z.dran, 0)


def test_spalte_ausserhalb() -> None:
    with pytest.raises(Regelverstoss):
        wirf(neu(), 1, 7)


@pytest.mark.parametrize(
    ("spalten", "reihe"),
    [
        # waagrecht: 1 wirft 0,1,2,3 - 2 wirft daneben auf 0,1,2
        ([0, 0, 1, 1, 2, 2, 3], [[0, 5], [1, 5], [2, 5], [3, 5]]),
        # senkrecht
        ([0, 1, 0, 1, 0, 1, 0], [[0, 2], [0, 3], [0, 4], [0, 5]]),
        # diagonal steigend
        ([0, 1, 1, 2, 2, 3, 2, 3, 3, 6, 3], [[0, 5], [1, 4], [2, 3], [3, 2]]),
    ],
)
def test_vier_in_einer_reihe_gewinnt(spalten: list[int], reihe: list[list[int]]) -> None:
    z = folge(neu(), spalten)
    ergebnis = VIER.ergebnis(z)
    assert ergebnis is not None and ergebnis.gewinner == 1
    assert sorted(VIER.sicht(z, None).gewinnreihe) == sorted(reihe)
    assert VIER.am_zug(z) == frozenset()
    with pytest.raises(Regelverstoss):
        wirf(z, 2, 5)


def test_diagonal_fallend_fuer_den_zweiten() -> None:
    z = folge(neu(), [2, 3, 1, 2, 1, 1, 0, 0, 0, 0])
    ergebnis = VIER.ergebnis(z)
    assert ergebnis is not None and ergebnis.gewinner == 2


def test_volles_brett_ohne_reihe_ist_unentschieden() -> None:
    # Ein volles Brett ohne vier in einer Reihe: Spaltenpaare im Wechsel,
    # Zeile fuer Zeile versetzt. Oben rechts fehlt noch ein Stein von 2.
    brett = [[1 if (x // 2 + y) % 2 == 0 else 2 for x in range(BREITE)] for y in range(HOEHE)]
    brett[0][6] = 0
    z = VierZustand(brett=brett, dran=2, beginner=1)
    assert VIER.ergebnis(z) is None
    z = wirf(z, 2, 6)
    ergebnis = VIER.ergebnis(z)
    assert ergebnis is not None
    assert ergebnis.gewinner is None


def test_alle_sehen_dasselbe() -> None:
    z = wirf(neu(), 1, 3)
    assert VIER.sicht(z, 1) == VIER.sicht(z, 2) == VIER.sicht(z, None)
