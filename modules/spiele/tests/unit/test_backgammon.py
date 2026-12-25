"""Backgammon: würfeln, ziehen, schlagen, einwürfeln, abtragen, Pflicht zu beiden Würfeln."""

from __future__ import annotations

import random

import pytest

from homepi_spiele.regeln import Regelverstoss
from homepi_spiele.regeln.backgammon import BACKGAMMON, BackgammonZustand


def neu(beginner: int = 1) -> BackgammonZustand:
    return BACKGAMMON.neu(beginner, random.Random(3))


def stellung(
    punkte: dict[int, int],
    wuerfel: list[int],
    dran: int = 1,
    ab: list[int] | None = None,
    bar: list[int] | None = None,
) -> BackgammonZustand:
    """Punkte als Index: positiv Steine von 1, negativ von 2."""
    z = neu(dran)
    z.brett = [0] * 24
    for i, n in punkte.items():
        z.brett[i] = n
    z.wurf = sorted(wuerfel[:2])
    z.wuerfel = list(wuerfel)
    z.dran = dran
    z.ab = ab or [0, 0]
    z.bar = bar or [0, 0]
    return z


def tu(z: BackgammonZustand, sitz: int, von: int | str, nach: int | str) -> BackgammonZustand:
    return BACKGAMMON.ziehen(z, sitz, {"art": "zug", "von": von, "nach": nach}, random.Random(5))


def ziele(z: BackgammonZustand, sitz: int) -> dict[object, list[object]]:
    return {e.von: e.nach for e in BACKGAMMON.sicht(z, sitz).zuege}


def test_aufstellung_und_der_erste_wurf() -> None:
    z = neu(1)
    assert z.brett[23] == 2 and z.brett[12] == 5 and z.brett[7] == 3 and z.brett[5] == 5
    assert z.brett[0] == -2 and z.brett[11] == -5 and z.brett[16] == -3 and z.brett[18] == -5
    assert len(z.wurf) == 2 and all(1 <= w <= 6 for w in z.wurf)
    assert BACKGAMMON.am_zug(z) == frozenset({1})


def test_ein_zug_verbraucht_einen_wuerfel() -> None:
    z = stellung({12: 2, 0: -2, 23: -13}, [3, 5], ab=[13, 0])
    z = tu(z, 1, 12, 9)
    assert z.brett[12] == 1 and z.brett[9] == 1
    assert z.wuerfel == [5]
    assert z.dran == 1
    with pytest.raises(Regelverstoss, match="nicht erlaubt"):
        tu(z, 1, 12, 10)


def test_wer_alle_wuerfel_gesetzt_hat_gibt_ab_und_der_andere_wuerfelt() -> None:
    z = stellung({12: 2, 0: -2, 23: -13}, [3, 5], ab=[13, 0])
    z = tu(z, 1, 12, 9)
    z = tu(z, 1, 9, 4)
    assert z.dran == 2
    assert len(z.wurf) == 2
    assert BACKGAMMON.sicht(z, 1).zuege == []


def test_ein_einzelner_stein_wird_geschlagen_zwei_sperren() -> None:
    z = stellung({12: 2, 9: -1, 7: -2, 0: -1, 23: -11}, [3, 5], ab=[13, 0])
    with pytest.raises(Regelverstoss):
        tu(z, 1, 12, 7)
    z = tu(z, 1, 12, 9)
    assert z.brett[9] == 1
    assert z.bar == [0, 1]


def test_wer_auf_der_bar_sitzt_muss_erst_hinein() -> None:
    z = stellung({12: 2, 0: -2, 23: -13}, [3, 5], bar=[1, 0], ab=[12, 0])
    assert set(ziele(z, 1)) == {"bar"}
    z = tu(z, 1, "bar", 21)
    assert z.bar == [0, 0] and z.brett[21] == 1


def test_abtragen_genau_und_mit_hoeherem_wuerfel() -> None:
    z = stellung({4: 1, 2: 1, 23: -15}, [5, 6], ab=[13, 0])
    assert ziele(z, 1)[4] == ["aus"]
    # Der hoehere Wuerfel (6) darf nur, wenn kein Stein weiter hinten steht.
    z = tu(z, 1, 4, "aus")
    assert z.ab == [14, 0]
    assert ziele(z, 1) == {2: ["aus"]}
    z = tu(z, 1, 2, "aus")
    ergebnis = BACKGAMMON.ergebnis(z)
    assert ergebnis is not None and ergebnis.gewinner == 1
    assert ergebnis.grund == "Gammon"


def test_abtragen_erst_wenn_alle_zuhause_sind() -> None:
    z = stellung({2: 1, 10: 1, 23: -15}, [3, 4], ab=[13, 0])
    assert "aus" not in ziele(z, 1).get(2, [])


def test_geht_nur_ein_wuerfel_dann_der_hoehere() -> None:
    z = stellung({8: 1, 19: 1, 13: -2, 14: -2, 23: -11}, [6, 5], ab=[13, 0])
    assert ziele(z, 1) == {8: [2]}


def test_wer_nicht_ziehen_kann_setzt_aus_und_der_andere_wuerfelt_neu() -> None:
    # Platz 2 sitzt auf der Bar, das Haus von 1 ist ganz zu: Er kommt nie hinein.
    haus = {i: 2 for i in range(6)}
    z = stellung({**haus, 12: 3, 23: -14}, [1, 2], bar=[0, 1])
    z = tu(z, 1, 12, 11)
    z = tu(z, 1, 12, 10)
    assert z.dran == 1
    assert z.verfallen == [2]
    assert len(z.wuerfel) >= 2
