"""Schocken: drei Würfel, Vorlage, Deckel."""

from __future__ import annotations

import random
from typing import Any

import pytest

from homepi_spiele.regeln import Regelverstoss
from homepi_spiele.regeln.schocken import SCHOCKEN, Hand, SchockZustand, bewerte


def zug(z: SchockZustand, sitz: int, **daten: Any) -> SchockZustand:
    return SCHOCKEN.ziehen(z, sitz, daten, random.Random(1))


@pytest.mark.parametrize(
    ("wuerfel", "name", "deckel"),
    [
        ([1, 1, 1], "Schock aus", 13),
        ([1, 5, 1], "Schock 5", 5),
        ([4, 4, 4], "General 4", 3),
        ([3, 5, 4], "Straße 3-4-5", 2),
        ([2, 6, 4], "642", 1),
    ],
)
def test_die_wuerfe(wuerfel: list[int], name: str, deckel: int) -> None:
    assert bewerte(wuerfel)[1:] == (name, deckel)


def test_reihenfolge() -> None:
    reihe = [[6, 5, 3], [1, 2, 3], [2, 2, 2], [1, 1, 2], [1, 1, 6], [1, 1, 1]]
    raenge = [bewerte(w)[0] for w in reihe]
    assert raenge == sorted(raenge)


def test_die_vorlage_legt_die_wuerfe_fest() -> None:
    z = SCHOCKEN.neu(1, random.Random(2))
    with pytest.raises(Regelverstoss, match="ersten Wurf"):
        zug(z, 1, art="wuerfeln", halten=[0])
    z = zug(z, 1, art="wuerfeln")
    z = zug(z, 1, art="fertig")
    # Ein Wurf der Vorlage - der Zweite hat auch nur einen.
    assert z.dran == 2 and z.grenze == 1 and z.erste is not None
    z = zug(z, 2, art="wuerfeln")
    assert z.erste is None and z.letzte is not None
    assert z.mitte + sum(z.deckel) == 13 and sum(z.deckel) >= 1
    assert z.vorlage == z.dran == 3 - z.letzte.gewinner


def test_gleich_hoch_gewinnt_wer_weniger_wuerfe_brauchte() -> None:
    z = SCHOCKEN.neu(1, random.Random(2))
    haende = [Hand(wuerfel=[6, 5, 3], wuerfe=2), Hand(wuerfel=[6, 5, 3], wuerfe=1)]
    SCHOCKEN._werte(z, haende)
    assert z.letzte is not None and z.letzte.gewinner == 2 and z.deckel == [1, 0]
    # Gleich viele Würfe: die Vorlage (jetzt Platz 1) gewinnt.
    haende = [Hand(wuerfel=[6, 5, 3], wuerfe=1), Hand(wuerfel=[6, 5, 3], wuerfe=1)]
    SCHOCKEN._werte(z, haende)
    assert z.letzte.gewinner == 1


def test_ist_die_mitte_leer_gibt_der_gewinner_ab() -> None:
    z = SCHOCKEN.neu(1, random.Random(2))
    z.mitte, z.deckel = 0, [3, 10]
    SCHOCKEN._werte(z, [Hand(wuerfel=[1, 1, 4], wuerfe=1), Hand(wuerfel=[6, 5, 2], wuerfe=1)])
    assert z.deckel == [0, 13]
    erg = SCHOCKEN.ergebnis(z)
    assert erg is not None and erg.gewinner == 1


def test_schock_aus_beendet_alles() -> None:
    z = SCHOCKEN.neu(1, random.Random(2))
    SCHOCKEN._werte(z, [Hand(wuerfel=[6, 5, 2], wuerfe=1), Hand(wuerfel=[1, 1, 1], wuerfe=3)])
    erg = SCHOCKEN.ergebnis(z)
    assert erg is not None and erg.gewinner == 2 and erg.grund == "Schock aus!"
