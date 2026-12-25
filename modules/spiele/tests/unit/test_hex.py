"""Hex: setzen, tauschen, verbinden."""

from __future__ import annotations

import random

import pytest

from homepi_spiele.regeln import Regelverstoss
from homepi_spiele.regeln.hex import GROESSE, HEX, HexZustand


def neu(beginner: int = 1) -> HexZustand:
    return HEX.neu(beginner, random.Random(1))


def setz(z: HexZustand, sitz: int, x: int, y: int) -> HexZustand:
    return HEX.ziehen(z, sitz, {"art": "setzen", "feld": y * GROESSE + x}, random.Random(1))


def test_abwechselnd_setzen_und_besetzt_ist_besetzt() -> None:
    z = setz(neu(), 1, 4, 4)
    assert z.dran == 2
    with pytest.raises(Regelverstoss, match="besetzt"):
        setz(z, 2, 4, 4)


def test_der_zweite_darf_den_ersten_stein_gespiegelt_uebernehmen() -> None:
    z = setz(neu(1), 1, 2, 5)
    z = HEX.ziehen(z, 2, {"art": "tauschen"}, random.Random(1))
    assert z.brett[5 * GROESSE + 2] == 0
    assert z.brett[2 * GROESSE + 5] == 2
    assert z.dran == 1
    z = setz(z, 1, 0, 0)
    with pytest.raises(Regelverstoss, match="Tauschen"):
        HEX.ziehen(z, 2, {"art": "tauschen"}, random.Random(1))


def test_platz_1_verbindet_oben_und_unten() -> None:
    z = neu()
    for y in range(GROESSE - 1):
        z.brett[y * GROESSE + 3] = 1
    assert HEX.ergebnis(z) is None
    # Die Schraege zaehlt: (3, 7) grenzt an (2, 8).
    z.dran = 1
    z = setz(z, 1, 2, GROESSE - 1)
    ergebnis = HEX.ergebnis(z)
    assert ergebnis is not None
    assert ergebnis.gewinner == 1
    assert len(HEX.sicht(z, None).weg) == GROESSE


def test_eine_falsche_schraege_verbindet_nicht() -> None:
    z = neu()
    for y in range(GROESSE - 1):
        z.brett[y * GROESSE + 3] = 1
    # (3, 7) und (4, 8) sind keine Nachbarn.
    z.brett[(GROESSE - 1) * GROESSE + 4] = 1
    assert HEX.ergebnis(z) is None


def test_platz_2_verbindet_links_und_rechts() -> None:
    z = neu()
    for x in range(GROESSE):
        z.brett[6 * GROESSE + x] = 2
    ergebnis = HEX.ergebnis(z)
    assert ergebnis is not None
    assert ergebnis.gewinner == 2
