"""Schwimmen (31): tauschen, schieben, klopfen, Schnauz, Leben."""

from __future__ import annotations

import random

import pytest

from homepi_spiele.regeln import Regelverstoss
from homepi_spiele.regeln.schwimmen import LEBEN, SCHWIMMEN, SchwimmZustand, wert


def neu(beginner: int = 1) -> SchwimmZustand:
    return SCHWIMMEN.neu(beginner, random.Random(2))


def lage(h1: list[str], h2: list[str], mitte: list[str], dran: int = 1) -> SchwimmZustand:
    z = neu(dran)
    z.haende = [h1, h2]
    z.mitte = mitte
    z.dran = dran
    z.stapel = ["kreuz-7", "kreuz-8", "kreuz-9", "pik-7", "pik-8", "pik-9"]
    return z


def tu(z: SchwimmZustand, sitz: int, **zug: object) -> SchwimmZustand:
    return SCHWIMMEN.ziehen(z, sitz, zug, random.Random(1))


@pytest.mark.parametrize(
    ("hand", "punkte"),
    [
        (["herz-A", "herz-K", "herz-10"], 31),
        (["herz-A", "pik-K", "karo-10"], 11),
        (["herz-7", "herz-8", "pik-A"], 15),
        (["herz-9", "pik-9", "karo-9"], 30.5),
    ],
)
def test_wert_einer_hand(hand: list[str], punkte: float) -> None:
    assert wert(hand) == punkte


def test_austeilen() -> None:
    z = neu()
    assert [len(h) for h in z.haende] == [3, 3]
    assert len(z.mitte) == 3
    assert z.leben == [LEBEN, LEBEN]


def test_eine_karte_tauschen() -> None:
    z = lage(
        ["herz-7", "pik-8", "karo-9"],
        ["kreuz-A", "kreuz-K", "pik-D"],
        ["herz-A", "herz-K", "karo-7"],
    )
    z = tu(z, 1, art="tauschen", hand="pik-8", mitte="herz-A")
    assert "herz-A" in z.haende[0] and "pik-8" in z.mitte
    assert z.dran == 2


def test_zweimal_schieben_bringt_eine_neue_mitte() -> None:
    z = lage(
        ["herz-7", "pik-8", "karo-9"],
        ["kreuz-A", "kreuz-K", "pik-D"],
        ["herz-A", "herz-K", "karo-7"],
    )
    z = tu(z, 1, art="schieben")
    z = tu(z, 2, art="schieben")
    assert z.mitte == ["pik-9", "pik-8", "pik-7"]


def test_klopfen_gibt_dem_anderen_einen_letzten_zug_dann_verliert_der_schlechtere() -> None:
    z = lage(
        ["herz-A", "herz-K", "karo-9"], ["kreuz-7", "pik-8", "karo-7"], ["pik-A", "pik-K", "pik-10"]
    )
    z = tu(z, 1, art="klopfen")
    assert z.geklopft == 1 and z.dran == 2
    z = tu(z, 2, art="alle")
    assert z.phase == "auswertung"
    # Platz 2 hat jetzt Pik 31 - das ist ein Schnauz, Platz 1 verliert.
    assert z.leben == [LEBEN - 1, LEBEN]


def test_wer_geklopft_hat_kann_nicht_noch_einmal() -> None:
    z = lage(
        ["herz-A", "herz-K", "karo-9"],
        ["kreuz-7", "pik-8", "karo-7"],
        ["pik-7", "kreuz-K", "karo-10"],
    )
    z = tu(z, 1, art="klopfen")
    z = tu(z, 2, art="schieben")
    assert z.phase == "auswertung"
    assert z.leben == [LEBEN, LEBEN - 1]
    with pytest.raises(Regelverstoss, match="nächsten Runde"):
        tu(z, 1, art="schieben")


def test_naechste_runde_und_das_ende() -> None:
    z = lage(
        ["herz-A", "herz-K", "karo-9"],
        ["kreuz-7", "pik-8", "karo-7"],
        ["pik-7", "kreuz-K", "karo-10"],
    )
    z.leben = [LEBEN, 1]
    z = tu(z, 1, art="klopfen")
    z = tu(z, 2, art="schieben")
    ergebnis = SCHWIMMEN.ergebnis(z)
    assert ergebnis is not None and ergebnis.gewinner == 1

    z2 = lage(
        ["herz-A", "herz-K", "karo-9"],
        ["kreuz-7", "pik-8", "karo-7"],
        ["pik-7", "kreuz-K", "karo-10"],
    )
    z2 = tu(z2, 1, art="klopfen")
    z2 = tu(z2, 2, art="schieben")
    z2 = tu(z2, 2, art="weiter")
    assert z2.phase == "runde"
    assert z2.runde == 2
    assert [len(h) for h in z2.haende] == [3, 3]


def test_die_sicht_zeigt_fremde_karten_erst_bei_der_auswertung() -> None:
    z = lage(
        ["herz-A", "herz-K", "karo-9"],
        ["kreuz-7", "pik-8", "karo-7"],
        ["pik-7", "kreuz-K", "karo-10"],
    )
    assert SCHWIMMEN.sicht(z, 1).haende == [["herz-A", "herz-K", "karo-9"], None]
    assert SCHWIMMEN.sicht(z, None).haende == [None, None]
    z = tu(z, 1, art="klopfen")
    z = tu(z, 2, art="schieben")
    assert SCHWIMMEN.sicht(z, None).haende[1] == ["kreuz-7", "pik-8", "karo-7"]
