"""Expedition: aufsteigend auslegen, Wetten vorweg, ablegen, ziehen, werten."""

from __future__ import annotations

import random
from typing import Any

import pytest

from homepi_spiele.regeln import Regelverstoss
from homepi_spiele.regeln.expedition import EXPEDITION, ExpZustand, wertung


def neu(saat: int = 4) -> ExpZustand:
    return EXPEDITION.neu(1, random.Random(saat))


def zug(z: ExpZustand, sitz: int, **daten: Any) -> ExpZustand:
    return EXPEDITION.ziehen(z, sitz, daten, random.Random(1))


def lage(h1: list[str], h2: list[str] | None = None) -> ExpZustand:
    z = neu()
    z.haende = [h1, h2 or ["blau-2"]]
    z.stapel = ["weiss-2", "weiss-3", "weiss-4", "weiss-5"]
    return z


def test_austeilen() -> None:
    z = neu()
    assert [len(h) for h in z.haende] == [8, 8]
    assert len(z.stapel) == 60 - 16
    assert len(set(z.stapel + z.haende[0] + z.haende[1])) == 60


def test_wertung() -> None:
    assert wertung([]) == 0
    assert wertung(["rot-2"]) == -18
    assert wertung(["rot-w1", "rot-w2"]) == -60
    assert wertung(["rot-w1", "rot-5", "rot-10"]) == (15 - 20) * 2
    acht = ["rot-3", "rot-4", "rot-5", "rot-6", "rot-7", "rot-8", "rot-9", "rot-10"]
    assert wertung(acht) == (52 - 20) + 20


def test_aufsteigend_und_wetten_nur_vorweg() -> None:
    z = lage(["rot-5", "rot-3", "rot-w1", "rot-9", "blau-4"])
    z = zug(z, 1, art="legen", karte="rot-5")
    assert z.phase == "ziehen" and z.dran == 1
    z = zug(z, 1, art="ziehen", quelle="stapel")
    assert z.phase == "legen" and z.dran == 2
    z.dran = 1
    with pytest.raises(Regelverstoss, match="höher"):
        zug(z, 1, art="legen", karte="rot-3")
    with pytest.raises(Regelverstoss, match="Wette"):
        zug(z, 1, art="legen", karte="rot-w1")


def test_ablegen_und_vom_ablagestapel_ziehen_aber_nicht_dieselbe() -> None:
    z = lage(["rot-5", "blau-4"], ["gelb-2"])
    z = zug(z, 1, art="ablegen", karte="rot-5")
    with pytest.raises(Regelverstoss, match="gerade"):
        zug(z, 1, art="ziehen", quelle="rot")
    with pytest.raises(Regelverstoss, match="leer"):
        zug(z, 1, art="ziehen", quelle="gruen")
    z = zug(z, 1, art="ziehen", quelle="stapel")
    z = zug(z, 2, art="ablegen", karte="gelb-2")
    z = zug(z, 2, art="ziehen", quelle="rot")
    assert "rot-5" in z.haende[1] and z.ablagen["rot"] == []


def test_reihenfolge_legen_dann_ziehen() -> None:
    z = lage(["rot-5", "blau-4"])
    with pytest.raises(Regelverstoss, match="Erst"):
        zug(z, 1, art="ziehen", quelle="stapel")
    z = zug(z, 1, art="legen", karte="rot-5")
    with pytest.raises(Regelverstoss, match="ziehen"):
        zug(z, 1, art="legen", karte="blau-4")
    with pytest.raises(Regelverstoss, match="nicht dran"):
        zug(z, 2, art="ziehen", quelle="stapel")


def test_fremde_karten_und_unsinn() -> None:
    z = lage(["rot-5"], ["blau-2"])
    with pytest.raises(Regelverstoss, match="Hand"):
        zug(z, 1, art="legen", karte="blau-2")
    for kaputt in ({}, {"art": "legen"}, {"art": "ziehen", "quelle": "lila"}):
        with pytest.raises(Regelverstoss):
            EXPEDITION.ziehen(z, 1, kaputt, random.Random(1))


def test_letzte_karte_vom_stapel_beendet_und_wertet() -> None:
    z = lage(["rot-5", "rot-6", "rot-7"], ["blau-2", "blau-3"])
    z.stapel = ["weiss-9"]
    z = zug(z, 1, art="legen", karte="rot-5")
    z = zug(z, 1, art="ziehen", quelle="stapel")
    ergebnis = EXPEDITION.ergebnis(z)
    assert ergebnis is not None and ergebnis.gewinner == 2  # -15 gegen 0
    with pytest.raises(Regelverstoss, match="vorbei"):
        zug(z, 2, art="legen", karte="blau-2")


def test_sicht_zeigt_die_fremde_hand_nicht() -> None:
    z = neu()
    eins = EXPEDITION.sicht(z, 1).model_dump_json()
    for k in z.haende[1]:
        assert f'"{k}"' not in eins
    assert EXPEDITION.sicht(z, None).hand is None


def test_ganze_partien_enden() -> None:
    for saat in range(20):
        zufall = random.Random(saat)
        z = EXPEDITION.neu(1, zufall)
        for _ in range(500):
            if EXPEDITION.ergebnis(z):
                break
            sitz = z.dran
            if z.phase == "legen":
                sicht = EXPEDITION.sicht(z, sitz)
                if sicht.legbar and zufall.random() < 0.5:
                    z = EXPEDITION.ziehen(
                        z, sitz, {"art": "legen", "karte": sicht.legbar[0]}, zufall
                    )
                else:
                    karte = z.haende[sitz - 1][0]
                    z = EXPEDITION.ziehen(z, sitz, {"art": "ablegen", "karte": karte}, zufall)
            else:
                z = EXPEDITION.ziehen(z, sitz, {"art": "ziehen", "quelle": "stapel"}, zufall)
        assert EXPEDITION.ergebnis(z) is not None
