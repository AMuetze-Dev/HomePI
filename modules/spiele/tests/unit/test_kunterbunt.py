"""Kunterbunt: ablegen nach Farbe oder Wert, Aktionen, Strafen stapeln,
„Letzte!" rufen und erwischt werden - und was ein ungeduldiger Daumen
alles falsch machen kann."""

from __future__ import annotations

import random
from collections import Counter
from typing import Any

import pytest

from homepi_spiele.regeln import Regelverstoss
from homepi_spiele.regeln.kunterbunt import (
    KARTEN_AM_ANFANG,
    KUNTERBUNT,
    BuntZustand,
    blatt,
    wert,
)


def neu(beginner: int = 1, saat: int = 3) -> BuntZustand:
    return KUNTERBUNT.neu(beginner, random.Random(saat))


def lage(
    oben: str, h1: list[str], h2: list[str], dran: int = 1, farbe: str | None = None
) -> BuntZustand:
    z = neu(dran)
    z.ablage = [oben]
    z.farbe = farbe or oben.split("-")[0]
    z.haende = [h1, h2]
    z.stapel = [f"blau-{n}-1" for n in range(1, 10)]
    z.dran = dran
    return z


def zug(z: BuntZustand, sitz: int, **daten: Any) -> BuntZustand:
    return KUNTERBUNT.ziehen(z, sitz, daten, random.Random(1))


def leg(z: BuntZustand, sitz: int, karte: str, **mehr: Any) -> BuntZustand:
    return zug(z, sitz, art="legen", karte=karte, **mehr)


# ----------------------------------------------------------------- Blatt


def test_das_blatt_hat_hundert_eindeutige_karten() -> None:
    karten = blatt(random.Random(1))
    assert len(karten) == 100
    assert len(set(karten)) == 100
    werte = Counter(wert(k) for k in karten)
    assert werte["0"] == 4
    assert werte["5"] == 8
    assert werte["plus2"] == 8
    assert werte["aus"] == 8
    assert werte["wunsch"] == 4
    assert werte["plus4"] == 4


def test_austeilen_und_die_erste_karte_ist_eine_zahl() -> None:
    for saat in range(40):
        z = neu(saat=saat)
        assert [len(h) for h in z.haende] == [KARTEN_AM_ANFANG, KARTEN_AM_ANFANG]
        assert wert(z.ablage[-1]).isdigit()
        assert z.farbe == z.ablage[-1].split("-")[0]
        alle = z.stapel + z.ablage + z.haende[0] + z.haende[1]
        assert sorted(alle) == sorted(blatt(random.Random(0)))


# ------------------------------------------------------------- Ablegen


def test_farbe_oder_wert_muss_passen() -> None:
    z = lage("rot-5-1", ["rot-9-1", "gelb-5-1", "blau-1-1"], ["gelb-1-1"])
    z = leg(z, 1, "rot-9-1")
    assert z.dran == 2 and z.farbe == "rot"
    z.dran = 1
    z.ablage.append("rot-5-2")
    z = leg(z, 1, "gelb-5-1")
    assert z.farbe == "gelb"
    z.dran = 1
    with pytest.raises(Regelverstoss, match="passt nicht"):
        leg(z, 1, "blau-1-1")


def test_aktion_auf_gleiche_aktion_passt_auch_in_anderer_farbe() -> None:
    z = lage("rot-aus-1", ["blau-aus-2", "gelb-3-1"], ["gelb-1-1"])
    z = leg(z, 1, "blau-aus-2")
    assert z.farbe == "blau"


def test_fremde_und_erfundene_karten_werden_abgelehnt() -> None:
    z = lage("rot-5-1", ["rot-9-1"], ["rot-8-1"])
    with pytest.raises(Regelverstoss, match="Hand"):
        leg(z, 1, "rot-8-1")
    with pytest.raises(Regelverstoss, match="Hand"):
        leg(z, 1, "lila-99-7")


def test_wer_nicht_dran_ist_darf_nicht_legen_und_nicht_ziehen() -> None:
    z = lage("rot-5-1", ["rot-9-1"], ["rot-8-1"], dran=1)
    with pytest.raises(Regelverstoss, match="nicht dran"):
        leg(z, 2, "rot-8-1")
    with pytest.raises(Regelverstoss, match="nicht dran"):
        zug(z, 2, art="ziehen")


def test_unsinnige_zuege_sind_kein_absturz() -> None:
    z = lage("rot-5-1", ["rot-9-1"], ["rot-8-1"])
    for kaputt in ({}, {"art": "zaubern"}, {"art": "legen"}, {"art": "legen", "karte": 5}):
        with pytest.raises(Regelverstoss):
            KUNTERBUNT.ziehen(z, 1, kaputt, random.Random(1))


def test_ein_abgelehnter_zug_veraendert_nichts() -> None:
    z = lage("rot-5-1", ["rot-9-1", "blau-1-1"], ["rot-8-1"])
    vorher = z.model_copy(deep=True)
    with pytest.raises(Regelverstoss):
        leg(z, 1, "blau-1-1")
    assert z == vorher


# ------------------------------------------------------------- Aktionen


def test_aussetzen_heisst_zu_zweit_noch_einmal() -> None:
    z = lage("rot-5-1", ["rot-aus-1", "rot-1-1"], ["gelb-1-1"])
    z = leg(z, 1, "rot-aus-1")
    assert z.dran == 1


def test_bunte_karte_braucht_eine_farbe() -> None:
    z = lage("rot-5-1", ["bunt-wunsch-1", "rot-1-1"], ["gelb-1-1"])
    with pytest.raises(Regelverstoss, match="Farbe"):
        leg(z, 1, "bunt-wunsch-1")
    with pytest.raises(Regelverstoss):
        leg(z, 1, "bunt-wunsch-1", wunsch="bunt")
    z = leg(z, 1, "bunt-wunsch-1", wunsch="gruen")
    assert z.farbe == "gruen" and z.dran == 2


def test_wunschfarbe_muss_bedient_werden() -> None:
    z = lage("bunt-wunsch-1", ["rot-1-1"], ["gruen-2-1", "rot-2-1"], dran=2, farbe="gruen")
    with pytest.raises(Regelverstoss, match="passt nicht"):
        leg(z, 2, "rot-2-1")
    z = leg(z, 2, "gruen-2-1")
    assert z.farbe == "gruen"


def test_plus_zwei_laesst_ziehen() -> None:
    z = lage("rot-5-1", ["rot-plus2-1", "rot-1-1"], ["gelb-1-1"])
    z = leg(z, 1, "rot-plus2-1")
    assert z.strafe == 2 and z.dran == 2
    with pytest.raises(Regelverstoss, match="ziehen"):
        leg(z, 2, "gelb-1-1")
    z = zug(z, 2, art="ziehen")
    assert len(z.haende[1]) == 3 and z.strafe == 0 and z.dran == 1


def test_strafen_stapeln_sich() -> None:
    z = lage("rot-5-1", ["rot-plus2-1", "rot-1-1"], ["gelb-plus2-1", "gelb-1-1"])
    z = leg(z, 1, "rot-plus2-1")
    z = leg(z, 2, "gelb-plus2-1")
    assert z.strafe == 4 and z.dran == 1
    z.haende[0].append("bunt-plus4-1")
    z = leg(z, 1, "bunt-plus4-1", wunsch="blau")
    assert z.strafe == 8 and z.farbe == "blau"


def test_plus_zwei_geht_nicht_auf_plus_vier() -> None:
    z = lage("bunt-plus4-1", ["rot-1-1"], ["blau-plus2-1", "gelb-1-1"], dran=2, farbe="blau")
    z.strafe = 4
    with pytest.raises(Regelverstoss, match="ziehen"):
        leg(z, 2, "blau-plus2-1")


# --------------------------------------------------------------- Ziehen


def test_nach_dem_ziehen_nur_die_gezogene_karte_oder_weiter() -> None:
    z = lage("rot-5-1", ["rot-1-1", "gelb-9-1"], ["gelb-1-1"])
    z.stapel = ["rot-7-2"]
    z = zug(z, 1, art="ziehen")
    assert z.gezogen == "rot-7-2"
    with pytest.raises(Regelverstoss, match="gezogen"):
        zug(z, 1, art="ziehen")
    with pytest.raises(Regelverstoss, match="gezogene"):
        leg(z, 1, "rot-1-1")
    z2 = leg(z, 1, "rot-7-2")
    assert z2.dran == 2
    z3 = zug(z, 1, art="weiter")
    assert z3.dran == 2 and z3.gezogen is None


def test_weiter_ohne_ziehen_geht_nicht() -> None:
    z = lage("rot-5-1", ["rot-1-1"], ["gelb-1-1"])
    with pytest.raises(Regelverstoss, match="Erst ziehen"):
        zug(z, 1, art="weiter")


def test_leerer_stapel_wird_aus_der_ablage_gemischt() -> None:
    z = lage("rot-5-1", ["gelb-9-1"], ["gelb-1-1"])
    z.stapel = []
    z.ablage = ["blau-3-1", "gruen-4-1", "rot-5-1"]
    z = zug(z, 1, art="ziehen")
    assert z.ablage == ["rot-5-1"]
    assert len(z.haende[0]) == 2 and len(z.stapel) == 1


def test_gar_nichts_mehr_zu_ziehen_ist_kein_haenger() -> None:
    """Alle Karten auf den Händen: Ziehen bringt nichts, weitergeben muss gehen."""
    z = lage("rot-5-1", ["gelb-9-1"], ["gelb-1-1"])
    z.stapel = []
    z = zug(z, 1, art="ziehen")
    assert z.gezogen is None and z.hat_gezogen
    z = zug(z, 1, art="weiter")
    assert z.dran == 2


def test_strafe_bei_fast_leerem_stapel_zieht_was_da_ist() -> None:
    z = lage("rot-plus2-1", ["gelb-9-1"], ["gelb-1-1"], dran=1)
    z.strafe = 6
    z.stapel = ["blau-1-1"]
    z = zug(z, 1, art="ziehen")
    assert len(z.haende[0]) == 2 and z.strafe == 0


# --------------------------------------------------------------- Letzte!


def test_wer_letzte_ruft_ist_sicher() -> None:
    z = lage("rot-5-1", ["rot-1-1", "rot-2-1"], ["gelb-1-1", "gelb-2-1"])
    z = leg(z, 1, "rot-1-1", ruf=True)
    assert z.gerufen[0]
    with pytest.raises(Regelverstoss, match="erwischen"):
        zug(z, 2, art="erwischt")


def test_wer_vergisst_wird_erwischt_und_zieht_zwei() -> None:
    z = lage("rot-5-1", ["rot-1-1", "rot-2-1"], ["gelb-1-1", "gelb-2-1"])
    z = leg(z, 1, "rot-1-1")
    assert KUNTERBUNT.sicht(z, 2).erwischbar
    assert not KUNTERBUNT.sicht(z, 1).erwischbar
    z = zug(z, 2, art="erwischt")
    assert len(z.haende[0]) == 3
    with pytest.raises(Regelverstoss, match="erwischen"):
        zug(z, 2, art="erwischt")


def test_nachrufen_rettet_solange_keiner_erwischt_hat() -> None:
    z = lage("rot-5-1", ["rot-1-1", "rot-2-1"], ["gelb-1-1", "gelb-2-1"])
    z = leg(z, 1, "rot-1-1")
    z = zug(z, 1, art="ruf")  # auch wenn der andere dran ist
    assert z.gerufen[0]
    assert not KUNTERBUNT.sicht(z, 2).erwischbar


def test_doppelt_rufen_ist_harmlos_und_frueh_rufen_verboten() -> None:
    z = lage("rot-5-1", ["rot-1-1", "rot-2-1", "rot-3-1"], ["gelb-1-1"])
    with pytest.raises(Regelverstoss, match="letzten"):
        zug(z, 1, art="ruf")
    z.haende[0] = ["rot-1-1"]
    z = zug(z, 1, art="ruf")
    z = zug(z, 1, art="ruf")
    assert z.gerufen[0]


def test_sich_selbst_erwischen_geht_nicht() -> None:
    z = lage("rot-5-1", ["rot-1-1"], ["gelb-1-1", "gelb-2-1"])
    with pytest.raises(Regelverstoss, match="erwischen"):
        zug(z, 1, art="erwischt")


def test_der_ruf_verfaellt_wenn_wieder_karten_kommen() -> None:
    z = lage("rot-5-1", ["rot-1-1", "gelb-7-1"], ["rot-plus2-1", "gelb-2-1"])
    z = leg(z, 1, "rot-1-1", ruf=True)
    z = leg(z, 2, "rot-plus2-1")
    z = zug(z, 1, art="ziehen")
    assert len(z.haende[0]) == 3 and not z.gerufen[0]


# ----------------------------------------------------------------- Ende


def test_wer_blank_ist_gewinnt_auch_mit_einer_aktion() -> None:
    z = lage("rot-5-1", ["rot-plus2-1"], ["gelb-1-1", "gelb-2-1"])
    z.gerufen = [True, False]
    z = leg(z, 1, "rot-plus2-1")
    ergebnis = KUNTERBUNT.ergebnis(z)
    assert ergebnis is not None and ergebnis.gewinner == 1
    assert KUNTERBUNT.am_zug(z) == frozenset()
    with pytest.raises(Regelverstoss, match="vorbei"):
        zug(z, 2, art="ziehen")
    with pytest.raises(Regelverstoss, match="vorbei"):
        zug(z, 2, art="erwischt")


# ---------------------------------------------------------------- Sicht


def test_die_sicht_verraet_die_fremde_hand_nicht() -> None:
    z = neu()
    eins = KUNTERBUNT.sicht(z, 1)
    tafel = KUNTERBUNT.sicht(z, None)
    assert eins.hand is not None and sorted(eins.hand) == sorted(z.haende[0])
    assert tafel.hand is None
    for k in z.haende[1]:
        assert k not in eins.model_dump_json()
        assert k not in tafel.model_dump_json()


def test_die_sicht_nennt_nur_spielbare_karten_wenn_man_dran_ist() -> None:
    z = lage("rot-5-1", ["rot-1-1", "gelb-9-1", "bunt-wunsch-1"], ["gelb-1-1"])
    assert set(KUNTERBUNT.sicht(z, 1).spielbar) == {"rot-1-1", "bunt-wunsch-1"}
    assert KUNTERBUNT.sicht(z, 2).spielbar == []
    z.stapel = ["blau-2-1"]
    z = zug(z, 1, art="ziehen")
    assert KUNTERBUNT.sicht(z, 1).spielbar == []


def test_eine_ganze_partie_endet_immer() -> None:
    """Zufallsspieler gegeneinander: keine Ausnahme, kein Hänger, immer 100 Karten."""
    for saat in range(30):
        zufall = random.Random(saat)
        z = KUNTERBUNT.neu(1, zufall)
        for _ in range(3000):
            if KUNTERBUNT.ergebnis(z):
                break
            sitz = z.dran
            sicht = KUNTERBUNT.sicht(z, sitz)
            if sicht.spielbar and zufall.random() < 0.9:
                karte = zufall.choice(sicht.spielbar)
                z = KUNTERBUNT.ziehen(
                    z, sitz, {"art": "legen", "karte": karte, "wunsch": "rot", "ruf": True}, zufall
                )
            elif z.hat_gezogen:
                z = KUNTERBUNT.ziehen(z, sitz, {"art": "weiter"}, zufall)
            else:
                z = KUNTERBUNT.ziehen(z, sitz, {"art": "ziehen"}, zufall)
            assert len(z.stapel + z.ablage + z.haende[0] + z.haende[1]) == 100
        assert KUNTERBUNT.ergebnis(z) is not None, f"Saat {saat} endet nicht"


# ------------------------------------------------------------ im Team

from homepi_spiele.regeln.kunterbunt import TEAMBUNT  # noqa: E402


def lage4(oben: str, haende: list[list[str]], dran: int = 1) -> BuntZustand:
    z = TEAMBUNT.neu(dran, random.Random(3))
    z.ablage = [oben]
    z.farbe = oben.split("-")[0]
    z.haende = haende
    z.stapel = [f"blau-{n}-1" for n in range(1, 10)]
    z.dran = dran
    return z


def zug4(z: BuntZustand, sitz: int, **daten: Any) -> BuntZustand:
    return TEAMBUNT.ziehen(z, sitz, daten, random.Random(1))


def test_zu_viert_bekommt_jeder_sieben_und_es_geht_reihum() -> None:
    z = TEAMBUNT.neu(2, random.Random(3))
    assert TEAMBUNT.modus == "teams"
    assert [len(h) for h in z.haende] == [KARTEN_AM_ANFANG] * 4
    assert z.gerufen == [False] * 4
    z = lage4("rot-5-1", [["rot-1-1", "gelb-2-1"]] * 4, dran=4)
    z = zug4(z, 4, art="legen", karte="rot-1-1")
    assert z.dran == 1


def test_aussetzen_ueberspringt_den_naechsten() -> None:
    z = lage4(
        "rot-5-1", [["rot-aus-1", "gelb-2-1"], ["gelb-3-1"] * 2, ["gelb-4-1"] * 2, ["gelb-5-1"] * 2]
    )
    z = zug4(z, 1, art="legen", karte="rot-aus-1")
    assert z.dran == 3


def test_plus_karten_treffen_den_naechsten() -> None:
    z = lage4(
        "rot-5-1",
        [["rot-plus2-1", "gelb-2-1"], ["gelb-3-1"] * 2, ["gelb-4-1"] * 2, ["gelb-5-1"] * 2],
    )
    z = zug4(z, 1, art="legen", karte="rot-plus2-1")
    assert z.dran == 2 and z.strafe == 2
    z = zug4(z, 2, art="ziehen")
    assert len(z.haende[1]) == 4 and z.dran == 3


def test_blank_gewinnt_das_ganze_team() -> None:
    z = lage4(
        "rot-5-1", [["gelb-1-1"] * 3, ["gelb-3-1"] * 3, ["rot-9-1"], ["gelb-5-1"] * 3], dran=3
    )
    z = zug4(z, 3, art="legen", karte="rot-9-1")
    ergebnis = TEAMBUNT.ergebnis(z)
    assert ergebnis is not None and ergebnis.gewinner == 1


def test_erwischt_wird_nur_wer_im_anderen_team_vergisst() -> None:
    z = lage4("rot-5-1", [["gelb-1-1"] * 3, ["gelb-3-1"], ["rot-9-1"], ["gelb-5-1"] * 3], dran=1)
    z.gerufen[2] = True  # Platz 3 hat gerufen, Platz 2 nicht
    assert TEAMBUNT.sicht(z, 1).erwischbar
    assert TEAMBUNT.sicht(z, 2).erwischbar is False
    z = zug4(z, 1, art="erwischt")
    assert len(z.haende[1]) == 3 and len(z.haende[2]) == 1
