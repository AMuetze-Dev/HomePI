"""Würfelpoker: dreimal würfeln, halten, eintragen, Bonus, Ende."""

from __future__ import annotations

import random

import pytest

from homepi_spiele.regeln import Regelverstoss
from homepi_spiele.regeln.wuerfelpoker import FELDER, WUERFELPOKER, PokerZustand, punkte


def neu(beginner: int = 1) -> PokerZustand:
    return WUERFELPOKER.neu(beginner, random.Random(1))


def wirf(z: PokerZustand, sitz: int, halten: list[bool] | None = None) -> PokerZustand:
    zug = {"art": "wuerfeln", "halten": halten or [False] * 5}
    return WUERFELPOKER.ziehen(z, sitz, zug, random.Random(7))


def trag(z: PokerZustand, sitz: int, feld: str) -> PokerZustand:
    return WUERFELPOKER.ziehen(z, sitz, {"art": "eintragen", "feld": feld}, random.Random(1))


@pytest.mark.parametrize(
    ("wuerfel", "feld", "wert"),
    [
        ([1, 1, 3, 1, 6], "einer", 3),
        ([6, 6, 2, 6, 6], "sechser", 24),
        ([2, 2, 2, 5, 6], "dreierpasch", 17),
        ([2, 2, 3, 5, 6], "dreierpasch", 0),
        ([4, 4, 4, 4, 1], "viererpasch", 17),
        ([3, 3, 5, 5, 5], "fullhouse", 25),
        ([5, 5, 5, 5, 5], "fullhouse", 0),
        ([1, 2, 3, 4, 6], "kleine", 30),
        ([3, 4, 5, 6, 6], "kleine", 30),
        ([1, 2, 3, 5, 6], "kleine", 0),
        ([2, 3, 4, 5, 6], "grosse", 40),
        ([1, 2, 3, 4, 6], "grosse", 0),
        ([5, 5, 5, 5, 5], "poker", 50),
        ([1, 2, 3, 4, 6], "chance", 16),
    ],
)
def test_punkte_je_feld(wuerfel: list[int], feld: str, wert: int) -> None:
    assert punkte(wuerfel, feld) == wert


def test_erst_wuerfeln_dann_eintragen() -> None:
    z = neu()
    with pytest.raises(Regelverstoss, match="würfeln"):
        trag(z, 1, "chance")
    z = wirf(z, 1)
    assert z.wurf == 1
    assert all(1 <= w <= 6 for w in z.wuerfel)


def test_gehaltene_wuerfel_bleiben_liegen_und_nach_drei_wuerfen_ist_schluss() -> None:
    z = wirf(neu(), 1)
    vorher = list(z.wuerfel)
    z = wirf(z, 1, [True, True, False, False, True])
    assert [z.wuerfel[i] for i in (0, 1, 4)] == [vorher[i] for i in (0, 1, 4)]
    z = wirf(z, 1)
    with pytest.raises(Regelverstoss, match="drei"):
        wirf(z, 1)


def test_eintragen_gibt_ab_und_ein_feld_gibt_es_nur_einmal() -> None:
    z = wirf(neu(), 1)
    z.wuerfel = [6, 6, 6, 2, 2]
    z = trag(z, 1, "fullhouse")
    assert z.bloecke[0]["fullhouse"] == 25
    assert z.dran == 2
    assert z.wurf == 0
    z = wirf(z, 2)
    z = trag(z, 2, "chance")
    z = wirf(z, 1)
    with pytest.raises(Regelverstoss, match="schon"):
        trag(z, 1, "fullhouse")


def test_nur_wer_dran_ist() -> None:
    with pytest.raises(Regelverstoss, match="nicht dran"):
        wirf(neu(1), 2)


def test_bonus_ab_63_oben_und_das_ende() -> None:
    z = neu()
    oben = {"einer": 3, "zweier": 6, "dreier": 9, "vierer": 12, "fuenfer": 15, "sechser": 18}
    for sitz in (0, 1):
        z.bloecke[sitz] = {f: 0 for f in FELDER}
    z.bloecke[0].update(oben)
    z.bloecke[1]["chance"] = None
    z.dran = 2
    assert WUERFELPOKER.ergebnis(z) is None
    z = wirf(z, 2)
    z.wuerfel = [1, 1, 1, 1, 2]
    z = trag(z, 2, "chance")
    ergebnis = WUERFELPOKER.ergebnis(z)
    assert ergebnis is not None
    assert ergebnis.gewinner == 1
    assert ergebnis.grund == "98 zu 6"
    sicht = WUERFELPOKER.sicht(z, None)
    assert sicht.summen == [98, 6]
    assert sicht.bonus == [35, 0]
