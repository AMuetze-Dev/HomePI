"""Dame: ziehen, Schlagzwang, Sprungketten, Damen, Ende."""

from __future__ import annotations

import random

import pytest

from homepi_spiele.regeln import Regelverstoss
from homepi_spiele.regeln.dame import DAME, DameZustand, feld, zuege


def neu(beginner: int = 1) -> DameZustand:
    return DAME.neu(beginner, random.Random(1))


def leer(dran: int = 1, **steine: int) -> DameZustand:
    """Ein leeres Brett mit den genannten Steinen: c3=1 (Stein von 1),
    e5=4 (Dame von 2)."""
    z = neu(dran)
    z.brett = [0] * 64
    for name, wert in steine.items():
        z.brett[f(name)] = wert
    return z


def f(name: str) -> int:
    """a1 unten links aus Sicht von Platz 1."""
    return feld(ord(name[0]) - 97, 8 - int(name[1]))


def tu(z: DameZustand, sitz: int, *weg: str) -> DameZustand:
    return DAME.ziehen(z, sitz, {"art": "zug", "weg": [f(w) for w in weg]}, random.Random(1))


def test_aufstellung_und_die_sieben_ersten_zuege() -> None:
    z = neu()
    assert sum(1 for s in z.brett if s == 1) == 12
    assert sum(1 for s in z.brett if s == 2) == 12
    assert z.brett[f("a1")] == 1 and z.brett[f("b2")] == 1 and z.brett[f("h8")] == 2
    assert len(zuege(z.brett, 1)) == 7
    z = tu(z, 1, "c3", "d4")
    assert z.brett[f("d4")] == 1 and z.brett[f("c3")] == 0
    assert DAME.am_zug(z) == frozenset({2})


def test_ein_stein_zieht_nur_schraeg_nach_vorn() -> None:
    z = leer(c3=1, h8=2)
    with pytest.raises(Regelverstoss, match="nicht erlaubt"):
        tu(z, 1, "c3", "b2")
    with pytest.raises(Regelverstoss, match="nicht erlaubt"):
        tu(z, 1, "c3", "c4")


def test_wer_schlagen_kann_muss_schlagen() -> None:
    z = leer(c3=1, d4=2, h8=2, a1=1)
    with pytest.raises(Regelverstoss, match="schlagen"):
        tu(z, 1, "a1", "b2")
    z = tu(z, 1, "c3", "e5")
    assert z.brett[f("d4")] == 0
    assert z.letzter == [f("c3"), f("e5")]
    assert z.geschlagen == [f("d4")]


def test_eine_sprungkette_muss_zu_ende_gesprungen_werden() -> None:
    z = leer(c3=1, d4=2, f6=2, h8=2)
    with pytest.raises(Regelverstoss, match="weiter"):
        tu(z, 1, "c3", "e5")
    z = tu(z, 1, "c3", "e5", "g7")
    assert z.brett[f("d4")] == 0 and z.brett[f("f6")] == 0
    assert z.brett[f("g7")] == 1


def test_ein_stein_schlaegt_auch_rueckwaerts() -> None:
    z = leer(e5=1, d4=2, h8=2)
    z = tu(z, 1, "e5", "c3")
    assert z.brett[f("d4")] == 0


def test_wer_die_letzte_reihe_erreicht_wird_dame() -> None:
    z = leer(b7=1, h2=2)
    z = tu(z, 1, "b7", "a8")
    assert z.brett[f("a8")] == 3


def test_die_dame_zieht_und_schlaegt_ueber_weite_strecken() -> None:
    z = leer(a1=3, h2=2)
    z = tu(z, 1, "a1", "g7")
    assert z.brett[f("g7")] == 3
    z = leer(a1=3, e5=2, a7=2)
    # Hinter dem geschlagenen Stein darf sie auf jedem freien Feld landen.
    ziele = {w[-1] for w in zuege(z.brett, 1)}
    assert ziele == {f("f6"), f("g7"), f("h8")}


def test_wer_keine_steine_mehr_hat_verliert() -> None:
    z = leer(c3=1, d4=2)
    z = tu(z, 1, "c3", "e5")
    ergebnis = DAME.ergebnis(z)
    assert ergebnis is not None and ergebnis.gewinner == 1
    assert DAME.am_zug(z) == frozenset()


def test_wer_nicht_mehr_ziehen_kann_verliert() -> None:
    # Der Stein von 2 auf a1 steht am Rand und hat keinen Zug nach vorn.
    z = leer(dran=2, a1=2, h8=1)
    ergebnis = DAME.ergebnis(z)
    assert ergebnis is not None and ergebnis.gewinner == 1
    assert ergebnis.grund == "Kein Zug mehr möglich"


def test_die_sicht_zeigt_zuege_nur_dem_der_dran_ist() -> None:
    z = neu()
    assert len(DAME.sicht(z, 1).zuege) == 7
    assert DAME.sicht(z, 2).zuege == []
    assert DAME.sicht(z, None).zuege == []
    with pytest.raises(Regelverstoss, match="nicht dran"):
        tu(z, 2, "b6", "a5")
