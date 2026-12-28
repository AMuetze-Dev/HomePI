"""Zankstapel: Baustapel von Ass bis Dame, der König passt überall."""

from __future__ import annotations

import random
from typing import Any

import pytest

from homepi_spiele.regeln import Regelverstoss
from homepi_spiele.regeln.zankstapel import VORRAT, ZANKSTAPEL, ZankZustand

Z = ZANKSTAPEL


def zug(z: ZankZustand, sitz: int, **daten: Any) -> ZankZustand:
    return Z.ziehen(z, sitz, daten, random.Random(1))


def test_aufbau() -> None:
    z = Z.neu(1, random.Random(2))
    assert [len(v) for v in z.vorrat] == [VORRAT, VORRAT]
    assert [len(h) for h in z.haende] == [5, 0]
    assert len(z.stapel) == 104 - 2 * VORRAT - 5
    tafel = Z.sicht(z, None)
    assert tafel.hand is None and tafel.vorrat == [VORRAT, VORRAT]
    assert tafel.vorrat_oben[0] == z.vorrat[0][-1]


def test_aufbauen_von_ass_bis_dame() -> None:
    z = Z.neu(1, random.Random(2))
    z.haende[0] = ["herz-A", "pik-2", "kreuz-K", "karo-5", "herz-7"]
    z.vorrat[0][-1] = "pik-3"
    with pytest.raises(Regelverstoss, match="ein Ass"):
        zug(z, 1, art="legen", von="hand", index=1, ziel=0)
    z = zug(z, 1, art="legen", von="hand", index=0, ziel=0)
    z = zug(z, 1, art="legen", von="hand", index=0, ziel=0)  # pik-2
    z = zug(z, 1, art="legen", von="vorrat", ziel=0)  # pik-3
    z = zug(z, 1, art="legen", von="hand", index=0, ziel=0)  # König als 4
    assert len(z.bau[0]) == 4 and len(z.vorrat[0]) == VORRAT - 1
    with pytest.raises(Regelverstoss, match="eine 5"):
        zug(z, 1, art="legen", von="hand", index=1, ziel=0)
    z = zug(z, 1, art="legen", von="hand", index=0, ziel=0)  # karo-5
    # Zum Schluss auf eine Ablage - dann ist der andere dran und zieht auf.
    z = zug(z, 1, art="abwerfen", index=0, ablage=2)
    assert z.dran == 2 and len(z.haende[1]) == 5 and z.ablagen[0][2] == ["herz-7"]


def test_leere_hand_gibt_fuenf_neue_und_volle_stapel_wandern_zurueck() -> None:
    z = Z.neu(1, random.Random(2))
    z.bau[1] = ["herz-A", "herz-2", "herz-3", "herz-4", "herz-5", "herz-6"]
    z.bau[1] += ["herz-7", "herz-8", "herz-9", "herz-10", "herz-B"]
    z.haende[0] = ["pik-D"]
    z = zug(z, 1, art="legen", von="hand", index=0, ziel=1)
    assert z.bau[1] == [] and len(z.fertig) == 12 and len(z.haende[0]) == 5


def test_von_der_ablage_und_der_sieg() -> None:
    z = Z.neu(1, random.Random(2))
    z.ablagen[0][0] = ["kreuz-9", "karo-A"]
    z = zug(z, 1, art="legen", von="ablage", index=0, ziel=3)
    assert z.ablagen[0][0] == ["kreuz-9"] and z.bau[3] == ["karo-A"]
    z.vorrat[0] = ["herz-2"]
    z = zug(z, 1, art="legen", von="vorrat", ziel=3)
    erg = Z.ergebnis(z)
    assert erg is not None and erg.gewinner == 1
