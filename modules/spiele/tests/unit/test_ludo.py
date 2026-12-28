"""Ludo: raus mit der 6, rauswerfen, ins Ziel mit genauer Zahl."""

from __future__ import annotations

import random
from typing import Any

import pytest

from homepi_spiele.regeln import Regelverstoss
from homepi_spiele.regeln.ludo import HAUS, LUDO, TEAMLUDO, LudoZustand


class Wuerfel(random.Random):
    """Ein Zufall, der die Würfe vorgibt."""

    def __init__(self, *wuerfe: int) -> None:
        super().__init__(0)
        self.wuerfe = list(wuerfe)

    def randint(self, a: int, b: int) -> int:
        return self.wuerfe.pop(0)


def zug(z: LudoZustand, sitz: int, *wuerfe: int, spiel: Any = LUDO, **daten: Any) -> LudoZustand:
    return spiel.ziehen(z, sitz, daten, Wuerfel(*wuerfe))


def test_drei_versuche_fuer_die_sechs() -> None:
    z = LUDO.neu(1, random.Random(1))
    z = zug(z, 1, 3, art="wuerfeln")
    z = zug(z, 1, 2, art="wuerfeln")
    assert z.dran == 1 and z.versuche == 2
    z = zug(z, 1, 4, art="wuerfeln")
    assert z.dran == 2


def test_raus_mit_der_sechs_und_noch_einmal() -> None:
    z = LUDO.neu(1, random.Random(1))
    z = zug(z, 1, 6, art="wuerfeln")
    assert z.phase == "ziehen" and LUDO.sicht(z, 1).ziele == {0: 0, 1: 0, 2: 0, 3: 0}
    assert LUDO.sicht(z, 2).ziele == {}
    z = zug(z, 1, art="ziehen", figur=0)
    assert z.figuren[0][0] == 0 and z.dran == 1 and z.phase == "wuerfeln"
    # Das Startfeld muss erst geräumt werden.
    z = zug(z, 1, 6, art="wuerfeln")
    assert LUDO.ziele(z, 0, 6) == {0: 6}
    with pytest.raises(Regelverstoss, match="so nicht"):
        zug(z, 1, art="ziehen", figur=1)


def test_rauswerfen() -> None:
    z = LUDO.neu(1, random.Random(1))
    # Platz 2 spielt Farbe 2, ihr Startfeld ist Feld 20 - und dort steht sie.
    z.figuren[0] = [17, HAUS, HAUS, HAUS]
    z.figuren[2] = [0, HAUS, HAUS, HAUS]
    z = zug(z, 1, 3, art="wuerfeln")
    z = zug(z, 1, art="ziehen", figur=0)
    assert z.figuren[0][0] == 20 and z.figuren[2][0] == HAUS and z.dran == 2
    assert z.letztes is not None and "wirft raus" in z.letztes[1]


def test_ins_ziel_nur_genau_und_ohne_ueberspringen() -> None:
    z = LUDO.neu(1, random.Random(1))
    z.figuren[0] = [38, 41, 43, 42]
    assert LUDO.ziele(z, 0, 2) == {0: 40}
    assert LUDO.ziele(z, 0, 4) == {}
    z.figuren[0] = [43, 42, 41, 39]
    z = zug(z, 1, 1, art="wuerfeln")
    z = zug(z, 1, art="ziehen", figur=3)
    erg = LUDO.ergebnis(z)
    assert erg is not None and erg.gewinner == 1


def test_im_team_kein_schlagen_beim_partner_und_weiterwuerfeln() -> None:
    z = TEAMLUDO.neu(1, random.Random(1))
    # Platz 1 (Farbe 0) und Platz 3 (Farbe 2) sind ein Team.
    z.figuren[0] = [17, HAUS, HAUS, HAUS]
    z.figuren[2] = [0, HAUS, HAUS, HAUS]
    assert TEAMLUDO.ziele(z, 0, 3) == {}
    z.figuren[0] = [40, 41, 42, 43]
    z = zug(z, 1, 4, spiel=TEAMLUDO, art="wuerfeln")
    # Platz 1 ist fertig - er zieht für seinen Partner.
    assert TEAMLUDO.sicht(z, 1).farbe == 2 and TEAMLUDO.sicht(z, 1).ziele == {0: 4}
