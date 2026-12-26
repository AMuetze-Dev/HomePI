"""Tandemschach: zwei Bretter, zwei Teams. Was man schlägt, bekommt der
Partner und darf es auf seinem Brett einsetzen."""

from __future__ import annotations

import random
from typing import Any

import pytest

from homepi_spiele.regeln import Regelverstoss
from homepi_spiele.regeln.tandem import TANDEM, TandemZustand, brett_aus


def neu() -> TandemZustand:
    return TANDEM.neu(1, random.Random(1))


def zug(z: TandemZustand, sitz: int, **daten: Any) -> TandemZustand:
    return TANDEM.ziehen(z, sitz, daten, random.Random(1))


def test_zwei_bretter_beide_beginnen_mit_weiss() -> None:
    z = neu()
    assert TANDEM.modus == "teams"
    # Brett A: 1 Weiß gegen 2 Schwarz. Brett B: 4 Weiß gegen 3 Schwarz.
    assert TANDEM.am_zug(z) == {1, 4}
    z = zug(z, 1, art="zug", von="e2", nach="e4")
    assert TANDEM.am_zug(z) == {2, 4}
    z = zug(z, 4, art="zug", von="d2", nach="d4")
    assert TANDEM.am_zug(z) == {2, 3}


def test_nicht_dran_und_fremdes_brett() -> None:
    z = neu()
    with pytest.raises(Regelverstoss, match="nicht dran"):
        zug(z, 2, art="zug", von="e7", nach="e5")
    with pytest.raises(Regelverstoss):
        zug(z, 1, art="zug", von="e7", nach="e5")


def test_geschlagenes_bekommt_der_partner() -> None:
    z = neu()
    z.bretter[0] = brett_aus("4k3/8/8/3n4/4P3/8/8/4K3 w - - 0 1")
    z = zug(z, 1, art="zug", von="e4", nach="d5")
    assert z.reserve == [[], [], ["N"], []]
    sicht = TANDEM.sicht(z, 3)
    assert sicht.reserve == ["S"]
    assert sicht.reserven[2] == ["bN"]


def test_einsetzen_aus_der_reserve() -> None:
    z = neu()
    z.bretter[1] = brett_aus("4k3/8/8/8/8/8/8/4K3 b - - 0 1")
    z.reserve[2] = ["N"]
    assert 3 in TANDEM.am_zug(z)
    z = zug(z, 3, art="setzen", figur="S", nach="e5")
    assert z.bretter[1].brett[4 * 8 + 4] == "n"
    assert z.reserve[2] == []
    assert z.bretter[1].weiss_am_zug
    assert z.bretter[1].notation[-1] == "S@e5"


def test_einsetzen_hat_regeln() -> None:
    z = neu()
    z.bretter[1] = brett_aus("4k3/8/8/8/8/8/8/4K3 b - - 0 1")
    z.reserve[2] = ["P"]
    with pytest.raises(Regelverstoss, match="Grundreihe"):
        zug(z, 3, art="setzen", figur="B", nach="a1")
    with pytest.raises(Regelverstoss, match="nicht in deiner Reserve"):
        zug(z, 3, art="setzen", figur="D", nach="e5")
    with pytest.raises(Regelverstoss, match="besetzt"):
        zug(z, 3, art="setzen", figur="B", nach="e8")


def test_matt_beendet_alles_fuer_das_team() -> None:
    z = neu()
    # Nach f3 e5 g4 Dh4 - Weiß auf Brett A ist matt.
    z.bretter[0] = brett_aus("rnb1kbnr/pppp1ppp/8/4p3/6Pq/5P2/PPPPP2P/RNBQKBNR w KQkq - 1 3")
    ergebnis = TANDEM.ergebnis(z)
    assert ergebnis is not None and ergebnis.gewinner == 2
    assert TANDEM.am_zug(z) == frozenset()


def test_kein_matt_wenn_die_reserve_noch_dazwischen_kann() -> None:
    z = neu()
    z.bretter[0] = brett_aus("rnb1kbnr/pppp1ppp/8/4p3/6Pq/5P2/PPPPP2P/RNBQKBNR w KQkq - 1 3")
    z.reserve[0] = ["N"]
    assert TANDEM.ergebnis(z) is None
    assert TANDEM.sicht(z, 1).setzbar == {"S": ["f2", "g3"]}
    z = zug(z, 1, art="setzen", figur="S", nach="g3")
    assert TANDEM.ergebnis(z) is None


def test_umgewandelte_figur_kommt_als_bauer_zurueck() -> None:
    z = neu()
    z.bretter[0] = brett_aus("4k3/1P6/8/8/8/8/8/4K3 w - - 0 1")
    z = zug(z, 1, art="zug", von="b7", nach="b8", umwandlung="D")
    assert z.bretter[0].umgewandelt == [57]
    z = zug(z, 2, art="zug", von="e8", nach="d7")
    z = zug(z, 1, art="zug", von="b8", nach="c7")
    assert z.bretter[0].umgewandelt == [50]
    z = zug(z, 2, art="zug", von="d7", nach="c7")
    assert z.reserve[3] == ["P"]


def test_sicht_zeigt_beide_bretter() -> None:
    z = neu()
    sicht = TANDEM.sicht(z, 3)
    assert sicht.eigenes == 1 and sicht.weiss is False
    assert sicht.bretter[1].felder[4] == "wK"
    assert sicht.dran == [1, 4]
    assert sicht.zuege == {}
    assert "e2" in TANDEM.sicht(z, 4).zuege
    tafel = TANDEM.sicht(z, None)
    assert tafel.eigenes is None and tafel.zuege == {}
