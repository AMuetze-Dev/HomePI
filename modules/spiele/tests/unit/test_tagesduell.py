"""Spiele des Tages: dasselbe Rätsel für beide, jeder spielt, wann er will.

Gezählt werden die Züge; die eigene Zeit ab „Los" entscheidet erst bei
gleich vielen. Vor dem Los sieht man nichts vom Rätsel, sonst könnte man
in Ruhe vorausdenken.
"""

from __future__ import annotations

import datetime as dt
import random
from typing import Any

import pytest

from homepi_spiele.dienst import SPIELE
from homepi_spiele.regeln import Regelverstoss
from homepi_spiele.regeln.tagesduell import (
    CODE_TAG,
    MEMORY_TAG,
    NONOGRAMM_TAG,
    SUDOKU_TAG,
    TAGESDUELLE,
    TagesZustand,
)

T0 = dt.datetime(2026, 12, 28, 8, 0, tzinfo=dt.UTC)


def zug(spiel: Any, z: TagesZustand, sitz: int, sek: float, **daten: Any) -> TagesZustand:
    daten["jetzt"] = (T0 + dt.timedelta(seconds=sek)).isoformat()
    return spiel.ziehen(z, sitz, daten, random.Random(1))


def memory_loesen(z: TagesZustand, sitz: int, start: float, dauer: float) -> TagesZustand:
    """Deckt alle Paare der Reihe nach auf - wie jemand mit perfektem Gedächtnis."""
    karten = z.innen[sitz - 1]["karten"]
    paare: dict[int, list[int]] = {}
    for feld, bild in enumerate(karten):
        paare.setdefault(bild, []).append(feld)
    schritt = dauer / (2 * len(paare))
    t = start
    for a, b in paare.values():
        for feld in (a, b):
            t += schritt
            z = zug(MEMORY_TAG, z, sitz, t, art="aufdecken", feld=feld)
    return z


def test_alle_sind_tagesgebunden_und_im_katalog() -> None:
    assert len(TAGESDUELLE) >= 6
    for spiel in TAGESDUELLE:
        assert spiel.tagesgebunden and spiel.zeitgebunden and spiel.modus == "duell"
        assert SPIELE[spiel.kennung] is spiel


def test_beide_bekommen_dasselbe_raetsel() -> None:
    z = MEMORY_TAG.neu(1, random.Random("memorytag-2026-12-28"))
    assert z.innen[0] == z.innen[1]
    assert len(z.innen[0]["karten"]) == 24
    assert MEMORY_TAG.am_zug(z) == {1, 2}


def test_vor_dem_los_ist_nichts_zu_sehen() -> None:
    z = MEMORY_TAG.neu(1, random.Random(1))
    sicht = MEMORY_TAG.sicht(z, 1)
    assert sicht.innen is None and sicht.gestartet == [False, False]
    with pytest.raises(Regelverstoss, match="Los"):
        zug(MEMORY_TAG, z, 1, 0, art="aufdecken", feld=0)
    z = zug(MEMORY_TAG, z, 1, 0, art="los")
    sicht = MEMORY_TAG.sicht(z, 1)
    assert sicht.innen is not None and sicht.innen["spiel"] == "memory"
    assert sicht.start == T0
    # Das Spiel des anderen bleibt verborgen, auch für die Tafel.
    assert MEMORY_TAG.sicht(z, 2).innen is None
    assert MEMORY_TAG.sicht(z, None).innen is None


def test_jeder_spielt_sein_eigenes_brett() -> None:
    z = zug(MEMORY_TAG, MEMORY_TAG.neu(1, random.Random(1)), 1, 0, art="los")
    z = zug(MEMORY_TAG, z, 1, 1, art="aufdecken", feld=0)
    assert z.innen[0]["offen"] == [0] and z.innen[1]["offen"] == []
    # Ein Zug ist erst das Paar.
    assert z.zuege == [0, 0]
    z = zug(MEMORY_TAG, z, 1, 2, art="aufdecken", feld=1)
    assert z.zuege == [1, 0]


def test_bei_gleich_vielen_zuegen_gewinnt_die_schnellere_zeit() -> None:
    z = MEMORY_TAG.neu(1, random.Random(1))
    # Aaron morgens, langsam ...
    z = zug(MEMORY_TAG, z, 1, 0, art="los")
    z = memory_loesen(z, 1, 0, 100)
    assert MEMORY_TAG.ergebnis(z) is None
    assert MEMORY_TAG.am_zug(z) == {2}
    sicht = MEMORY_TAG.sicht(z, 2)
    assert sicht.fertig == [True, False] and sicht.dauer[0] == pytest.approx(100)
    # ... Lisa abends, schneller. Zählt nur die eigene Zeit ab Los.
    z = zug(MEMORY_TAG, z, 2, 36_000, art="los")
    z = memory_loesen(z, 2, 36_000, 60)
    ergebnis = MEMORY_TAG.ergebnis(z)
    assert ergebnis is not None and ergebnis.gewinner == 2
    assert ergebnis.grund == "12 Züge · 1:00 gegen 12 Züge · 1:40"
    assert MEMORY_TAG.sicht(z, None).innen is None


def test_gleich_schnell_ist_unentschieden() -> None:
    z = MEMORY_TAG.neu(1, random.Random(1))
    for sitz, start in ((1, 0), (2, 500)):
        z = zug(MEMORY_TAG, z, sitz, start, art="los")
        z = memory_loesen(z, sitz, start, 80)
    ergebnis = MEMORY_TAG.ergebnis(z)
    assert ergebnis is not None and ergebnis.gewinner is None


def test_weniger_zuege_schlagen_die_schnellere_zeit() -> None:
    z = CODE_TAG.neu(1, random.Random(4))
    code = z.innen[0]["innen"]["codes"][1]
    falsch = [(code[0] + 1) % 6, *code[1:]]
    z = zug(CODE_TAG, z, 1, 0, art="los")
    z = zug(CODE_TAG, z, 1, 1, art="raten", code=falsch)
    z = zug(CODE_TAG, z, 1, 2, art="raten", code=code)
    z = zug(CODE_TAG, z, 2, 9, art="los")
    z = zug(CODE_TAG, z, 2, 99, art="raten", code=code)
    ergebnis = CODE_TAG.ergebnis(z)
    assert ergebnis is not None and ergebnis.gewinner == 2
    assert ergebnis.grund == "1 Zug · 1:30 gegen 2 Züge · 0:02"


def test_wer_es_nicht_schafft_verliert() -> None:
    z = CODE_TAG.neu(1, random.Random(4))
    code = z.innen[0]["innen"]["codes"][1]
    falsch = [(code[0] + 1) % 6, *code[1:]]
    z = zug(CODE_TAG, z, 1, 0, art="los")
    for i in range(10):
        z = zug(CODE_TAG, z, 1, i + 1, art="raten", code=falsch)
    z = zug(CODE_TAG, z, 2, 0, art="los")
    for i in range(7):
        z = zug(CODE_TAG, z, 2, i + 1, art="raten", code=falsch)
    z = zug(CODE_TAG, z, 2, 8, art="raten", code=code)
    ergebnis = CODE_TAG.ergebnis(z)
    assert ergebnis is not None and ergebnis.gewinner == 2
    with pytest.raises(Regelverstoss, match="fertig"):
        zug(CODE_TAG, z, 1, 30, art="raten", code=code)


@pytest.mark.parametrize("spiel", TAGESDUELLE, ids=lambda s: s.kennung)
def test_jedes_startet_und_zeigt_sein_raetsel(spiel: Any) -> None:
    z = spiel.neu(2, random.Random(7))
    z = zug(spiel, z, 2, 0, art="los")
    sicht = spiel.sicht(z, 2)
    assert sicht.innen is not None
    with pytest.raises(Regelverstoss, match="schon"):
        zug(spiel, z, 2, 1, art="los")


def test_eine_notiz_im_sudoku_ist_kein_zug() -> None:
    z = zug(SUDOKU_TAG, SUDOKU_TAG.neu(1, random.Random(3)), 1, 0, art="los")
    leer = z.innen[0]["innen"]["vorgabe"].index(0)
    z = zug(SUDOKU_TAG, z, 1, 1, art="notiz", feld=leer, zahl=4)
    assert z.zuege == [0, 0]
    z = zug(SUDOKU_TAG, z, 1, 2, art="eintragen", feld=leer, zahl=4)
    assert z.zuege == [1, 0]


def test_ein_kreuz_im_nonogramm_ist_kein_zug() -> None:
    z = zug(NONOGRAMM_TAG, NONOGRAMM_TAG.neu(1, random.Random(3)), 1, 0, art="los")
    z = zug(NONOGRAMM_TAG, z, 1, 1, art="setzen", feld=0, wert="kreuz")
    z = zug(NONOGRAMM_TAG, z, 1, 2, art="setzen", feld=0, wert="leer")
    assert z.zuege == [0, 0]
    z = zug(NONOGRAMM_TAG, z, 1, 3, art="setzen", feld=0, wert="voll")
    z = zug(NONOGRAMM_TAG, z, 1, 4, art="setzen", feld=0, wert="leer")
    assert z.zuege == [2, 0]
