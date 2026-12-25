"""Käsekästchen: Striche ziehen, Kästchen schließen, nochmal dran."""

from __future__ import annotations

import random

import pytest

from homepi_spiele.regeln import Regelverstoss
from homepi_spiele.regeln.kaesekaestchen import KAESE, KAESTCHEN, KaeseZustand


def neu(beginner: int = 1) -> KaeseZustand:
    return KAESE.neu(beginner, random.Random(1))


def tu(z: KaeseZustand, sitz: int, richtung: str, x: int, y: int) -> KaeseZustand:
    zug = {"art": "strich", "richtung": richtung, "x": x, "y": y}
    return KAESE.ziehen(z, sitz, zug, random.Random(1))


def test_ein_strich_und_dann_ist_der_andere_dran() -> None:
    z = tu(neu(), 1, "h", 0, 0)
    assert z.waagrecht[0][0] == 1
    assert z.dran == 2
    with pytest.raises(Regelverstoss, match="schon"):
        tu(z, 2, "h", 0, 0)
    with pytest.raises(Regelverstoss):
        tu(z, 2, "h", KAESTCHEN, 0)


def test_wer_ein_kaestchen_schliesst_bekommt_es_und_ist_nochmal_dran() -> None:
    z = neu()
    z = tu(z, 1, "h", 0, 0)
    z = tu(z, 2, "v", 0, 0)
    z = tu(z, 1, "h", 0, 1)
    z = tu(z, 2, "v", 1, 0)
    assert z.kaestchen[0][0] == 2
    assert z.dran == 2
    assert KAESE.sicht(z, None).punkte == [0, 1]


def test_wenn_alle_striche_gezogen_sind_zaehlen_die_kaestchen() -> None:
    z = neu()
    z.waagrecht = [[1] * KAESTCHEN for _ in range(KAESTCHEN + 1)]
    z.senkrecht = [[1] * (KAESTCHEN + 1) for _ in range(KAESTCHEN)]
    z.kaestchen = [[1] * KAESTCHEN for _ in range(KAESTCHEN)]
    z.kaestchen[0] = [2] * KAESTCHEN
    ergebnis = KAESE.ergebnis(z)
    assert ergebnis is not None and ergebnis.gewinner == 1
    assert ergebnis.grund == "20 zu 5 Kästchen"
