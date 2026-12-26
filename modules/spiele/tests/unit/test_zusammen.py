"""Lotse und Flucht - zu zweit gegen das Spiel."""

from __future__ import annotations

import random
from typing import Any

import pytest

from homepi_spiele.regeln import Regelverstoss
from homepi_spiele.regeln.zusammen import (
    FLUCHT,
    LOTSE,
    FluchtZustand,
    LotsenZustand,
    weg_frei,
)

# ------------------------------------------------------------------- Lotse


def lotse(z: LotsenZustand, sitz: int, **daten: Any) -> LotsenZustand:
    return LOTSE.ziehen(z, sitz, daten, random.Random(1))


def test_lotse_karte_hat_immer_einen_weg() -> None:
    for saat in range(10):
        z = LOTSE.neu(1, random.Random(saat))
        assert weg_frei(z.riffe, z.boot, z.hafen, z.breite)
        assert z.steuer == 1 and z.lotse == 2
    assert LOTSE.modus == "gemeinsam"


def test_lotse_sieht_die_riffe_der_steuermann_nicht() -> None:
    z = LOTSE.neu(2, random.Random(1))
    assert z.steuer == 2 and z.lotse == 1
    assert LOTSE.sicht(z, 1).riffe == z.riffe
    assert LOTSE.sicht(z, 2).riffe == []
    assert LOTSE.sicht(z, None).riffe == []
    assert LOTSE.sicht(z, 2).rolle == "steuer"


def leere_see() -> LotsenZustand:
    z = LOTSE.neu(1, random.Random(1))
    z.riffe = []
    return z


def test_fahren_und_auf_ein_riff_laufen() -> None:
    z = leere_see()
    start = z.boot
    ziel = start - z.breite  # hoch
    z.riffe = [ziel]
    z = lotse(z, 1, art="fahren", richtung="hoch")
    assert z.boot == start and z.schrammen == 1
    assert LOTSE.sicht(z, 1).riffe == [ziel]
    z = lotse(z, 1, art="fahren", richtung="rechts")
    assert z.boot == start + 1 and z.zuege == 2
    with pytest.raises(Regelverstoss, match="Rand"):
        lotse(z, 1, art="fahren", richtung="runter")


def test_rollen_sind_getrennt() -> None:
    z = leere_see()
    with pytest.raises(Regelverstoss, match="steuert"):
        lotse(z, 2, art="fahren", richtung="hoch")
    with pytest.raises(Regelverstoss, match="Lotse"):
        lotse(z, 1, art="zeichen", richtung="hoch")
    z = lotse(z, 2, art="zeichen", richtung="halt")
    assert LOTSE.sicht(z, 1).zeichen == ("halt", 1)


def test_hafen_ist_geschafft_drei_schrammen_nicht() -> None:
    z = leere_see()
    z.boot = z.hafen + z.breite
    z = lotse(z, 1, art="fahren", richtung="hoch")
    ergebnis = LOTSE.ergebnis(z)
    assert ergebnis is not None and ergebnis.geschafft
    z = leere_see()
    z.schrammen = 3
    ergebnis = LOTSE.ergebnis(z)
    assert ergebnis is not None and not ergebnis.geschafft


# ------------------------------------------------------------------ Flucht


def flucht(z: FluchtZustand, sitz: int, **daten: Any) -> FluchtZustand:
    return FLUCHT.ziehen(z, sitz, daten, random.Random(1))


def test_flucht_start() -> None:
    z = FLUCHT.neu(1, random.Random(2))
    assert FLUCHT.modus == "gemeinsam"
    assert FLUCHT.am_zug(z) == {1}
    assert z.felder[z.turm] == "turm"
    assert all(z.felder[p] == "land" for p in z.figuren)
    assert "nass" in z.felder


def trocken(z: FluchtZustand) -> FluchtZustand:
    z.felder = ["land"] * len(z.felder)
    z.felder[z.turm] = "turm"
    return z


def test_zwei_schritte_dann_steigt_das_wasser() -> None:
    z = trocken(FLUCHT.neu(1, random.Random(2)))
    z.felder[0] = "wasser"
    z.felder[1] = "nass"
    start = z.figuren[0]
    z = flucht(z, 1, art="gehen", feld=start - z.breite)
    assert FLUCHT.am_zug(z) == {1} and z.aktionen == 1
    with pytest.raises(Regelverstoss, match="Nachbarfeld"):
        flucht(z, 1, art="gehen", feld=start + 2)
    z = flucht(z, 1, art="gehen", feld=start - 2 * z.breite)
    assert FLUCHT.am_zug(z) == {2}
    assert z.felder[1] == "wasser"
    assert z.felder.count("nass") >= 1


def test_ein_damm_haelt_das_wasser() -> None:
    z = trocken(FLUCHT.neu(1, random.Random(2)))
    neben = z.figuren[0] + 1
    z.felder[neben] = "nass"
    z = flucht(z, 1, art="damm", feld=neben)
    assert z.felder[neben] == "damm" and z.saecke[0] == 1
    z = flucht(z, 1, art="fertig")
    assert z.felder[neben] == "damm"


def test_wer_vom_wasser_eingeholt_wird_verliert() -> None:
    z = trocken(FLUCHT.neu(1, random.Random(2)))
    z.felder[z.figuren[1]] = "nass"
    z = flucht(z, 1, art="fertig")
    ergebnis = FLUCHT.ergebnis(z)
    assert ergebnis is not None and not ergebnis.geschafft


def test_beide_am_turm_ist_geschafft() -> None:
    z = trocken(FLUCHT.neu(1, random.Random(2)))
    z.figuren = [z.turm - 1, z.turm]
    z.gerettet = [False, True]
    z = flucht(z, 1, art="gehen", feld=z.turm)
    ergebnis = FLUCHT.ergebnis(z)
    assert ergebnis is not None and ergebnis.geschafft


def test_gerettete_werden_uebersprungen() -> None:
    z = trocken(FLUCHT.neu(1, random.Random(2)))
    z.figuren[1] = z.turm
    z.gerettet = [False, True]
    z = flucht(z, 1, art="fertig")
    assert FLUCHT.am_zug(z) == {1}
