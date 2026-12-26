"""Whist: vier Spieler, zwei Teams, dreizehn Stiche, eine Trumpffarbe."""

from __future__ import annotations

import random
from typing import Any

import pytest

from homepi_spiele.regeln import Regelverstoss
from homepi_spiele.regeln.whist import WHIST, ZIEL, WhistZustand


def zug(z: WhistZustand, sitz: int, **daten: Any) -> WhistZustand:
    return WHIST.ziehen(z, sitz, daten, random.Random(1))


def test_austeilen() -> None:
    z = WHIST.neu(2, random.Random(5))
    assert WHIST.modus == "teams"
    assert [len(h) for h in z.haende] == [13] * 4
    assert len({k for h in z.haende for k in h}) == 52
    # Gegeben hat der Platz vor dem Beginner; seine letzte Karte bestimmt Trumpf.
    assert z.trumpfkarte in z.haende[0]
    assert z.trumpf == z.trumpfkarte.split("-")[0]
    assert WHIST.am_zug(z) == {2}


def lage(haende: list[list[str]], trumpf: str = "pik", dran: int = 1) -> WhistZustand:
    z = WHIST.neu(dran, random.Random(5))
    z.haende = haende
    z.trumpf = trumpf
    z.dran = dran
    return z


def test_farbe_bedienen() -> None:
    z = lage(
        [["herz-2", "kreuz-3"], ["herz-5", "karo-9"], ["pik-2", "pik-3"], ["kreuz-4", "kreuz-5"]]
    )
    z = zug(z, 1, art="legen", karte="herz-2")
    with pytest.raises(Regelverstoss, match="bedienen"):
        zug(z, 2, art="legen", karte="karo-9")
    with pytest.raises(Regelverstoss, match="nicht dran"):
        zug(z, 3, art="legen", karte="pik-2")
    assert WHIST.sicht(z, 2).spielbar == ["herz-5"]


def test_trumpf_sticht_sonst_die_hoechste_der_farbe() -> None:
    z = lage(
        [["herz-2", "kreuz-3"], ["herz-A", "karo-9"], ["pik-2", "pik-3"], ["herz-K", "kreuz-5"]]
    )
    for sitz, karte in ((1, "herz-2"), (2, "herz-A"), (3, "pik-2"), (4, "herz-K")):
        z = zug(z, sitz, art="legen", karte=karte)
    # Platz 3 hat nicht bedienen können und mit Trumpf gestochen.
    assert z.stiche == [1, 0]
    assert z.dran == 3 and z.stich == []
    assert [k for _, k in z.letzter_stich or []] == ["herz-2", "herz-A", "pik-2", "herz-K"]


def test_ende_der_runde_zaehlt_stiche_ueber_sechs() -> None:
    z = lage([["herz-2"], ["herz-3"], ["herz-4"], ["herz-5"]])
    z.stiche = [8, 4]
    for sitz, karte in ((1, "herz-2"), (2, "herz-3"), (3, "herz-4"), (4, "herz-5")):
        z = zug(z, sitz, art="legen", karte=karte)
    assert z.phase == "auswertung"
    assert z.stiche == [8, 5] and z.punkte == [2, 0]
    assert WHIST.am_zug(z) == {1, 2, 3, 4}
    z = zug(z, 3, art="weiter")
    assert z.phase == "spiel" and [len(h) for h in z.haende] == [13] * 4
    assert z.stiche == [0, 0]


def test_wer_zuerst_fuenf_punkte_hat_gewinnt() -> None:
    z = lage([["herz-2"], ["herz-3"], ["herz-4"], ["herz-5"]])
    z.stiche = [3, 9]
    z.punkte = [1, 3]
    for sitz, karte in ((1, "herz-2"), (2, "herz-3"), (3, "herz-4"), (4, "herz-5")):
        z = zug(z, sitz, art="legen", karte=karte)
    assert z.punkte == [1, 3 + 10 - 6]
    ergebnis = WHIST.ergebnis(z)
    assert ergebnis is not None and ergebnis.gewinner == 2
    assert z.punkte[1] >= ZIEL


def test_sicht_zeigt_nur_die_eigene_hand() -> None:
    z = WHIST.neu(1, random.Random(5))
    sicht = WHIST.sicht(z, 3)
    assert sicht.hand is not None and len(sicht.hand) == 13
    assert sicht.karten == [13, 13, 13, 13]
    assert sicht.team == 1
    assert WHIST.sicht(z, None).hand is None
