"""Codeknacker: verstecken, raten, wer schneller knackt."""

from __future__ import annotations

import random

import pytest

from homepi_spiele.regeln import Regelverstoss
from homepi_spiele.regeln.codeknacker import CODE, VERSUCHE, CodeZustand, bewerte


def neu() -> CodeZustand:
    return CODE.neu(1, random.Random(1))


def tu(z: CodeZustand, sitz: int, art: str, code: list[int]) -> CodeZustand:
    return CODE.ziehen(z, sitz, {"art": art, "code": code}, random.Random(1))


def versteckt(a: list[int], b: list[int]) -> CodeZustand:
    return tu(tu(neu(), 1, "verstecken", a), 2, "verstecken", b)


def test_bewertung_schwarz_und_weiss() -> None:
    assert bewerte([0, 1, 2, 3], [0, 1, 2, 3]) == (4, 0)
    assert bewerte([0, 1, 2, 3], [3, 2, 1, 0]) == (0, 4)
    assert bewerte([0, 0, 1, 1], [0, 1, 0, 5]) == (1, 2)
    assert bewerte([5, 5, 5, 5], [5, 0, 0, 0]) == (1, 0)


def test_erst_verstecken_beide_gleichzeitig() -> None:
    z = neu()
    assert CODE.am_zug(z) == frozenset({1, 2})
    z = tu(z, 2, "verstecken", [1, 2, 3, 4])
    assert CODE.am_zug(z) == frozenset({1})
    with pytest.raises(Regelverstoss, match="schon"):
        tu(z, 2, "verstecken", [1, 1, 1, 1])
    with pytest.raises(Regelverstoss, match="verstecken"):
        tu(z, 1, "raten", [1, 1, 1, 1])
    assert CODE.sicht(z, 1).eigener_code is None
    assert CODE.sicht(z, 2).eigener_code == [1, 2, 3, 4]
    assert CODE.sicht(z, None).eigener_code is None


def test_geraten_wird_der_code_des_anderen() -> None:
    z = versteckt([0, 1, 2, 3], [5, 5, 4, 4])
    z = tu(z, 1, "raten", [5, 4, 4, 0])
    sicht = CODE.sicht(z, 1)
    assert sicht.versuche[0][0].schwarz == 2
    assert sicht.versuche[0][0].weiss == 1
    assert CODE.am_zug(z) == frozenset({1, 2})
    # Die Codes bleiben verdeckt - auch auf der Tafel.
    assert CODE.sicht(z, None).codes == [None, None]
    assert CODE.sicht(z, 2).codes == [None, [5, 5, 4, 4]]


def test_wer_zuerst_knackt_setzt_die_grenze_und_gewinnt_bei_weniger_versuchen() -> None:
    z = versteckt([0, 1, 2, 3], [5, 5, 4, 4])
    z = tu(z, 1, "raten", [0, 0, 0, 0])
    z = tu(z, 1, "raten", [5, 5, 4, 4])
    assert CODE.am_zug(z) == frozenset({2})
    assert CODE.sicht(z, 2).grenze == 2
    z = tu(z, 2, "raten", [3, 3, 3, 3])
    assert CODE.ergebnis(z) is None
    z = tu(z, 2, "raten", [0, 1, 2, 2])
    ergebnis = CODE.ergebnis(z)
    assert ergebnis is not None and ergebnis.gewinner == 1
    assert CODE.sicht(z, None).codes == [[0, 1, 2, 3], [5, 5, 4, 4]]


def test_gleich_schnell_ist_unentschieden() -> None:
    z = versteckt([0, 1, 2, 3], [5, 5, 4, 4])
    z = tu(z, 2, "raten", [0, 1, 2, 3])
    z = tu(z, 1, "raten", [5, 5, 4, 4])
    ergebnis = CODE.ergebnis(z)
    assert ergebnis is not None and ergebnis.gewinner is None


def test_keiner_knackt_in_zehn_versuchen() -> None:
    z = versteckt([0, 1, 2, 3], [5, 5, 4, 4])
    for _ in range(VERSUCHE):
        z = tu(z, 1, "raten", [0, 0, 0, 0])
        z = tu(z, 2, "raten", [5, 5, 5, 5])
    ergebnis = CODE.ergebnis(z)
    assert ergebnis is not None and ergebnis.gewinner is None
    with pytest.raises(Regelverstoss):
        tu(z, 1, "raten", [0, 0, 0, 0])


def test_ungueltige_codes() -> None:
    with pytest.raises(Regelverstoss):
        tu(neu(), 1, "verstecken", [0, 1, 2])
    with pytest.raises(Regelverstoss):
        tu(neu(), 1, "verstecken", [0, 1, 2, 6])
