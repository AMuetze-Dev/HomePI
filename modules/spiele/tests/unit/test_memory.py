"""Memory: Paare aufdecken - im Duell, klein für Kinder und allein."""

from __future__ import annotations

import random

import pytest

from homepi_spiele.regeln import Regelverstoss
from homepi_spiele.regeln.memory import (
    MEMORY,
    MEMORY_ALLEIN,
    MEMORY_KLEIN,
    MemoryZustand,
)


def zug(z: MemoryZustand, sitz: int, feld: int) -> MemoryZustand:
    return MEMORY.ziehen(z, sitz, {"art": "aufdecken", "feld": feld}, random.Random(1))


def paar_von(z: MemoryZustand, feld: int) -> int:
    return next(i for i, k in enumerate(z.karten) if k == z.karten[feld] and i != feld)


def fremd_zu(z: MemoryZustand, feld: int) -> int:
    return next(i for i, k in enumerate(z.karten) if k != z.karten[feld])


def test_jedes_motiv_liegt_genau_zweimal() -> None:
    for spiel, anzahl in ((MEMORY, 36), (MEMORY_KLEIN, 16), (MEMORY_ALLEIN, 36)):
        z = spiel.neu(1, random.Random(3))
        assert len(z.karten) == anzahl
        assert all(z.karten.count(k) == 2 for k in z.karten)


def test_die_spielarten() -> None:
    assert MEMORY.modus == "duell" and MEMORY_KLEIN.modus == "duell"
    assert MEMORY_ALLEIN.modus == "einzel"


def test_ein_paar_gehoert_dem_finder_und_er_bleibt_dran() -> None:
    z = MEMORY.neu(1, random.Random(3))
    z = zug(z, 1, 0)
    z = zug(z, 1, paar_von(z, 0))
    assert z.besitzer[0] == 1 and z.dran == 1 and z.offen == []


def test_kein_paar_bleibt_offen_bis_der_andere_tippt() -> None:
    z = MEMORY.neu(1, random.Random(3))
    anders = fremd_zu(z, 0)
    z = zug(z, 1, 0)
    z = zug(z, 1, anders)
    assert z.dran == 2 and z.offen == [0, anders]
    sicht = MEMORY.sicht(z, 2)
    assert sicht.karten[0] is not None and sicht.karten[anders] is not None
    # Der nächste Tipp dreht die beiden um und deckt die neue Karte auf.
    neu = next(i for i in range(36) if i not in (0, anders))
    z = zug(z, 2, neu)
    assert z.offen == [neu]
    assert MEMORY.sicht(z, 1).karten[0] is None


def test_verdeckte_karten_verraet_die_sicht_nicht() -> None:
    z = MEMORY.neu(1, random.Random(3))
    for platz in (1, 2, None):
        assert all(k is None for k in MEMORY.sicht(z, platz).karten)


def test_dieselbe_karte_zweimal_und_gefundene_gehen_nicht() -> None:
    z = MEMORY.neu(1, random.Random(3))
    z = zug(z, 1, 0)
    with pytest.raises(Regelverstoss, match="schon offen"):
        zug(z, 1, 0)
    z = zug(z, 1, paar_von(z, 0))
    with pytest.raises(Regelverstoss, match="gefunden"):
        zug(z, 1, 0)


def test_wer_nicht_dran_ist_wird_abgelehnt() -> None:
    z = MEMORY.neu(1, random.Random(3))
    with pytest.raises(Regelverstoss, match="nicht dran"):
        zug(z, 2, 0)


def test_feld_ausserhalb_ist_kein_zug() -> None:
    z = MEMORY_KLEIN.neu(1, random.Random(3))
    with pytest.raises(Regelverstoss):
        MEMORY_KLEIN.ziehen(z, 1, {"art": "aufdecken", "feld": 16}, random.Random(1))


def _alles_abraeumen(spiel: object, z: MemoryZustand, sitz: int) -> MemoryZustand:
    erledigt: set[int] = set()
    for feld in range(len(z.karten)):
        if feld in erledigt:
            continue
        partner = paar_von(z, feld)
        z = spiel.ziehen(z, sitz, {"art": "aufdecken", "feld": feld}, random.Random(1))  # type: ignore[attr-defined]
        z = spiel.ziehen(z, sitz, {"art": "aufdecken", "feld": partner}, random.Random(1))  # type: ignore[attr-defined]
        erledigt |= {feld, partner}
    return z


def test_wer_mehr_paare_hat_gewinnt() -> None:
    z = _alles_abraeumen(MEMORY_KLEIN, MEMORY_KLEIN.neu(2, random.Random(5)), 2)
    ergebnis = MEMORY_KLEIN.ergebnis(z)
    assert ergebnis is not None and ergebnis.gewinner == 2
    assert MEMORY_KLEIN.am_zug(z) == frozenset()
    assert MEMORY_KLEIN.sicht(z, None).paare == [0, 8]


def test_gleich_viele_paare_ist_unentschieden() -> None:
    z = MEMORY_KLEIN.neu(1, random.Random(5))
    z = z.model_copy(update={"besitzer": [1] * 8 + [2] * 8})
    ergebnis = MEMORY_KLEIN.ergebnis(z)
    assert ergebnis is not None and ergebnis.gewinner is None


def test_allein_zaehlt_die_zuege_und_spielt_auf_jedem_platz() -> None:
    z = MEMORY_ALLEIN.neu(3, random.Random(5))
    with pytest.raises(Regelverstoss, match="schaust zu"):
        MEMORY_ALLEIN.ziehen(z, 1, {"art": "aufdecken", "feld": 0}, random.Random(1))
    anders = fremd_zu(z, 0)
    z = MEMORY_ALLEIN.ziehen(z, 3, {"art": "aufdecken", "feld": 0}, random.Random(1))
    z = MEMORY_ALLEIN.ziehen(z, 3, {"art": "aufdecken", "feld": anders}, random.Random(1))
    assert z.dran == 3 and z.zuege == 1
    z = _alles_abraeumen(MEMORY_ALLEIN, z, 3)
    ergebnis = MEMORY_ALLEIN.ergebnis(z)
    assert ergebnis is not None and ergebnis.geschafft
    assert "19 Zügen" in ergebnis.grund
