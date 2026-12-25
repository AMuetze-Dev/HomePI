"""Halma (Sternhalma zu zweit): Brett, Schritte, Sprungketten, Ziel."""

from __future__ import annotations

import random

import pytest

from homepi_spiele.regeln import Regelverstoss
from homepi_spiele.regeln.halma import (
    FELDER,
    HALMA,
    LAGER,
    HalmaZustand,
    feld,
    ziele,
)


def neu(beginner: int = 1) -> HalmaZustand:
    return HALMA.neu(beginner, random.Random(1))


def leer(dran: int = 1, **steine: list[tuple[int, int]]) -> HalmaZustand:
    """Ein Brett, auf dem nur die genannten Steine stehen: eins=[(q, r)]."""
    z = neu(dran)
    z.steine = [0] * len(FELDER)
    for sitz, name in ((1, "eins"), (2, "zwei")):
        for q, r in steine.get(name, []):
            z.steine[feld(q, r)] = sitz
    return z


def zieh(z: HalmaZustand, sitz: int, von: int, nach: int) -> HalmaZustand:
    return HALMA.ziehen(z, sitz, {"art": "zug", "von": von, "nach": nach}, random.Random(1))


def test_das_sternbrett_hat_121_loecher_und_zehn_steine_je_lager() -> None:
    assert len(FELDER) == 121
    assert len(set(FELDER)) == 121
    z = neu()
    assert z.steine.count(1) == 10
    assert z.steine.count(2) == 10
    # Spieler 1 sitzt unten (r >= 5), Spieler 2 gegenueber.
    for i, (_q, r) in enumerate(FELDER):
        if r >= 5:
            assert z.steine[i] == 1 and LAGER[i] == 1
        elif r <= -5:
            assert z.steine[i] == 2 and LAGER[i] == 2
        else:
            assert z.steine[i] == 0


def test_ein_schritt_auf_ein_freies_nachbarloch() -> None:
    z = leer(eins=[(0, 0)], zwei=[(0, 4)])
    von = feld(0, 0)
    assert set(ziele(z.steine, von, 1)) == {
        feld(1, 0),
        feld(-1, 0),
        feld(0, 1),
        feld(0, -1),
        feld(1, -1),
        feld(-1, 1),
    }
    z = zieh(z, 1, von, feld(0, -1))
    assert z.steine[feld(0, -1)] == 1
    assert z.steine[von] == 0
    assert z.letzter == [von, feld(0, -1)]
    assert HALMA.am_zug(z) == frozenset({2})


def test_ein_besetztes_loch_ist_kein_ziel() -> None:
    z = leer(eins=[(0, 0)], zwei=[(0, -1)])
    with pytest.raises(Regelverstoss, match="nicht erlaubt"):
        zieh(z, 1, feld(0, 0), feld(0, -1))


def test_springen_ueber_jeden_stein_auch_mehrmals() -> None:
    # 1 springt ueber den eigenen Stein bei (0,-1) nach (0,-2),
    # dann ueber den fremden bei (1,-3) nach (2,-4).
    z = leer(eins=[(0, 0), (0, -1)], zwei=[(1, -3)])
    erreichbar = ziele(z.steine, feld(0, 0), 1)
    assert feld(0, -2) in erreichbar
    assert feld(2, -4) in erreichbar
    # Ein Schritt nach einem Sprung geht nicht: (0,-3) liegt neben (0,-2).
    assert feld(0, -3) not in erreichbar
    z = zieh(z, 1, feld(0, 0), feld(2, -4))
    assert z.letzter == [feld(0, 0), feld(0, -2), feld(2, -4)]
    # Uebersprungene Steine bleiben stehen.
    assert z.steine[feld(1, -3)] == 2
    assert z.steine[feld(0, -1)] == 1


def test_nur_ueber_einen_stein_nicht_ueber_eine_luecke() -> None:
    z = leer(eins=[(0, 0)], zwei=[(0, -2)])
    assert feld(0, -3) not in ziele(z.steine, feld(0, 0), 1)


def test_nicht_ueber_den_rand() -> None:
    # Die Spitze unten: (-4, 8). Ihre einzigen Nachbarn liegen darueber.
    spitze = feld(-4, 8)
    z = leer(eins=[(-4, 8)])
    assert set(ziele(z.steine, spitze, 1)) == {feld(-4, 7), feld(-3, 7)}


def test_wer_dran_ist_und_wem_der_stein_gehoert() -> None:
    z = leer(eins=[(0, 0)], zwei=[(0, -4)])
    with pytest.raises(Regelverstoss, match="nicht dran"):
        zieh(z, 2, feld(0, -4), feld(0, -3))
    with pytest.raises(Regelverstoss, match="nicht dein"):
        zieh(z, 1, feld(0, -4), feld(0, -3))
    with pytest.raises(Regelverstoss):
        HALMA.ziehen(z, 1, {"art": "zug", "von": 999, "nach": 0}, random.Random(1))


def test_wer_im_ziel_ist_bleibt_darin() -> None:
    # (1,-5) liegt im Ziel von Spieler 1; (1,-4) davor nicht.
    z = leer(eins=[(1, -5)])
    assert feld(1, -4) not in ziele(z.steine, feld(1, -5), 1)
    assert feld(2, -6) in ziele(z.steine, feld(1, -5), 1)


def lager_von(sitz: int) -> list[int]:
    return [i for i, lager in enumerate(LAGER) if lager == sitz]


def test_gewonnen_wenn_alle_zehn_im_gegenueberliegenden_lager_stehen() -> None:
    ziel = lager_von(2)
    z = leer()
    for i in ziel[1:]:
        z.steine[i] = 1
    letzter_stein = feld(0, -4)
    z.steine[letzter_stein] = 1
    z.steine[feld(0, 4)] = 2
    assert HALMA.ergebnis(z) is None
    luecke = ziel[0]
    z.steine[letzter_stein] = 0
    z.steine[luecke] = 1
    ergebnis = HALMA.ergebnis(z)
    assert ergebnis is not None
    assert ergebnis.gewinner == 1
    assert HALMA.am_zug(z) == frozenset()
    with pytest.raises(Regelverstoss, match="vorbei"):
        zieh(z, 2, feld(0, 4), feld(0, 3))


def test_wer_sein_lager_nicht_raeumt_kann_den_sieg_nicht_verhindern() -> None:
    # Das Ziel von 1 ist voll: neun eigene Steine und ein gegnerischer,
    # der nie auszieht. Das zaehlt als Sieg - sonst koennte man blockieren.
    ziel = lager_von(2)
    z = leer()
    for i in ziel[1:]:
        z.steine[i] = 1
    z.steine[ziel[0]] = 2
    ergebnis = HALMA.ergebnis(z)
    assert ergebnis is not None
    assert ergebnis.gewinner == 1


def test_die_sicht_nennt_die_ziele_nur_dem_der_dran_ist() -> None:
    z = neu(beginner=2)
    eins = HALMA.sicht(z, 1)
    zwei = HALMA.sicht(z, 2)
    tafel = HALMA.sicht(z, None)
    assert eins.zuege == []
    assert tafel.zuege == []
    assert zwei.zuege, "Wer dran ist, bekommt seine Zuege"
    for zug in zwei.zuege:
        assert z.steine[zug.von] == 2
        assert zug.nach
    assert zwei.dran == 2
    assert tafel.steine == z.steine
    assert len(tafel.orte) == 121
    # Die Orte passen in ein Raster von 25 x 17.
    assert {x for x, _ in tafel.orte} <= set(range(25))
    assert {y for _, y in tafel.orte} == set(range(17))
    assert tafel.im_ziel == [0, 0]


def test_eine_ganze_kurze_partie_von_der_grundstellung() -> None:
    z = neu()
    zuege = 0
    zufall = random.Random(7)
    while HALMA.ergebnis(z) is None and zuege < 40:
        sitz = z.dran
        sicht = HALMA.sicht(z, sitz)
        zug = zufall.choice(sicht.zuege)
        z = zieh(z, sitz, zug.von, zufall.choice(zug.nach))
        zuege += 1
    assert z.steine.count(1) == 10
    assert z.steine.count(2) == 10
    assert z.zuege == zuege
