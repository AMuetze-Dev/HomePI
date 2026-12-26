"""Blindflug: Jeder sieht die Karten des anderen, nur die eigenen nicht.
Hinweise geben, ablegen, ausspielen - und was dabei schiefgehen darf."""

from __future__ import annotations

import random
from collections import Counter
from typing import Any

import pytest

from homepi_spiele.regeln import Regelverstoss
from homepi_spiele.regeln.blindflug import (
    BLINDFLUG,
    BLITZE,
    HINWEISE,
    FlugZustand,
)


def neu(beginner: int = 1, saat: int = 5) -> FlugZustand:
    return BLINDFLUG.neu(beginner, random.Random(saat))


def zug(z: FlugZustand, sitz: int, **daten: Any) -> FlugZustand:
    return BLINDFLUG.ziehen(z, sitz, daten, random.Random(1))


def setze_hand(z: FlugZustand, sitz: int, werte: list[str]) -> list[str]:
    """Legt der Hand bestimmte Karten unter - Ids bleiben, Werte wechseln."""
    ids = z.haende[sitz - 1]
    for i, w in zip(ids, werte, strict=True):
        z.karten[i] = w
    return ids


def test_blatt_und_austeilen() -> None:
    z = neu()
    assert len(z.karten) == 50
    zahlen = Counter(w.split("-")[1] for w in z.karten.values())
    assert zahlen == {"1": 15, "2": 10, "3": 10, "4": 10, "5": 5}
    assert [len(h) for h in z.haende] == [5, 5]
    assert len(z.stapel) == 40
    assert z.hinweise == HINWEISE and z.blitze == 0


def test_die_eigenen_karten_stehen_nirgends_in_der_eigenen_sicht() -> None:
    """Die Ids verraten nichts, die Werte stehen nur beim anderen."""
    for saat in range(10):
        z = neu(saat=saat)
        eins = BLINDFLUG.sicht(z, 1)
        roh = eins.model_dump_json()
        assert all(k.karte is None for k in eins.eigene)
        assert [k.karte for k in eins.partner] == [z.karten[i] for i in z.haende[1]]
        # Die Tafel sieht der andere auch - dort steht keine Handkarte.
        tafel = BLINDFLUG.sicht(z, None).model_dump_json()
        for i in z.haende[0]:
            assert f'"karte":"{z.karten[i]}"' not in tafel
        assert '"karte":"' not in roh.split('"partner"')[0]


def test_hinweis_markiert_passende_und_merkt_was_es_nicht_ist() -> None:
    z = neu()
    ids = setze_hand(z, 2, ["rot-1", "gelb-1", "rot-4", "blau-2", "weiss-5"])
    z = zug(z, 1, art="hinweis", farbe="rot")
    assert z.hinweise == HINWEISE - 1 and z.dran == 2
    assert z.wissen[ids[0]].farbe == "rot" and z.wissen[ids[2]].farbe == "rot"
    assert "rot" in z.wissen[ids[1]].nicht_farben
    z.dran = 1
    z = zug(z, 1, art="hinweis", zahl=1)
    assert z.wissen[ids[1]].zahl == 1 and 1 in z.wissen[ids[3]].nicht_zahlen
    assert set(z.markiert) == {ids[0], ids[1]}


def test_falsche_hinweise_werden_abgelehnt() -> None:
    z = neu()
    setze_hand(z, 2, ["rot-1", "rot-2", "rot-3", "rot-4", "rot-5"])
    with pytest.raises(Regelverstoss, match="keine"):
        zug(z, 1, art="hinweis", farbe="blau")
    with pytest.raises(Regelverstoss, match="Farbe oder eine Zahl"):
        zug(z, 1, art="hinweis")
    with pytest.raises(Regelverstoss, match="Farbe oder eine Zahl"):
        zug(z, 1, art="hinweis", farbe="rot", zahl=1)
    with pytest.raises(Regelverstoss):
        zug(z, 1, art="hinweis", zahl=7)
    with pytest.raises(Regelverstoss):
        zug(z, 1, art="hinweis", farbe="lila")
    z.hinweise = 0
    with pytest.raises(Regelverstoss, match="Keine Hinweise"):
        zug(z, 1, art="hinweis", farbe="rot")


def test_ausspielen_passt_oder_blitzt() -> None:
    z = neu()
    ids = setze_hand(z, 1, ["rot-1", "rot-3", "gelb-2", "blau-1", "weiss-1"])
    z = zug(z, 1, art="ausspielen", karte=ids[0])
    assert z.reihen["rot"] == 1 and len(z.haende[0]) == 5 and z.dran == 2
    z.dran = 1
    z = zug(z, 1, art="ausspielen", karte=ids[1])
    assert z.reihen["rot"] == 1 and z.blitze == 1 and ids[1] in z.ablage


def test_eine_fuenf_bringt_einen_hinweis_zurueck() -> None:
    z = neu()
    ids = setze_hand(z, 1, ["rot-5", "rot-3", "gelb-2", "blau-1", "weiss-1"])
    z.reihen["rot"] = 4
    z.hinweise = 3
    z = zug(z, 1, art="ausspielen", karte=ids[0])
    assert z.reihen["rot"] == 5 and z.hinweise == 4


def test_ablegen_gibt_einen_hinweis_aber_nicht_ueber_acht() -> None:
    z = neu()
    ids = list(z.haende[0])
    with pytest.raises(Regelverstoss, match="Hinweise"):
        zug(z, 1, art="ablegen", karte=ids[0])
    z.hinweise = 5
    z = zug(z, 1, art="ablegen", karte=ids[0])
    assert z.hinweise == 6 and ids[0] in z.ablage


def test_fremde_karten_und_wer_nicht_dran_ist() -> None:
    z = neu()
    z.hinweise = 5
    with pytest.raises(Regelverstoss, match="Hand"):
        zug(z, 1, art="ablegen", karte=z.haende[1][0])
    with pytest.raises(Regelverstoss, match="Hand"):
        zug(z, 1, art="ausspielen", karte="k999")
    with pytest.raises(Regelverstoss, match="nicht dran"):
        zug(z, 2, art="ablegen", karte=z.haende[1][0])
    for kaputt in ({}, {"art": "schummeln"}, {"art": "ausspielen"}):
        with pytest.raises(Regelverstoss):
            BLINDFLUG.ziehen(z, 1, kaputt, random.Random(1))


def test_drei_blitze_beenden_den_flug() -> None:
    z = neu()
    ids = setze_hand(z, 1, ["rot-3", "rot-4", "gelb-2", "blau-3", "weiss-5"])
    z.blitze = BLITZE - 1
    z = zug(z, 1, art="ausspielen", karte=ids[0])
    ergebnis = BLINDFLUG.ergebnis(z)
    assert ergebnis is not None and ergebnis.gemeinsam and not ergebnis.geschafft
    with pytest.raises(Regelverstoss, match="vorbei"):
        zug(z, 2, art="hinweis", farbe="rot")


def test_leerer_stapel_gibt_jedem_noch_einen_zug() -> None:
    z = neu()
    z.hinweise = 4
    z.stapel = z.stapel[:1]
    z = zug(z, 1, art="ablegen", karte=z.haende[0][0])
    assert z.stapel == [] and z.rest_zuege == 2 and len(z.haende[0]) == 5
    z = zug(z, 2, art="ablegen", karte=z.haende[1][0])
    assert len(z.haende[1]) == 4 and BLINDFLUG.ergebnis(z) is None
    z = zug(z, 1, art="ablegen", karte=z.haende[0][0])
    ergebnis = BLINDFLUG.ergebnis(z)
    assert ergebnis is not None and ergebnis.geschafft
    assert "Punkte" in ergebnis.grund


def test_alle_reihen_voll_ist_der_volltreffer() -> None:
    z = neu()
    ids = setze_hand(z, 1, ["rot-5", "rot-3", "gelb-2", "blau-1", "weiss-1"])
    z.reihen = {"rot": 4, "gelb": 5, "gruen": 5, "blau": 5, "weiss": 5}
    z = zug(z, 1, art="ausspielen", karte=ids[0])
    ergebnis = BLINDFLUG.ergebnis(z)
    assert ergebnis is not None and ergebnis.geschafft and "25" in ergebnis.grund


def test_aufloesen_deckt_auf_und_endet() -> None:
    z = BLINDFLUG.aufloesen(neu())
    ergebnis = BLINDFLUG.ergebnis(z)
    assert ergebnis is not None and not ergebnis.geschafft
    assert all(k.karte for k in BLINDFLUG.sicht(z, 1).eigene)


def test_eine_ganze_partie_endet_immer() -> None:
    for saat in range(30):
        zufall = random.Random(saat)
        z = BLINDFLUG.neu(1, zufall)
        for _ in range(200):
            if BLINDFLUG.ergebnis(z):
                break
            sitz = z.dran
            eigene = z.haende[sitz - 1]
            wahl = zufall.random()
            partner = [z.karten[i] for i in z.haende[2 - sitz]]
            if wahl < 0.4 and z.hinweise and partner:
                z = BLINDFLUG.ziehen(
                    z, sitz, {"art": "hinweis", "farbe": partner[0].split("-")[0]}, zufall
                )
            elif wahl < 0.7 and z.hinweise < HINWEISE and eigene:
                z = BLINDFLUG.ziehen(z, sitz, {"art": "ablegen", "karte": eigene[0]}, zufall)
            elif eigene:
                z = BLINDFLUG.ziehen(z, sitz, {"art": "ausspielen", "karte": eigene[-1]}, zufall)
            assert 0 <= z.hinweise <= HINWEISE
        assert BLINDFLUG.ergebnis(z) is not None, f"Saat {saat} endet nicht"
