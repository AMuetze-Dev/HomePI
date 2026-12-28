"""Mäxchen: verdeckt würfeln, höher ansagen, glauben oder aufdecken."""

from __future__ import annotations

import random
from typing import Any

import pytest

from homepi_spiele.regeln import Regelverstoss
from homepi_spiele.regeln.maexchen import MAEXCHEN, MAEXCHEN_SPIEL, REIHE, MaexZustand, wert

M = MAEXCHEN_SPIEL


def zug(z: MaexZustand, sitz: int, **daten: Any) -> MaexZustand:
    return M.ziehen(z, sitz, daten, random.Random(1))


def test_die_reihenfolge() -> None:
    assert REIHE[0] == 31 and REIHE[-1] == MAEXCHEN
    assert REIHE.index(65) < REIHE.index(11) < REIHE.index(66)
    assert wert(1, 2) == MAEXCHEN and wert(3, 5) == 53 and wert(4, 4) == 44


def test_nur_der_ansager_sieht_seinen_wurf() -> None:
    z = M.neu(1, random.Random(2))
    z.wurf = [4, 2]
    assert M.sicht(z, 1).mein_wurf == [4, 2]
    assert M.sicht(z, 2).mein_wurf is None and M.sicht(z, None).mein_wurf is None
    z = zug(z, 1, art="ansagen", wert=42)
    # Jetzt entscheidet der andere - der Wurf bleibt unter dem Becher.
    assert M.sicht(z, 2).mein_wurf is None and M.am_zug(z) == {2}
    with pytest.raises(Regelverstoss, match="Erst glauben"):
        zug(z, 2, art="ansagen", wert=43)


def test_glauben_heisst_selbst_hoeher_ansagen() -> None:
    z = M.neu(1, random.Random(2))
    z.wurf = [4, 2]
    z = zug(zug(z, 1, art="ansagen", wert=42), 2, art="glauben")
    assert z.phase == "ansagen" and z.dran == 2
    assert min(M.sicht(z, 2).moeglich, key=REIHE.index) == 43
    with pytest.raises(Regelverstoss, match="mehr als 42"):
        zug(z, 2, art="ansagen", wert=41)


def test_aufdecken_geflunkert_und_ehrlich() -> None:
    z = M.neu(1, random.Random(2))
    z.wurf = [3, 1]
    z = zug(zug(z, 1, art="ansagen", wert=55), 2, art="aufdecken")
    assert z.leben == [4, 5] and z.dran == 1
    assert z.letzte is not None and z.letzte.verlierer == 1 and z.letzte.wurf == [3, 1]

    z.wurf = [6, 6]
    z = zug(zug(z, 1, art="ansagen", wert=55), 2, art="aufdecken")
    assert z.leben == [4, 4] and z.dran == 2


def test_maexchen() -> None:
    z = M.neu(1, random.Random(2))
    z.wurf = [2, 1]
    z = zug(zug(z, 1, art="ansagen", wert=MAEXCHEN), 2, art="aufdecken")
    assert z.leben == [5, 3]
    z.wurf, z.dran = [5, 3], 1
    z = zug(zug(z, 1, art="ansagen", wert=MAEXCHEN), 2, art="glauben")
    assert z.leben == [5, 2] and z.letzte is not None and z.letzte.wurf is None


def test_ohne_leben_verloren() -> None:
    z = M.neu(1, random.Random(2))
    z.leben, z.wurf = [1, 5], [3, 1]
    z = zug(zug(z, 1, art="ansagen", wert=66), 2, art="aufdecken")
    erg = M.ergebnis(z)
    assert erg is not None and erg.gewinner == 2
