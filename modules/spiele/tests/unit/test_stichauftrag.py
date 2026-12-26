"""Stichauftrag: gemeinsam Aufträge erfüllen, ohne über die Karten zu reden."""

from __future__ import annotations

import random
from typing import Any

import pytest

from homepi_spiele.regeln import Regelverstoss
from homepi_spiele.regeln.stichauftrag import STICH, StichZustand, gewinner_des_stichs


def neu(saat: int = 2) -> StichZustand:
    return STICH.neu(1, random.Random(saat))


def zug(z: StichZustand, sitz: int, **daten: Any) -> StichZustand:
    return STICH.ziehen(z, sitz, daten, random.Random(1))


def spielbereit(
    h1: list[str], h2: list[str], auftraege: list[tuple[str, int]], raus: int = 1
) -> StichZustand:
    z = neu()
    z.haende = [h1, h2]
    z.phase = "spiel"
    z.auftraege = [{"karte": k, "sitz": s, "erledigt": False} for k, s in auftraege]  # type: ignore[misc]
    z = StichZustand.model_validate(z.model_dump())
    z.dran = raus
    z.ausspieler = raus
    return z


def test_austeilen_und_stufe_waehlen() -> None:
    z = neu()
    assert [len(h) for h in z.haende] == [13, 13]
    assert z.phase == "stufe"
    with pytest.raises(Regelverstoss):
        zug(z, 1, art="stufe", anzahl=0)
    with pytest.raises(Regelverstoss):
        zug(z, 1, art="stufe", anzahl=9)
    z = zug(z, 2, art="stufe", anzahl=3)  # beide dürfen wählen
    assert z.phase == "auftraege" and len(z.angebot) == 3
    assert all(not k.startswith("rakete") for k in z.angebot)
    eigene = set(z.haende[0] + z.haende[1])
    assert set(z.angebot) <= eigene


def test_auftraege_reihum_nehmen_beginnend_beim_kommandanten() -> None:
    z = zug(neu(), 1, art="stufe", anzahl=2)
    kommandant = z.dran
    with pytest.raises(Regelverstoss, match="nicht dran"):
        zug(z, 3 - kommandant, art="nehmen", karte=z.angebot[0])
    with pytest.raises(Regelverstoss, match="Angebot"):
        zug(z, kommandant, art="nehmen", karte="rot-99")
    erster = z.angebot[0]
    z = zug(z, kommandant, art="nehmen", karte=erster)
    assert z.dran == 3 - kommandant
    z = zug(z, z.dran, art="nehmen", karte=z.angebot[0])
    assert z.phase == "spiel" and z.dran == kommandant
    assert [a.sitz for a in z.auftraege] == [kommandant, 3 - kommandant]


def test_farbe_bedienen_ist_pflicht() -> None:
    z = spielbereit(["rot-5", "blau-2"], ["rot-3", "gelb-9"], [("gelb-9", 1)])
    z = zug(z, 1, art="legen", karte="rot-5")
    with pytest.raises(Regelverstoss, match="bedienen"):
        zug(z, 2, art="legen", karte="gelb-9")
    z = zug(z, 2, art="legen", karte="rot-3")
    assert z.stich == [] and z.dran == 1


def test_wer_nicht_bedienen_kann_darf_alles() -> None:
    z = spielbereit(["rot-5", "blau-2"], ["gelb-9", "rakete-1"], [("blau-2", 1)])
    z = zug(z, 1, art="legen", karte="rot-5")
    z = zug(z, 2, art="legen", karte="rakete-1")
    assert z.dran == 2  # Trumpf gewinnt, wer gewinnt, spielt aus


def test_stichgewinner() -> None:
    assert gewinner_des_stichs([(1, "rot-5"), (2, "rot-9")]) == 2
    assert gewinner_des_stichs([(1, "rot-5"), (2, "blau-9")]) == 1
    assert gewinner_des_stichs([(1, "rot-5"), (2, "rakete-1")]) == 2
    assert gewinner_des_stichs([(2, "rakete-2"), (1, "rakete-4")]) == 1


def test_auftrag_erfuellt_und_alle_erfuellt_ist_geschafft() -> None:
    z = spielbereit(["rot-9", "blau-2"], ["rot-3", "gelb-9"], [("rot-3", 1)])
    z = zug(z, 1, art="legen", karte="rot-9")
    z = zug(z, 2, art="legen", karte="rot-3")
    ergebnis = STICH.ergebnis(z)
    assert ergebnis is not None and ergebnis.geschafft and ergebnis.gemeinsam


def test_auftrag_beim_falschen_gewinner_ist_verloren() -> None:
    z = spielbereit(["rot-2", "blau-2"], ["rot-3", "gelb-9"], [("rot-3", 1)])
    z = zug(z, 1, art="legen", karte="rot-2")
    z = zug(z, 2, art="legen", karte="rot-3")
    ergebnis = STICH.ergebnis(z)
    assert ergebnis is not None and not ergebnis.geschafft
    assert "Rot 3" in ergebnis.grund
    with pytest.raises(Regelverstoss, match="vorbei"):
        zug(z, 2, art="legen", karte="gelb-9")


def test_melden_einmal_und_nur_wahr() -> None:
    z = spielbereit(["rot-5", "rot-2", "rot-8", "blau-2"], ["rot-3", "gelb-9"], [("gelb-9", 1)])
    with pytest.raises(Regelverstoss, match="höchsten"):
        zug(z, 1, art="melden", karte="rot-5")
    with pytest.raises(Regelverstoss, match="Hand"):
        zug(z, 1, art="melden", karte="gelb-9")
    z = zug(z, 1, art="melden", karte="rot-8")
    assert z.meldungen[0] is not None and z.meldungen[0].art == "hoechste"
    assert z.dran == 1  # Melden kostet keinen Zug
    with pytest.raises(Regelverstoss, match="schon gemeldet"):
        zug(z, 1, art="melden", karte="blau-2")
    z = zug(z, 2, art="melden", karte="gelb-9")  # auch außer der Reihe
    assert z.meldungen[1] is not None and z.meldungen[1].art == "einzige"


def test_melden_nicht_mitten_im_stich_und_keine_raketen() -> None:
    z = spielbereit(["rot-5", "rakete-2"], ["rot-3", "gelb-9"], [("gelb-9", 1)])
    with pytest.raises(Regelverstoss, match="Rakete"):
        zug(z, 1, art="melden", karte="rakete-2")
    z = zug(z, 1, art="legen", karte="rot-5")
    with pytest.raises(Regelverstoss, match="Stich"):
        zug(z, 2, art="melden", karte="gelb-9")


def test_gemeldete_karte_gespielt_bleibt_als_meldung_sichtbar() -> None:
    z = spielbereit(["rot-5", "blau-2"], ["rot-3", "gelb-9"], [("gelb-9", 1)])
    z = zug(z, 1, art="melden", karte="blau-2")
    sicht = STICH.sicht(z, 2)
    assert sicht.meldungen[0] is not None and sicht.meldungen[0].karte == "blau-2"


def test_sicht_zeigt_die_fremde_hand_nicht() -> None:
    z = neu()
    eins = STICH.sicht(z, 1).model_dump_json()
    tafel = STICH.sicht(z, None)
    assert tafel.hand is None
    for k in z.haende[1]:
        assert f'"{k}"' not in eins


def test_zuege_in_falscher_phase() -> None:
    z = neu()
    with pytest.raises(Regelverstoss):
        zug(z, 1, art="legen", karte=z.haende[0][0])
    with pytest.raises(Regelverstoss):
        zug(z, 1, art="nehmen", karte=z.haende[0][0])
    for kaputt in ({}, {"art": "mogeln"}, {"art": "stufe", "anzahl": "drei"}):
        with pytest.raises(Regelverstoss):
            STICH.ziehen(z, 1, kaputt, random.Random(1))


def test_ganze_partien_enden_immer() -> None:
    for saat in range(30):
        zufall = random.Random(saat)
        z = STICH.neu(1, zufall)
        z = STICH.ziehen(z, 1, {"art": "stufe", "anzahl": 1 + saat % 5}, zufall)
        for _ in range(100):
            if STICH.ergebnis(z):
                break
            sitz = z.dran
            sicht = STICH.sicht(z, sitz)
            if z.phase == "auftraege":
                z = STICH.ziehen(z, sitz, {"art": "nehmen", "karte": z.angebot[0]}, zufall)
            else:
                karte = zufall.choice(sicht.spielbar)
                z = STICH.ziehen(z, sitz, {"art": "legen", "karte": karte}, zufall)
        assert STICH.ergebnis(z) is not None, f"Saat {saat} endet nicht"
