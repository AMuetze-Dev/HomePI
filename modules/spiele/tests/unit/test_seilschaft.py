"""Seilschaft: verdeckte Würfel, offen gelegt, gemeinsam gewertet."""

from __future__ import annotations

import random
from typing import Any

import pytest

from homepi_spiele.regeln import Regelverstoss
from homepi_spiele.regeln.seilschaft import SEILSCHAFT, Aufgabe, SeilZustand, erfuellt


def zug(z: SeilZustand, sitz: int, **daten: Any) -> SeilZustand:
    return SEILSCHAFT.ziehen(z, sitz, daten, random.Random(1))


def bereit() -> SeilZustand:
    z = SEILSCHAFT.neu(1, random.Random(3))
    z.aufgaben = [
        Aufgabe(art="summe", wert=7, sicherung=True),
        Aufgabe(art="pasch"),
        Aufgabe(art="hoechstens", wert=5),
        Aufgabe(art="mindestens", wert=10),
    ]
    z.wuerfel = [[3, 2, 1, 6], [4, 2, 6, 1]]
    return z


@pytest.mark.parametrize(
    ("art", "wert", "a", "b", "soll"),
    [
        ("summe", 7, 3, 4, True),
        ("summe", 7, 3, 3, False),
        ("mindestens", 9, 4, 5, True),
        ("hoechstens", 5, 4, 2, False),
        ("pasch", 0, 5, 5, True),
        ("nachbarn", 0, 2, 3, True),
        ("nachbarn", 0, 2, 4, False),
        ("weit", 3, 1, 4, True),
        ("gleichart", 0, 2, 6, True),
        ("gleichart", 0, 2, 5, False),
    ],
)
def test_die_aufgaben(art: Any, wert: int, a: int, b: int, soll: bool) -> None:
    assert erfuellt(art, wert, a, b) is soll


def test_eigene_wuerfel_sieht_nur_man_selbst() -> None:
    z = bereit()
    assert SEILSCHAFT.sicht(z, 1).meine == [3, 2, 1, 6]
    assert SEILSCHAFT.sicht(z, 2).meine == [4, 2, 6, 1]
    tafel = SEILSCHAFT.sicht(z, None)
    assert tafel.meine is None and tafel.offen == [4, 4]
    assert "4" not in tafel.model_dump_json(include={"aufgaben"})


def test_abwechselnd_legen_und_dann_werten() -> None:
    z = bereit()
    with pytest.raises(Regelverstoss, match="nicht dran"):
        zug(z, 2, art="legen", wuerfel=0, aufgabe=0)
    z = zug(z, 1, art="legen", wuerfel=0, aufgabe=0)  # 3 an Summe 7
    assert SEILSCHAFT.am_zug(z) == {2}
    # Der gelegte Würfel ist offen - auch der andere sieht ihn.
    assert SEILSCHAFT.sicht(z, 2).aufgaben[0].wuerfel == [3, None]
    with pytest.raises(Regelverstoss, match="schon"):
        zug(zug(z, 2, art="legen", wuerfel=0, aufgabe=1), 1, art="legen", wuerfel=0, aufgabe=2)
    z = zug(z, 2, art="legen", wuerfel=0, aufgabe=0)  # 4 dazu: Summe 7
    z = zug(z, 1, art="legen", wuerfel=1, aufgabe=1)  # 2
    z = zug(z, 2, art="legen", wuerfel=1, aufgabe=1)  # 2: Pasch
    z = zug(z, 1, art="legen", wuerfel=2, aufgabe=2)  # 1
    z = zug(z, 2, art="legen", wuerfel=3, aufgabe=2)  # 1: Summe 2
    z = zug(z, 1, art="legen", wuerfel=3, aufgabe=3)  # 6
    assert z.phase == "legen"
    z = zug(z, 2, art="legen", wuerfel=2, aufgabe=3)  # 6: Summe 12
    assert z.phase == "auswertung" and z.hoehe == 4 and z.seile == 3
    assert SEILSCHAFT.am_zug(z) == {1, 2}
    assert [a.erfuellt for a in SEILSCHAFT.sicht(z, None).aufgaben] == [True] * 4

    z = zug(z, 2, art="weiter", etappe=1)
    assert z.etappe == 2 and z.phase == "legen" and z.dran == 2
    # Zweimal gedrückt bleibt einmal.
    assert zug(z, 1, art="weiter", etappe=1).etappe == 2


def test_reisst_die_sicherung_ist_ein_seil_weg() -> None:
    z = bereit()
    z.wuerfel = [[1, 1, 1, 1], [1, 1, 1, 1]]
    for i in range(4):
        z = zug(z, 1, art="legen", wuerfel=i, aufgabe=i)
        z = zug(z, 2, art="legen", wuerfel=i, aufgabe=i)
    # Pasch und Summe höchstens 5 halten, die Sicherung (Summe 7) nicht.
    assert z.hoehe == 2 and z.seile == 2
    assert z.letztes is not None and "Seil" in z.letztes.satz


def test_ein_haken_dreht_den_eigenen_wuerfel() -> None:
    z = bereit()
    z = zug(z, 1, art="haken", wuerfel=0, um=1)
    assert z.wuerfel[0][0] == 4 and z.haken == 2 and z.dran == 1
    with pytest.raises(Regelverstoss, match="Weiter als"):
        zug(z, 1, art="haken", wuerfel=3, um=1)
    z.haken = 0
    with pytest.raises(Regelverstoss, match="keinen Haken"):
        zug(z, 1, art="haken", wuerfel=1, um=1)


def test_gipfel_und_absturz() -> None:
    z = bereit()
    z.hoehe = z.ziel
    erg = SEILSCHAFT.ergebnis(z)
    assert erg is not None and erg.geschafft and erg.gemeinsam
    z.hoehe, z.seile = 0, 0
    erg = SEILSCHAFT.ergebnis(z)
    assert erg is not None and not erg.geschafft
    z.seile, z.etappe, z.phase = 2, z.etappen, "auswertung"
    erg = SEILSCHAFT.ergebnis(z)
    assert erg is not None and "unter dem Gipfel" in erg.grund
