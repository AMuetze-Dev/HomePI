"""Blackjack: beide spielen gegen die Bank - wer am Ende mehr Chips hat, gewinnt."""

from __future__ import annotations

import random
from typing import Any

import pytest

from homepi_spiele.regeln import Regelverstoss
from homepi_spiele.regeln.blackjack import BLACKJACK, START, BJZustand, wert


def zug(z: BJZustand, sitz: int, **daten: Any) -> BJZustand:
    return BLACKJACK.ziehen(z, sitz, daten, random.Random(1))


def test_kartenwerte() -> None:
    assert wert(["herz-A", "pik-K"]) == (21, True)
    assert wert(["herz-A", "pik-A", "karo-9"]) == (21, True)
    assert wert(["herz-A", "pik-5", "karo-K"]) == (16, False)
    assert wert(["herz-10", "pik-B", "karo-2"]) == (22, False)
    assert wert(["herz-7", "pik-D"]) == (17, False)


def test_erst_setzen_dann_austeilen() -> None:
    z = BLACKJACK.neu(1, random.Random(3))
    assert z.chips == [START, START] and z.phase == "setzen"
    assert BLACKJACK.am_zug(z) == {1, 2}
    with pytest.raises(Regelverstoss, match="Einsatz"):
        zug(z, 1, art="setzen", einsatz=7)
    z = zug(z, 1, art="setzen", einsatz=20)
    assert z.phase == "setzen" and BLACKJACK.am_zug(z) == {2}
    z = zug(z, 2, art="setzen", einsatz=10)
    assert z.phase == "spielen"
    assert [len(h) for h in z.haende] == [2, 2] and len(z.bank) == 2
    # Die zweite Karte der Bank liegt verdeckt.
    sicht = BLACKJACK.sicht(z, 1)
    assert sicht.bank[1] is None and sicht.bank[0] is not None
    assert sicht.haende == z.haende


def lage(haende: list[list[str]], bank: list[str], stapel: list[str]) -> BJZustand:
    z = BLACKJACK.neu(1, random.Random(3))
    z.phase = "spielen"
    z.haende, z.bank, z.stapel = haende, bank, stapel
    z.einsatz = [20, 10]
    z.status = ["spielt", "spielt"]
    return z


def test_ziehen_stehen_und_die_bank() -> None:
    z = lage(
        [["herz-10", "pik-6"], ["karo-9", "kreuz-9"]],
        ["herz-K", "pik-6"],
        ["karo-4", "pik-3", "herz-2"],
    )
    z = zug(z, 1, art="karte")
    assert z.haende[0][-1] == "karo-4" and z.status[0] == "spielt"
    z = zug(z, 1, art="stehen")
    assert BLACKJACK.am_zug(z) == {2}
    z = zug(z, 2, art="stehen")
    # Die Bank zieht bis mindestens 17: 16 + 3 = 19.
    assert z.phase == "auswertung" and z.bank == ["herz-K", "pik-6", "pik-3"]
    assert z.gewinn == [20, -10]
    assert z.chips == [START + 20, START - 10]


def test_ueberkauft_verliert_sofort() -> None:
    z = lage([["herz-10", "pik-6"], ["karo-9", "kreuz-9"]], ["herz-K", "pik-7"], ["karo-K"])
    z = zug(z, 1, art="karte")
    assert z.status[0] == "ueber"
    with pytest.raises(Regelverstoss, match="fertig"):
        zug(z, 1, art="karte")


def test_verdoppeln_eine_karte_doppelter_einsatz() -> None:
    z = lage([["herz-6", "pik-5"], ["karo-9", "kreuz-9"]], ["herz-K", "pik-7"], ["karo-K"])
    z = zug(z, 1, art="doppeln")
    assert z.einsatz[0] == 40 and z.haende[0][-1] == "karo-K" and z.status[0] == "steht"
    z = zug(z, 2, art="stehen")
    assert z.gewinn[0] == 40


def test_black_jack_zahlt_drei_zu_zwei() -> None:
    z = BLACKJACK.neu(1, random.Random(3))
    z = zug(z, 1, art="setzen", einsatz=20)
    z.stapel = ["herz-A", "karo-9", "pik-10", "kreuz-9", "herz-K", "pik-7"]
    z = zug(z, 2, art="setzen", einsatz=10)
    assert z.haende[0] == ["herz-A", "pik-10"] and z.status[0] == "blackjack"
    z = zug(z, 2, art="stehen")
    assert z.phase == "auswertung"
    # Platz 2 hat 18 gegen 17 der Bank.
    assert z.gewinn == [30, 10]


def test_nach_den_runden_gewinnt_wer_mehr_chips_hat() -> None:
    z = lage([["herz-10", "pik-9"], ["karo-9", "kreuz-7"]], ["herz-K", "pik-8"], [])
    z.runde = z.runden
    z = zug(z, 1, art="stehen")
    z = zug(z, 2, art="stehen")
    ergebnis = BLACKJACK.ergebnis(z)
    assert ergebnis is not None and ergebnis.gewinner == 1
    assert "Chips" in ergebnis.grund


def test_weiter_und_pleite() -> None:
    z = lage([["herz-10", "pik-9"], ["karo-9", "kreuz-7"]], ["herz-K", "pik-8"], [])
    z.chips = [START, 10]
    z = zug(z, 1, art="stehen")
    z = zug(z, 2, art="stehen")
    # Platz 2 hat alles verloren - die Partie ist aus.
    assert z.chips[1] == 0
    ergebnis = BLACKJACK.ergebnis(z)
    assert ergebnis is not None and ergebnis.gewinner == 1
    z2 = lage([["herz-10", "pik-9"], ["karo-9", "kreuz-7"]], ["herz-K", "pik-8"], [])
    z2 = zug(zug(z2, 1, art="stehen"), 2, art="stehen")
    z2 = zug(z2, 2, art="weiter")
    assert z2.phase == "setzen" and z2.runde == 2 and z2.haende == [[], []]
