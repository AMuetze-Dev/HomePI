"""Sudoku zu zweit: eine Lösung, gemeinsam ausfüllen, Notizen, prüfen."""

from __future__ import annotations

import random

import pytest

from homepi_spiele.regeln import Regelverstoss
from homepi_spiele.regeln.sudoku import SUDOKU, SudokuZustand, loesungen


def neu() -> SudokuZustand:
    return SUDOKU.neu(1, random.Random(4))


def tu(z: SudokuZustand, sitz: int, **zug: object) -> SudokuZustand:
    return SUDOKU.ziehen(z, sitz, zug, random.Random(1))


def frei(z: SudokuZustand) -> int:
    return z.vorgabe.index(0)


def test_das_raetsel_hat_genau_eine_loesung() -> None:
    z = neu()
    assert 22 <= sum(1 for v in z.vorgabe if v) <= 40
    assert loesungen(z.vorgabe, 2) == [z.loesung]
    for i, v in enumerate(z.vorgabe):
        assert v in (0, z.loesung[i])


def test_beide_tragen_ein_und_man_sieht_wer() -> None:
    z = neu()
    assert SUDOKU.am_zug(z) == frozenset({1, 2})
    f = frei(z)
    z = tu(z, 2, art="eintragen", feld=f, zahl=5)
    sicht = SUDOKU.sicht(z, 1)
    assert sicht.eintraege[f] == 5
    assert sicht.von[f] == 2
    z = tu(z, 1, art="eintragen", feld=f, zahl=0)
    assert z.eintraege[f] == 0


def test_vorgaben_sind_fest() -> None:
    z = neu()
    fest = next(i for i, v in enumerate(z.vorgabe) if v)
    with pytest.raises(Regelverstoss, match="Vorgabe"):
        tu(z, 1, art="eintragen", feld=fest, zahl=1)


def test_notizen_schalten_um() -> None:
    z = neu()
    f = frei(z)
    z = tu(z, 1, art="notiz", feld=f, zahl=3)
    z = tu(z, 2, art="notiz", feld=f, zahl=7)
    assert z.notizen[f] == [3, 7]
    z = tu(z, 1, art="notiz", feld=f, zahl=3)
    assert z.notizen[f] == [7]


def test_doppelte_zahlen_zeigt_die_sicht_ohne_die_loesung_zu_verraten() -> None:
    z = neu()
    f = frei(z)
    zeile = f // 9
    nachbar = next(i for i in range(zeile * 9, zeile * 9 + 9) if z.vorgabe[i])
    z = tu(z, 1, art="eintragen", feld=f, zahl=z.vorgabe[nachbar])
    sicht = SUDOKU.sicht(z, 1)
    assert f in sicht.konflikte and nachbar in sicht.konflikte
    assert sicht.loesung is None


def test_pruefen_markiert_falsche_eintraege() -> None:
    z = neu()
    f = frei(z)
    falsch = z.loesung[f] % 9 + 1
    z = tu(z, 1, art="eintragen", feld=f, zahl=falsch)
    z = tu(z, 2, art="pruefen")
    assert z.markiert == [f]
    assert z.pruefungen == 1


def test_voll_und_richtig_ist_geschafft() -> None:
    z = neu()
    for i, v in enumerate(z.vorgabe):
        if not v:
            z = tu(z, 1 + i % 2, art="eintragen", feld=i, zahl=z.loesung[i])
    ergebnis = SUDOKU.ergebnis(z)
    assert ergebnis is not None
    assert ergebnis.gemeinsam and ergebnis.geschafft
    assert SUDOKU.am_zug(z) == frozenset()


def test_aufloesen_zeigt_die_loesung() -> None:
    z = SUDOKU.aufloesen(neu())
    assert SUDOKU.sicht(z, None).loesung == z.loesung
    with pytest.raises(Regelverstoss):
        tu(z, 1, art="eintragen", feld=frei(z), zahl=1)
