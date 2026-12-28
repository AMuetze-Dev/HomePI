"""Höher oder tiefer: beide tippen gleichzeitig, die nächste Karte entscheidet."""

from __future__ import annotations

import random
from typing import Any

import pytest

from homepi_spiele.regeln import Regelverstoss
from homepi_spiele.regeln.hoehertiefer import HOEHER, HTZustand


def zug(z: HTZustand, sitz: int, **daten: Any) -> HTZustand:
    return HOEHER.ziehen(z, sitz, daten, random.Random(1))


def test_beide_tippen_dann_kommt_die_karte() -> None:
    z = HOEHER.neu(1, random.Random(2))
    z.offen, z.stapel = "herz-7", ["pik-K", "karo-7", "kreuz-2"]
    assert HOEHER.am_zug(z) == {1, 2}
    z = zug(z, 1, art="tipp", richtung="hoeher")
    # Den Tipp des anderen sieht man erst, wenn die Karte liegt.
    assert HOEHER.sicht(z, 2).getippt == [True, False]
    assert HOEHER.sicht(z, 2).mein_tipp is None
    with pytest.raises(Regelverstoss, match="steht schon"):
        zug(z, 1, art="tipp", richtung="tiefer")
    z = zug(z, 2, art="tipp", richtung="tiefer")
    assert z.offen == "pik-K" and z.punkte == [1, 0] and z.runde == 2
    assert z.letzte is not None and z.letzte.tipps == ["hoeher", "tiefer"]
    # Gleich hoch zählt für keinen.
    z = zug(zug(z, 1, art="tipp", richtung="hoeher"), 2, art="tipp", richtung="tiefer")
    assert z.offen == "karo-7"
    z = zug(zug(z, 1, art="tipp", richtung="tiefer"), 2, art="tipp", richtung="tiefer")
    assert z.punkte == [2, 2]


def test_nach_den_runden_gewinnt_wer_mehr_punkte_hat() -> None:
    z = HOEHER.neu(1, random.Random(2))
    z.offen, z.stapel, z.runde = "herz-3", ["pik-K"], z.runden
    z = zug(zug(z, 1, art="tipp", richtung="hoeher"), 2, art="tipp", richtung="tiefer")
    ergebnis = HOEHER.ergebnis(z)
    assert ergebnis is not None and ergebnis.gewinner == 1
    assert HOEHER.am_zug(z) == frozenset()
