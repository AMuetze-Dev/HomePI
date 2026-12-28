"""Gleichtakt: aufsteigend ablegen, ein Fehler kostet ein Leben."""

from __future__ import annotations

import random
from typing import Any

import pytest

from homepi_spiele.regeln import Regelverstoss
from homepi_spiele.regeln.gleichtakt import GLEICHTAKT, TaktZustand


def zug(z: TaktZustand, sitz: int, **daten: Any) -> TaktZustand:
    return GLEICHTAKT.ziehen(z, sitz, daten, random.Random(1))


def test_erst_beide_bereit_dann_legen() -> None:
    z = GLEICHTAKT.neu(1, random.Random(2))
    z.haende = [[40], [70]]
    assert GLEICHTAKT.sicht(z, 1).meine == [40] and GLEICHTAKT.sicht(z, None).meine is None
    with pytest.raises(Regelverstoss, match="Bereit"):
        zug(z, 1, art="legen")
    z = zug(z, 1, art="bereit")
    assert z.phase == "bereit" and GLEICHTAKT.am_zug(z) == {2}
    z = zug(z, 2, art="bereit")
    assert z.phase == "spielen" and GLEICHTAKT.am_zug(z) == {1, 2}
    z = zug(z, 1, art="legen")
    z = zug(z, 2, art="legen")
    # Stufe geschafft: Stufe 2 mit zwei Karten je Hand, wieder erst „Bereit“.
    assert z.stufe == 2 and z.geschafft == 1 and z.phase == "bereit"
    assert [len(h) for h in z.haende] == [2, 2] and z.leben == 3


def test_zu_frueh_gelegt_kostet_ein_leben() -> None:
    z = GLEICHTAKT.neu(1, random.Random(2))
    z.stufe, z.haende, z.phase = 3, [[10, 50, 90], [20, 30, 95]], "spielen"
    z = zug(z, 1, art="legen")  # 10 - richtig
    z = zug(z, 1, art="legen")  # 50 - aber 20 und 30 lagen beim anderen
    assert z.leben == 2 and z.haende == [[90], [95]]
    assert z.fehler is not None and z.fehler.verworfen == [20, 30] and z.fehler.wer == 1
    z = zug(z, 1, art="legen")
    z = zug(z, 2, art="legen")
    # Nach Stufe 3 gibt es ein Leben dazu.
    assert z.stufe == 4 and z.leben == 3


def test_ohne_leben_ist_schluss_und_alle_stufen_sind_geschafft() -> None:
    z = GLEICHTAKT.neu(1, random.Random(2))
    z.leben, z.haende, z.phase = 1, [[60], [5]], "spielen"
    z = zug(z, 1, art="legen")
    erg = GLEICHTAKT.ergebnis(z)
    assert erg is not None and not erg.geschafft and GLEICHTAKT.am_zug(z) == frozenset()

    z = GLEICHTAKT.neu(1, random.Random(2))
    z.stufe, z.haende, z.phase = z.stufen, [[1], [2]], "spielen"
    z = zug(zug(z, 1, art="legen"), 2, art="legen")
    erg = GLEICHTAKT.ergebnis(z)
    assert erg is not None and erg.geschafft
