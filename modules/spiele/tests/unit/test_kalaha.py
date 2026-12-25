"""Kalaha: säen, nochmal dran, fangen, Ende."""

from __future__ import annotations

import random

import pytest

from homepi_spiele.regeln import Regelverstoss
from homepi_spiele.regeln.kalaha import KALAHA, KalahaZustand


def neu(beginner: int = 1) -> KalahaZustand:
    return KALAHA.neu(beginner, random.Random(1))


def tu(z: KalahaZustand, sitz: int, mulde: int) -> KalahaZustand:
    return KALAHA.ziehen(z, sitz, {"art": "mulde", "mulde": mulde}, random.Random(1))


def test_saeen_verteilt_reihum() -> None:
    z = tu(neu(), 1, 0)
    assert z.mulden[0] == [0, 5, 5, 5, 5, 4]
    assert z.dran == 2


def test_letzter_stein_im_eigenen_speicher_heisst_nochmal() -> None:
    z = tu(neu(), 1, 2)
    assert z.mulden[0] == [4, 4, 0, 5, 5, 5]
    assert z.speicher == [1, 0]
    assert z.dran == 1
    assert z.nochmal is True


def test_aus_einer_leeren_mulde_wird_nicht_gesaet() -> None:
    z = tu(neu(), 1, 2)
    with pytest.raises(Regelverstoss, match="leer"):
        tu(z, 1, 2)


def test_den_speicher_des_anderen_ueberspringt_man() -> None:
    z = neu()
    z.mulden = [[1, 0, 0, 0, 0, 8], [1, 1, 1, 1, 1, 1]]
    z = tu(z, 1, 5)
    # 1 in den eigenen Speicher, 6 auf die andere Seite, 1 zurueck in Mulde 0.
    assert z.speicher == [1, 0]
    assert z.mulden[1] == [2, 2, 2, 2, 2, 2]
    assert z.mulden[0][0] == 2


def test_letzter_stein_in_leerer_eigener_mulde_faengt_gegenueber() -> None:
    z = neu()
    z.mulden = [[1, 0, 0, 4, 0, 0], [3, 3, 3, 3, 5, 3]]
    z = tu(z, 1, 0)
    # Mulde 1 liegt gegenueber Mulde 4 des anderen: 5 + 1 in den Speicher.
    assert z.speicher == [6, 0]
    assert z.mulden == [[0, 0, 0, 4, 0, 0], [3, 3, 3, 3, 0, 3]]
    assert z.gefangen == 5
    assert z.dran == 2


def test_ist_eine_seite_leer_nimmt_jeder_den_rest_und_es_wird_gezaehlt() -> None:
    z = neu()
    z.mulden = [[0, 0, 0, 0, 0, 1], [2, 0, 0, 0, 0, 0]]
    z.speicher = [20, 25]
    z = tu(z, 1, 5)
    assert z.speicher == [21, 27]
    ergebnis = KALAHA.ergebnis(z)
    assert ergebnis is not None and ergebnis.gewinner == 2
    assert ergebnis.grund == "27 zu 21"
