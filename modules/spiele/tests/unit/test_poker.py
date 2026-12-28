"""Poker zu zweit (Texas Hold'em): Blinds, Setzrunden, Showdown, Chips."""

from __future__ import annotations

import random
from typing import Any

import pytest

from homepi_spiele.regeln import Regelverstoss
from homepi_spiele.regeln.poker import POKER, START, PokerZustand, beste_hand


def zug(z: PokerZustand, sitz: int, **daten: Any) -> PokerZustand:
    return POKER.ziehen(z, sitz, daten, random.Random(1))


def name(karten: str) -> str:
    return beste_hand(karten.split())[1]


def test_handbewertung() -> None:
    assert name("herz-A herz-K herz-D herz-B herz-10 pik-2 karo-3") == "Royal Flush"
    assert name("herz-9 herz-K herz-D herz-B herz-10 pik-2 karo-3") == "Straight Flush"
    assert name("herz-9 pik-9 karo-9 kreuz-9 herz-10 pik-2 karo-3") == "Vierling"
    assert name("herz-9 pik-9 karo-9 kreuz-2 herz-2 pik-5 karo-3") == "Full House"
    assert name("herz-9 herz-2 herz-5 herz-B herz-K pik-2 karo-3") == "Flush"
    assert name("herz-A pik-2 karo-3 kreuz-4 herz-5 pik-K karo-D") == "Straße"
    assert name("herz-9 pik-9 karo-9 kreuz-2 herz-4 pik-5 karo-K") == "Drilling"
    assert name("herz-9 pik-9 karo-4 kreuz-4 herz-2 pik-5 karo-K") == "Zwei Paare"
    assert name("herz-9 pik-9 karo-4 kreuz-3 herz-2 pik-7 karo-K") == "Ein Paar"
    assert name("herz-9 pik-B karo-4 kreuz-3 herz-2 pik-7 karo-K") == "Höchste Karte"
    hoch = beste_hand(["herz-A", "pik-A", "karo-K", "kreuz-7", "herz-2", "pik-3", "karo-8"])[0]
    tief = beste_hand(["herz-A", "pik-A", "karo-D", "kreuz-7", "herz-2", "pik-3", "karo-8"])[0]
    assert hoch > tief


def test_blinds_und_wer_anfaengt() -> None:
    z = POKER.neu(1, random.Random(3))
    # Platz 1 hat den Knopf: kleiner Blind, und vor dem Flop spricht er zuerst.
    assert z.setzt == [5, 10] and z.stapel_chips == [START - 5, START - 10]
    assert POKER.am_zug(z) == {1}
    assert [len(h) for h in z.haende] == [2, 2] and z.board == []
    sicht = POKER.sicht(z, 1)
    assert sicht.haende[0] == z.haende[0] and sicht.haende[1] == [None, None]
    assert sicht.zu_zahlen == 5 and sicht.min_auf == 20
    assert POKER.sicht(z, None).haende == [[None, None], [None, None]]


def test_mitgehen_checken_bis_zum_showdown() -> None:
    z = POKER.neu(1, random.Random(3))
    z = zug(z, 1, art="mitgehen")
    # Der große Blind darf noch: checken oder erhöhen.
    assert POKER.am_zug(z) == {2}
    z = zug(z, 2, art="mitgehen")
    assert z.strasse == "flop" and len(z.board) == 3
    # Nach dem Flop spricht zuerst, wer nicht den Knopf hat.
    assert POKER.am_zug(z) == {2}
    for strasse in ("turn", "river", "aus"):
        z = zug(z, 2, art="mitgehen")
        z = zug(z, 1, art="mitgehen")
        assert z.strasse == strasse
    assert z.ausgang is not None and z.ausgang.gezeigt
    assert sum(z.stapel_chips) == 2 * START
    # Beim Showdown sieht jeder beide Hände.
    assert None not in POKER.sicht(z, 2).haende[0]


def test_aussteigen_gibt_den_pott() -> None:
    z = POKER.neu(1, random.Random(3))
    z = zug(z, 1, art="erhoehen", auf=30)
    assert z.setzt == [30, 10] and POKER.am_zug(z) == {2}
    z = zug(z, 2, art="aussteigen")
    assert z.strasse == "aus" and z.ausgang is not None
    assert z.ausgang.gewinner == 1 and not z.ausgang.gezeigt
    assert z.stapel_chips == [START + 10, START - 10]
    # Wer ausgestiegen ist, zeigt seine Karten nicht.
    assert POKER.sicht(z, 1).haende[1] == [None, None]


def test_erhoehen_hat_grenzen() -> None:
    z = POKER.neu(1, random.Random(3))
    with pytest.raises(Regelverstoss, match="mindestens 20"):
        zug(z, 1, art="erhoehen", auf=15)
    with pytest.raises(Regelverstoss, match="Höchstens"):
        zug(z, 1, art="erhoehen", auf=START + 1)
    with pytest.raises(Regelverstoss, match="nicht dran"):
        zug(z, 2, art="mitgehen")


def test_alles_rein_und_die_naechste_hand() -> None:
    z = POKER.neu(1, random.Random(3))
    z = zug(z, 1, art="erhoehen", auf=START)
    z = zug(z, 2, art="mitgehen")
    # Beide alles drin: die Karten laufen durch.
    assert z.strasse == "aus" and len(z.board) == 5
    ergebnis = POKER.ergebnis(z)
    if z.ausgang is not None and z.ausgang.gewinner is None:
        assert ergebnis is None
        z = zug(z, 1, art="weiter")
        assert z.hand == 2 and z.knopf == 2
    else:
        assert ergebnis is not None and "Chips" in ergebnis.grund


def test_nach_der_letzten_hand_zaehlen_die_chips() -> None:
    z = POKER.neu(1, random.Random(3))
    z.hand = z.haende_max
    z = zug(z, 1, art="erhoehen", auf=30)
    z = zug(z, 2, art="aussteigen")
    ergebnis = POKER.ergebnis(z)
    assert ergebnis is not None and ergebnis.gewinner == 1
    with pytest.raises(Regelverstoss):
        zug(z, 1, art="weiter")
