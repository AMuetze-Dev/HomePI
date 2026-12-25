"""Nebelschlacht: verdeckt aufstellen, ziehen, kämpfen, die Krone erbeuten."""

from __future__ import annotations

import random

import pytest

from homepi_spiele.regeln import Regelverstoss
from homepi_spiele.regeln.nebel import BREITE, KRONE, NEBEL, Figur, NebelZustand


def neu(beginner: int = 1) -> NebelZustand:
    return NEBEL.neu(beginner, random.Random(7))


def tu(z: NebelZustand, sitz: int, **zug: object) -> NebelZustand:
    return NEBEL.ziehen(z, sitz, zug, random.Random(1))


def f(x: int, y: int) -> int:
    return y * BREITE + x


def gefecht(*figuren: tuple[int, int, int], dran: int = 1) -> NebelZustand:
    """Ein Brett im Gefecht mit nur den genannten Figuren: (feld, sitz, staerke).
    Beide Kronen stehen weit weg, damit die Partie nicht vorbei ist."""
    z = neu(dran)
    z.figuren = [Figur(feld=fe, sitz=s, staerke=st) for fe, s, st in figuren]
    z.bereit = [True, True]
    z.dran = dran
    return z


def test_aufstellung_auf_den_hinteren_reihen_verdeckt() -> None:
    z = neu()
    eigene = [fi for fi in z.figuren if fi.sitz == 1]
    assert len(eigene) == 8
    assert sorted(fi.staerke for fi in eigene) == sorted([KRONE, 1, 1, 2, 2, 3, 4, 5])
    assert all(fi.feld >= f(0, 4) for fi in eigene)
    sicht = NEBEL.sicht(z, 1)
    assert sicht.phase == "aufstellen"
    fremde = [s for s in sicht.figuren if s.sitz == 2]
    assert all(s.staerke is None for s in fremde)
    assert NEBEL.am_zug(z) == frozenset({1, 2})


def test_beim_aufstellen_tauschen_und_bereit_melden() -> None:
    z = neu()
    a = next(fi for fi in z.figuren if fi.sitz == 1)
    leer = next(fe for fe in range(f(0, 4), f(0, 6)) if all(fi.feld != fe for fi in z.figuren))
    z = tu(z, 1, art="tauschen", a=a.feld, b=leer)
    assert any(fi.feld == leer and fi.sitz == 1 for fi in z.figuren)
    with pytest.raises(Regelverstoss, match="eigenen Reihen"):
        tu(z, 1, art="tauschen", a=leer, b=f(0, 2))
    z = tu(z, 1, art="bereit")
    assert NEBEL.am_zug(z) == frozenset({2})
    z = tu(z, 2, art="bereit")
    assert NEBEL.sicht(z, 1).phase == "gefecht"
    assert NEBEL.am_zug(z) == frozenset({1})


def test_ein_schritt_gerade_auf_ein_freies_feld() -> None:
    z = gefecht((f(2, 3), 1, 3), (f(0, 5), 1, KRONE), (f(5, 0), 2, KRONE))
    with pytest.raises(Regelverstoss, match="nicht erlaubt"):
        tu(z, 1, art="zug", von=f(2, 3), nach=f(3, 2))
    z = tu(z, 1, art="zug", von=f(2, 3), nach=f(2, 2))
    assert any(fi.feld == f(2, 2) for fi in z.figuren)
    assert z.dran == 2


def test_die_krone_greift_nicht_an() -> None:
    z = gefecht((f(0, 5), 1, KRONE), (f(0, 4), 2, 1), (f(5, 0), 2, KRONE))
    with pytest.raises(Regelverstoss, match="Krone"):
        tu(z, 1, art="zug", von=f(0, 5), nach=f(0, 4))


def test_der_staerkere_gewinnt_und_beide_sind_enttarnt() -> None:
    z = gefecht((f(2, 3), 1, 3), (f(2, 2), 2, 2), (f(0, 5), 1, KRONE), (f(5, 0), 2, KRONE))
    z = tu(z, 1, art="zug", von=f(2, 3), nach=f(2, 2))
    sieger = next(fi for fi in z.figuren if fi.feld == f(2, 2))
    assert sieger.sitz == 1 and sieger.enttarnt
    assert len(z.figuren) == 3
    assert z.kampf is not None and z.kampf.ausgang == "angreifer"
    tafel = NEBEL.sicht(z, None)
    assert next(s for s in tafel.figuren if s.feld == f(2, 2)).staerke == 3


def test_gleich_stark_beide_fallen() -> None:
    z = gefecht((f(2, 3), 1, 2), (f(2, 2), 2, 2), (f(0, 5), 1, KRONE), (f(5, 0), 2, KRONE))
    z = tu(z, 1, art="zug", von=f(2, 3), nach=f(2, 2))
    assert len(z.figuren) == 2
    assert z.kampf is not None and z.kampf.ausgang == "beide"


def test_wer_die_krone_erbeutet_gewinnt() -> None:
    z = gefecht((f(2, 3), 1, 1), (f(2, 2), 2, KRONE), (f(0, 5), 1, KRONE))
    z = tu(z, 1, art="zug", von=f(2, 3), nach=f(2, 2))
    ergebnis = NEBEL.ergebnis(z)
    assert ergebnis is not None and ergebnis.gewinner == 1
    assert ergebnis.grund == "Die Krone ist erbeutet"
    # Am Ende ist alles aufgedeckt.
    assert all(s.staerke is not None for s in NEBEL.sicht(z, None).figuren)


def test_wer_nicht_ziehen_kann_verliert() -> None:
    # Platz 2 hat nur die Krone, eingekeilt in der Ecke.
    z = gefecht((f(5, 0), 2, KRONE), (f(4, 0), 1, 5), (f(5, 1), 1, 5), (f(0, 5), 1, KRONE), dran=2)
    ergebnis = NEBEL.ergebnis(z)
    assert ergebnis is not None and ergebnis.gewinner == 1
