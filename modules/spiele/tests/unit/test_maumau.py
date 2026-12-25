"""Mau-Mau: bedienen, Sieben, Acht, Bube mit Wunsch, ziehen, Ende."""

from __future__ import annotations

import random

import pytest

from homepi_spiele.regeln import Regelverstoss
from homepi_spiele.regeln.maumau import KARTEN_AM_ANFANG, MAUMAU, MauZustand


def neu(beginner: int = 1) -> MauZustand:
    return MAUMAU.neu(beginner, random.Random(4))


def lage(oben: str, h1: list[str], h2: list[str], dran: int = 1) -> MauZustand:
    z = neu(dran)
    z.ablage = [oben]
    z.haende = [h1, h2]
    z.stapel = ["kreuz-9", "pik-9", "herz-9", "karo-9", "kreuz-10", "pik-10"]
    z.dran = dran
    return z


def leg(z: MauZustand, sitz: int, karte: str, wunsch: str | None = None) -> MauZustand:
    zug: dict[str, str] = {"art": "legen", "karte": karte}
    if wunsch:
        zug["wunsch"] = wunsch
    return MAUMAU.ziehen(z, sitz, zug, random.Random(1))


def zieh(z: MauZustand, sitz: int) -> MauZustand:
    return MAUMAU.ziehen(z, sitz, {"art": "ziehen"}, random.Random(1))


def test_austeilen() -> None:
    z = neu()
    assert [len(h) for h in z.haende] == [KARTEN_AM_ANFANG, KARTEN_AM_ANFANG]
    assert len(z.ablage) == 1
    assert len(z.stapel) == 32 - 2 * KARTEN_AM_ANFANG - 1


def test_farbe_oder_rang_muss_passen() -> None:
    z = lage("herz-9", ["herz-K", "pik-9", "kreuz-K", "karo-A"], ["pik-A"])
    z = leg(z, 1, "herz-K")
    assert z.dran == 2
    z.dran = 1
    z = leg(z, 1, "kreuz-K")
    z.dran = 1
    with pytest.raises(Regelverstoss, match="passt nicht"):
        leg(z, 1, "karo-A")


def test_karte_muss_auf_der_hand_sein() -> None:
    z = lage("herz-9", ["herz-K"], ["pik-A"])
    with pytest.raises(Regelverstoss, match="Hand"):
        leg(z, 1, "herz-A")


def test_sieben_laesst_ziehen_und_sieben_auf_sieben_verdoppelt() -> None:
    z = lage("herz-9", ["herz-7", "kreuz-K"], ["pik-7", "pik-A"])
    z = leg(z, 1, "herz-7")
    assert z.strafe == 2
    with pytest.raises(Regelverstoss, match="Sieben"):
        leg(z, 2, "pik-A")
    z = leg(z, 2, "pik-7")
    assert z.strafe == 4
    z = zieh(z, 1)
    assert len(z.haende[0]) == 5
    assert z.strafe == 0
    assert z.dran == 2


def test_acht_heisst_nochmal() -> None:
    z = lage("herz-9", ["herz-8", "herz-K"], ["pik-A"])
    z = leg(z, 1, "herz-8")
    assert z.dran == 1


def test_bube_geht_immer_und_wuenscht_eine_farbe() -> None:
    z = lage("herz-9", ["pik-B", "karo-K"], ["kreuz-A", "karo-A"])
    with pytest.raises(Regelverstoss, match="wünsch"):
        leg(z, 1, "pik-B")
    z = leg(z, 1, "pik-B", "karo")
    assert z.wunsch == "karo"
    with pytest.raises(Regelverstoss, match="Karo"):
        leg(z, 2, "kreuz-A")
    z = leg(z, 2, "karo-A")
    assert z.wunsch is None


def test_bube_nicht_auf_bube() -> None:
    z = lage("herz-B", ["pik-B", "herz-K"], ["kreuz-A"])
    with pytest.raises(Regelverstoss, match="Bube"):
        leg(z, 1, "pik-B", "karo")


def test_wer_zieht_darf_noch_legen_oder_weitergeben() -> None:
    z = lage("herz-9", ["pik-K"], ["kreuz-A"])
    z = zieh(z, 1)
    assert z.gezogen and z.dran == 1
    with pytest.raises(Regelverstoss, match="schon gezogen"):
        zieh(z, 1)
    z = MAUMAU.ziehen(z, 1, {"art": "weiter"}, random.Random(1))
    assert z.dran == 2
    assert not z.gezogen


def test_wer_keine_karte_mehr_hat_gewinnt() -> None:
    z = lage("herz-9", ["herz-K"], ["kreuz-A"])
    z = leg(z, 1, "herz-K")
    ergebnis = MAUMAU.ergebnis(z)
    assert ergebnis is not None and ergebnis.gewinner == 1


def test_sicht_verbirgt_die_andere_hand() -> None:
    z = lage("herz-9", ["herz-K", "pik-2"], ["kreuz-A"])
    eigen = MAUMAU.sicht(z, 1)
    assert eigen.hand == ["pik-2", "herz-K"]
    assert eigen.spielbar == ["herz-K"]
    assert eigen.karten == [2, 1]
    assert MAUMAU.sicht(z, None).hand is None
