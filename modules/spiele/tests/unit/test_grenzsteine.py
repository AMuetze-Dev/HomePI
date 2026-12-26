"""Grenzsteine: an neun Steinen je drei Karten, die bessere Reihe gewinnt."""

from __future__ import annotations

import random
from typing import Any

import pytest

from homepi_spiele.regeln import Regelverstoss
from homepi_spiele.regeln.grenzsteine import GRENZE, GrenzZustand, staerke


def neu(saat: int = 6) -> GrenzZustand:
    return GRENZE.neu(1, random.Random(saat))


def zug(z: GrenzZustand, sitz: int, **daten: Any) -> GrenzZustand:
    return GRENZE.ziehen(z, sitz, daten, random.Random(1))


def test_staerke_reihenfolge() -> None:
    farbfolge = staerke(["rot-4", "rot-5", "rot-6"])
    drilling = staerke(["rot-9", "blau-9", "gelb-9"])
    farbe = staerke(["rot-1", "rot-5", "rot-9"])
    folge = staerke(["rot-7", "blau-8", "gelb-9"])
    summe = staerke(["rot-9", "blau-9", "gelb-8"])
    assert farbfolge > drilling > farbe > folge > summe
    assert staerke(["rot-1", "rot-2", "rot-3"]) < farbfolge
    # Reihenfolge der Karten egal
    assert staerke(["rot-6", "rot-4", "rot-5"]) == farbfolge


def test_austeilen() -> None:
    z = neu()
    assert [len(h) for h in z.haende] == [6, 6]
    assert len(z.stapel) == 54 - 12
    assert len(z.steine) == 9


def test_legen_zieht_nach_und_gibt_weiter() -> None:
    z = neu()
    karte = z.haende[0][0]
    z = zug(z, 1, art="legen", karte=karte, stein=4)
    assert z.steine[4].seiten[0] == [karte]
    assert len(z.haende[0]) == 6 and z.dran == 2


def test_falsche_legezuege() -> None:
    z = neu()
    with pytest.raises(Regelverstoss, match="Hand"):
        zug(z, 1, art="legen", karte=z.haende[1][0], stein=0)
    with pytest.raises(Regelverstoss):
        zug(z, 1, art="legen", karte=z.haende[0][0], stein=9)
    with pytest.raises(Regelverstoss):
        zug(z, 1, art="legen", karte=z.haende[0][0], stein=-1)
    with pytest.raises(Regelverstoss, match="nicht dran"):
        zug(z, 2, art="legen", karte=z.haende[1][0], stein=0)
    z.steine[0].seiten[0] = ["rot-1", "rot-2", "rot-3"]
    with pytest.raises(Regelverstoss, match="voll"):
        zug(z, 1, art="legen", karte=z.haende[0][0], stein=0)


def test_beide_seiten_voll_entscheidet_von_selbst() -> None:
    z = neu()
    z.haende = [["rot-6", "blau-1"], ["gelb-9", "blau-2"]]
    z.steine[2].seiten = [["rot-4", "rot-5"], ["gelb-7", "gelb-8"]]
    z = zug(z, 1, art="legen", karte="rot-6", stein=2)
    assert z.steine[2].zuerst_voll == 1 and z.steine[2].besitzer is None
    z = zug(z, 2, art="legen", karte="gelb-9", stein=2)
    # Farbfolge 4-5-6 gegen Farbfolge 7-8-9: die höhere gewinnt
    assert z.steine[2].besitzer == 2


def test_gleichstand_gewinnt_wer_zuerst_fertig_war() -> None:
    z = neu()
    z.haende = [["rot-6", "blau-1"], ["blau-6", "gelb-2"]]
    z.steine[0].seiten = [["rot-4", "rot-5"], ["blau-4", "blau-5"]]
    z = zug(z, 1, art="legen", karte="rot-6", stein=0)
    z = zug(z, 2, art="legen", karte="blau-6", stein=0)
    assert z.steine[0].besitzer == 1


def test_anspruch_mit_beweis() -> None:
    z = neu()
    z.dran = 1
    z.steine[3].seiten = [["rot-7", "rot-8", "rot-9"], ["blau-1"]]
    z.steine[3].zuerst_voll = 1
    # Blau 2 und 3 liegen noch irgendwo - Farbfolge 1-2-3 schlägt 7-8-9 nicht,
    # die Seite ist nicht zu schlagen: Anspruch gilt.
    z = zug(z, 1, art="anspruch", stein=3)
    assert z.steine[3].besitzer == 1 and z.dran == 1


def test_anspruch_ohne_beweis_wird_abgelehnt() -> None:
    z = neu()
    z.dran = 1
    z.steine[3].seiten = [["rot-1", "blau-5", "gelb-9"], ["gruen-8"]]
    with pytest.raises(Regelverstoss, match="beweisen"):
        zug(z, 1, art="anspruch", stein=3)
    z.steine[4].seiten = [["rot-1", "rot-2"], []]
    with pytest.raises(Regelverstoss, match="drei"):
        zug(z, 1, art="anspruch", stein=4)


def test_anspruch_auf_vergebenen_stein() -> None:
    z = neu()
    z.steine[1].besitzer = 2
    with pytest.raises(Regelverstoss, match="vergeben"):
        zug(z, 1, art="anspruch", stein=1)
    with pytest.raises(Regelverstoss, match="vergeben"):
        zug(z, 1, art="legen", karte=z.haende[0][0], stein=1)


def test_drei_nebeneinander_oder_fuenf_gewinnen() -> None:
    z = neu()
    for i in (2, 3):
        z.steine[i].besitzer = 1
    z.steine[4].seiten = [["rot-7", "rot-8", "rot-9"], ["blau-1"]]
    z.dran = 1
    z = zug(z, 1, art="anspruch", stein=4)
    ergebnis = GRENZE.ergebnis(z)
    assert ergebnis is not None and ergebnis.gewinner == 1
    z2 = neu()
    for i in (0, 2, 4, 6, 8):
        z2.steine[i].besitzer = 2
    ergebnis2 = GRENZE.ergebnis(z2)
    assert ergebnis2 is not None and ergebnis2.gewinner == 2


def test_wer_nicht_legen_kann_wird_uebersprungen() -> None:
    z = neu()
    z.stapel = []
    z.haende = [["rot-1"], []]
    z = zug(z, 1, art="legen", karte="rot-1", stein=0)
    # Lisa hat nichts, Aaron nichts mehr: Ende nach Steinen
    assert GRENZE.ergebnis(z) is not None


def test_sicht_zeigt_die_fremde_hand_nicht() -> None:
    z = neu()
    eins = GRENZE.sicht(z, 1).model_dump_json()
    for k in z.haende[1]:
        assert f'"{k}"' not in eins


def test_ganze_partien_enden() -> None:
    for saat in range(15):
        zufall = random.Random(saat)
        z = GRENZE.neu(1, zufall)
        for _ in range(200):
            if GRENZE.ergebnis(z):
                break
            sitz = z.dran
            frei = [
                i
                for i, s in enumerate(z.steine)
                if s.besitzer is None and len(s.seiten[sitz - 1]) < 3
            ]
            z = GRENZE.ziehen(
                z,
                sitz,
                {"art": "legen", "karte": z.haende[sitz - 1][0], "stein": zufall.choice(frei)},
                zufall,
            )
        assert GRENZE.ergebnis(z) is not None, f"Saat {saat}"
