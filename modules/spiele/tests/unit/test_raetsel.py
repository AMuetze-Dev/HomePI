"""Nonogramm, Steckbrett und Schiebepuzzle - Knobeleien für einen (oder zwei)."""

from __future__ import annotations

import random
from typing import Any

import pytest

from homepi_spiele.regeln import Regelverstoss
from homepi_spiele.regeln.raetsel import (
    NONOGRAMM,
    NONOGRAMM_ZUSAMMEN,
    SCHIEBEPUZZLE,
    SCHIEBEPUZZLE_KLEIN,
    STECKBRETT,
    NonoZustand,
    hinweise,
    loese,
)

# ---------------------------------------------------------------- Nonogramm


def test_hinweise_zaehlen_die_bloecke() -> None:
    assert hinweise([1, 1, 0, 1, 0, 0, 1, 1, 1, 0]) == [2, 1, 3]
    assert hinweise([0] * 5) == []


def test_jedes_nonogramm_ist_eindeutig_loesbar() -> None:
    for saat in range(5):
        z = NONOGRAMM.neu(1, random.Random(saat))
        breite = z.breite
        zeilen = [hinweise(z.loesung[y * breite : (y + 1) * breite]) for y in range(z.hoehe)]
        spalten = [hinweise(z.loesung[x::breite]) for x in range(breite)]
        assert loese(zeilen, spalten) == z.loesung


def nono(sitz: int, z: NonoZustand, **daten: Any) -> NonoZustand:
    return NONOGRAMM.ziehen(z, sitz, daten, random.Random(1))


def test_setzen_kreuzen_und_fertig() -> None:
    z = NONOGRAMM.neu(1, random.Random(2))
    assert NONOGRAMM.modus == "einzel"
    z = nono(1, z, art="setzen", feld=0, wert="kreuz")
    assert z.felder[0] == 2
    z = nono(1, z, art="setzen", feld=0, wert="leer")
    assert z.felder[0] == 0
    with pytest.raises(Regelverstoss, match="zu"):
        nono(2, z, art="setzen", feld=0, wert="voll")
    for i, voll in enumerate(z.loesung):
        if voll:
            z = nono(1, z, art="setzen", feld=i, wert="voll")
    ergebnis = NONOGRAMM.ergebnis(z)
    assert ergebnis is not None and ergebnis.geschafft


def test_sicht_verraet_die_loesung_nicht() -> None:
    z = NONOGRAMM.neu(1, random.Random(2))
    sicht = NONOGRAMM.sicht(z, 1).model_dump()
    assert "loesung" not in sicht
    assert len(sicht["zeilen"]) == z.hoehe and len(sicht["spalten"]) == z.breite
    assert sicht["zeilen_fertig"] == [h == [] for h in sicht["zeilen"]]


def test_zu_zweit_malen_beide_gleichzeitig() -> None:
    z = NONOGRAMM_ZUSAMMEN.neu(1, random.Random(2))
    assert NONOGRAMM_ZUSAMMEN.modus == "gemeinsam"
    assert NONOGRAMM_ZUSAMMEN.am_zug(z) == {1, 2}
    z = NONOGRAMM_ZUSAMMEN.ziehen(
        z, 2, {"art": "setzen", "feld": 3, "wert": "voll"}, random.Random(1)
    )
    assert z.felder[3] == 1


# ---------------------------------------------------------------- Steckbrett


def test_steckbrett_springen_ueber_einen_stift() -> None:
    z = STECKBRETT.neu(1, random.Random(1))
    assert sum(z.stifte) == 32 and not z.stifte[24]
    # d2 = Feld 10 springt über d3 = 17 in die Mitte d4 = 24.
    z = STECKBRETT.ziehen(z, 1, {"art": "springen", "von": 10, "nach": 24}, random.Random(1))
    assert z.stifte[24] and not z.stifte[17] and not z.stifte[10]
    with pytest.raises(Regelverstoss, match="springt"):
        STECKBRETT.ziehen(z, 1, {"art": "springen", "von": 3, "nach": 17}, random.Random(1))


def test_steckbrett_ende_ein_stift_in_der_mitte() -> None:
    z = STECKBRETT.neu(1, random.Random(1))
    z.stifte = [False] * 49
    z.stifte[22] = z.stifte[23] = True
    z = STECKBRETT.ziehen(z, 1, {"art": "springen", "von": 22, "nach": 24}, random.Random(1))
    ergebnis = STECKBRETT.ergebnis(z)
    assert ergebnis is not None and ergebnis.geschafft
    assert ergebnis.grund == "Ein Stift übrig - genau in der Mitte!"


def test_steckbrett_festgefahren() -> None:
    z = STECKBRETT.neu(1, random.Random(1))
    z.stifte = [False] * 49
    z.stifte[2] = z.stifte[46] = True
    ergebnis = STECKBRETT.ergebnis(z)
    assert ergebnis is not None and not ergebnis.geschafft
    assert ergebnis.grund == "Kein Sprung mehr - 2 Stifte übrig"


# ------------------------------------------------------------- Schiebepuzzle


def test_schiebepuzzle_ist_gemischt_und_loesbar() -> None:
    z = SCHIEBEPUZZLE.neu(1, random.Random(3))
    assert sorted(z.felder) == list(range(16))
    assert z.felder != [*range(1, 16), 0]
    klein = SCHIEBEPUZZLE_KLEIN.neu(1, random.Random(3))
    assert sorted(klein.felder) == list(range(9))


def test_schieben_auch_mehrere_auf_einmal() -> None:
    z = SCHIEBEPUZZLE.neu(1, random.Random(3))
    z.felder = [1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 0, 13, 14, 15]
    with pytest.raises(Regelverstoss, match="Reihe"):
        SCHIEBEPUZZLE.ziehen(z, 1, {"art": "schieben", "feld": 5}, random.Random(1))
    # Die 15 ganz rechts schiebt 13, 14 und 15 eins nach links.
    z = SCHIEBEPUZZLE.ziehen(z, 1, {"art": "schieben", "feld": 15}, random.Random(1))
    assert z.felder == [*range(1, 16), 0]
    ergebnis = SCHIEBEPUZZLE.ergebnis(z)
    assert ergebnis is not None and ergebnis.geschafft
    assert ergebnis.grund == "Gelöst in 1 Zug"
