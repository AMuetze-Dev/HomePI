"""Rommé: ziehen, Sätze und Folgen mit Joker, Erstauslage, anlegen, ablegen."""

from __future__ import annotations

import random

import pytest

from homepi_spiele.regeln import Regelverstoss
from homepi_spiele.regeln.romme import ERSTAUSLAGE, ROMME, RommeZustand, ordne


def neu(beginner: int = 1) -> RommeZustand:
    return ROMME.neu(beginner, random.Random(8))


def lage(h1: list[str], h2: list[str], schritt: str = "handeln", dran: int = 1) -> RommeZustand:
    z = neu(dran)
    z.haende = [h1, h2]
    z.dran = dran
    z.schritt = schritt  # type: ignore[assignment]
    z.stapel = ["kreuz-2", "kreuz-3"]
    z.ablage = ["karo-5"]
    return z


def tu(z: RommeZustand, sitz: int, **zug: object) -> RommeZustand:
    return ROMME.ziehen(z, sitz, zug, random.Random(1))


@pytest.mark.parametrize(
    ("karten", "erwartet"),
    [
        (["herz-7", "pik-7", "kreuz-7"], ("satz", ["herz-7", "pik-7", "kreuz-7"])),
        (["herz-9", "herz-7", "herz-8"], ("folge", ["herz-7", "herz-8", "herz-9"])),
        (["herz-A", "herz-2", "herz-3"], ("folge", ["herz-A", "herz-2", "herz-3"])),
        (["herz-D", "herz-A", "herz-K"], ("folge", ["herz-D", "herz-K", "herz-A"])),
        (["herz-7", "joker-1", "herz-9"], ("folge", ["herz-7", "joker-1", "herz-9"])),
        (["herz-7", "herz-8", "joker-1"], ("folge", ["herz-7", "herz-8", "joker-1"])),
        (["herz-D", "herz-K", "joker-1"], ("folge", ["herz-D", "herz-K", "joker-1"])),
    ],
)
def test_ordne_erkennt_saetze_und_folgen(
    karten: list[str], erwartet: tuple[str, list[str]]
) -> None:
    meldung = ordne(karten)
    assert (meldung.art, meldung.karten) == erwartet


@pytest.mark.parametrize(
    "karten",
    [
        ["herz-7", "herz-7", "pik-7"],
        ["herz-7", "pik-8", "kreuz-9"],
        ["herz-K", "herz-A", "herz-2"],
        ["herz-7", "joker-1", "joker-2"],
        ["herz-7", "herz-8"],
        ["pik-K", "herz-A", "joker-2"],
    ],
)
def test_ordne_lehnt_ab(karten: list[str]) -> None:
    with pytest.raises(Regelverstoss):
        ordne(karten)


def test_erst_ziehen() -> None:
    z = lage(["herz-7"], ["pik-7"], schritt="ziehen")
    with pytest.raises(Regelverstoss, match="ziehen"):
        tu(z, 1, art="ablegen", karte="herz-7")
    z = tu(z, 1, art="ziehen", von="ablage")
    assert "karo-5" in z.haende[0]
    assert z.schritt == "handeln"


def test_erstauslage_braucht_40_punkte() -> None:
    hand = ["herz-7", "pik-7", "kreuz-7", "karo-K", "karo-D", "karo-B", "pik-2"]
    z = lage(hand, ["pik-3"])
    with pytest.raises(Regelverstoss, match=str(ERSTAUSLAGE)):
        tu(z, 1, art="auslegen", meldungen=[["herz-7", "pik-7", "kreuz-7"]])
    z = tu(
        z,
        1,
        art="auslegen",
        meldungen=[["herz-7", "pik-7", "kreuz-7"], ["karo-K", "karo-D", "karo-B"]],
    )
    assert z.draussen == [True, False]
    assert len(z.tisch) == 2
    assert z.haende[0] == ["pik-2"]


def test_anlegen_erst_wenn_man_draussen_ist() -> None:
    z = lage(["herz-10", "pik-2"], ["pik-3"])
    z.tisch = [ordne(["herz-7", "herz-8", "herz-9"])]
    with pytest.raises(Regelverstoss, match="draußen"):
        tu(z, 1, art="anlegen", karte="herz-10", an=0)
    z.draussen = [True, False]
    z = tu(z, 1, art="anlegen", karte="herz-10", an=0)
    assert z.tisch[0].karten == ["herz-7", "herz-8", "herz-9", "herz-10"]


def test_anlegen_an_einen_satz() -> None:
    z = lage(["karo-7", "herz-7", "pik-2"], ["pik-3"])
    z.draussen = [True, False]
    z.tisch = [ordne(["herz-7", "pik-7", "kreuz-7"])]
    with pytest.raises(Regelverstoss, match="passt"):
        tu(z, 1, art="anlegen", karte="herz-7", an=0)
    z = tu(z, 1, art="anlegen", karte="karo-7", an=0)
    assert len(z.tisch[0].karten) == 4


def test_ablegen_gibt_ab_und_wer_leer_ist_gewinnt() -> None:
    z = lage(["herz-10", "pik-2"], ["pik-3", "joker-1", "herz-K"])
    z = tu(z, 1, art="ablegen", karte="pik-2")
    assert z.dran == 2 and z.schritt == "ziehen"
    z.dran = 1
    z.schritt = "handeln"
    z = tu(z, 1, art="ablegen", karte="herz-10")
    ergebnis = ROMME.ergebnis(z)
    assert ergebnis is not None
    assert ergebnis.gewinner == 1
    assert "33" in ergebnis.grund


def test_sicht_verbirgt_die_andere_hand() -> None:
    z = lage(["herz-10", "pik-2"], ["pik-3"])
    assert ROMME.sicht(z, 1).hand == ["pik-2", "herz-10"]
    assert ROMME.sicht(z, None).hand is None
    assert ROMME.sicht(z, 2).karten == [2, 1]
