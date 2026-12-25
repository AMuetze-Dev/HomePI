"""Wortduell: verstecken, raten, Wertung mit doppelten Buchstaben, Grenze."""

from __future__ import annotations

import random

import pytest

from homepi_spiele.regeln import Regelverstoss
from homepi_spiele.regeln.wortduell import VERSUCHE, WORTDUELL, WortZustand, bewerte


def neu() -> WortZustand:
    return WORTDUELL.neu(1, random.Random(1))


def tu(z: WortZustand, sitz: int, art: str, wort: str) -> WortZustand:
    return WORTDUELL.ziehen(z, sitz, {"art": art, "wort": wort}, random.Random(1))


@pytest.mark.parametrize(
    ("geheim", "versuch", "wertung"),
    [
        ("TISCH", "TISCH", "rrrrr"),
        ("TISCH", "SCHAF", "aaa.."),
        ("BLATT", "TATEN", "aaa.."),
        ("BLATT", "TATTE", "aa.r."),
        ("BLATT", "TTTTT", "...rr"),
        ("ÄPFEL", "ÄRGER", "r..r."),
    ],
)
def test_bewerte(geheim: str, versuch: str, wertung: str) -> None:
    zeichen = {"richtig": "r", "anderswo": "a", "nicht": "."}
    assert "".join(zeichen[w] for w in bewerte(geheim, versuch)) == wertung


def test_woerter_werden_geprueft_und_gross_geschrieben() -> None:
    z = neu()
    with pytest.raises(Regelverstoss, match="fünf"):
        tu(z, 1, "verstecken", "Haus")
    with pytest.raises(Regelverstoss, match="Buchstaben"):
        tu(z, 1, "verstecken", "Ha1us")
    z = tu(z, 1, "verstecken", "äpfel")
    assert z.woerter[0] == "ÄPFEL"


def test_raten_erst_wenn_beide_versteckt_haben() -> None:
    z = tu(neu(), 1, "verstecken", "tisch")
    with pytest.raises(Regelverstoss, match="versteck"):
        tu(z, 1, "raten", "stuhl")
    z = tu(z, 2, "verstecken", "stuhl")
    z = tu(z, 1, "raten", "stuhl")
    assert z.versuche[0][0].wertung == ["richtig"] * 5


def test_wer_zuerst_errraet_setzt_die_grenze() -> None:
    z = tu(tu(neu(), 1, "verstecken", "tisch"), 2, "verstecken", "stuhl")
    z = tu(z, 1, "raten", "kranz")
    z = tu(z, 1, "raten", "stuhl")
    assert WORTDUELL.ergebnis(z) is None
    z = tu(z, 2, "raten", "fisch")
    z = tu(z, 2, "raten", "wisch")
    ergebnis = WORTDUELL.ergebnis(z)
    assert ergebnis is not None and ergebnis.gewinner == 1


def test_gleich_viele_versuche_sind_unentschieden_und_nach_sechs_ist_schluss() -> None:
    z = tu(tu(neu(), 1, "verstecken", "tisch"), 2, "verstecken", "stuhl")
    for _ in range(VERSUCHE):
        z = tu(z, 1, "raten", "kranz")
    with pytest.raises(Regelverstoss, match="keine Versuche"):
        tu(z, 1, "raten", "kranz")
    for _ in range(VERSUCHE):
        z = tu(z, 2, "raten", "kranz")
    ergebnis = WORTDUELL.ergebnis(z)
    assert ergebnis is not None and ergebnis.gewinner is None


def test_die_sicht_verbirgt_das_fremde_wort() -> None:
    z = tu(tu(neu(), 1, "verstecken", "tisch"), 2, "verstecken", "stuhl")
    sicht = WORTDUELL.sicht(z, 1)
    assert sicht.woerter == ["TISCH", None]
    assert WORTDUELL.sicht(z, None).woerter == [None, None]
