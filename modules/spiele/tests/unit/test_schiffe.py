"""Schiffe versenken: Aufstellen, Schiessen, Versenken - und was wer sehen darf."""

from __future__ import annotations

import random

import pytest

from homepi_spiele.regeln import Regelverstoss
from homepi_spiele.regeln.schiffe import FLOTTE, SCHIFFE, SchiffeZustand

# Eine feste Aufstellung, die die Regeln einhaelt: jedes Schiff in einer
# eigenen Zeile, dazwischen eine Zeile Wasser.
AUFSTELLUNG = [
    {"art": "setzen", "schiff": i, "x": 0, "y": 2 * i, "waagrecht": True}
    for i in range(len(FLOTTE))
]


def zufall() -> random.Random:
    return random.Random(7)


def neu(beginner: int = 1) -> SchiffeZustand:
    return SCHIFFE.neu(beginner, zufall())


def ziehe(z: SchiffeZustand, sitz: int, **zug: object) -> SchiffeZustand:
    return SCHIFFE.ziehen(z, sitz, zug, zufall())


def aufgestellt(beginner: int = 1) -> SchiffeZustand:
    z = neu(beginner)
    for sitz in (1, 2):
        for zug in AUFSTELLUNG:
            z = SCHIFFE.ziehen(z, sitz, zug, zufall())
        z = ziehe(z, sitz, art="bereit")
    return z


# ------------------------------------------------------------ Aufstellen


def test_am_anfang_stellen_beide_gleichzeitig_auf() -> None:
    z = neu()
    assert SCHIFFE.am_zug(z) == frozenset({1, 2})
    assert SCHIFFE.sicht(z, 1).phase == "aufstellen"


def test_ein_schiff_setzen_und_sehen() -> None:
    z = ziehe(neu(), 1, art="setzen", schiff=0, x=2, y=3, waagrecht=False)
    eigene = SCHIFFE.sicht(z, 1).felder[0].schiffe
    assert [(s.x, s.y, s.laenge, s.waagrecht) for s in eigene] == [(2, 3, 5, False)]


def test_ein_schiff_darf_nicht_aus_dem_feld_ragen() -> None:
    with pytest.raises(Regelverstoss, match="Feld"):
        ziehe(neu(), 1, art="setzen", schiff=0, x=6, y=0, waagrecht=True)


def test_schiffe_duerfen_sich_nicht_beruehren_auch_nicht_ueber_eck() -> None:
    z = ziehe(neu(), 1, art="setzen", schiff=4, x=0, y=0, waagrecht=True)  # (0,0)-(1,0)
    with pytest.raises(Regelverstoss, match="berühren"):
        ziehe(z, 1, art="setzen", schiff=3, x=2, y=1, waagrecht=True)  # Ecke an (1,0)
    # Mit einem Feld Abstand geht es.
    ziehe(z, 1, art="setzen", schiff=3, x=3, y=1, waagrecht=True)


def test_ein_schiff_neu_setzen_verschiebt_es() -> None:
    z = ziehe(neu(), 1, art="setzen", schiff=4, x=0, y=0, waagrecht=True)
    # Neben sich selbst darf es liegen - es wird ja verschoben.
    z = ziehe(z, 1, art="setzen", schiff=4, x=1, y=0, waagrecht=True)
    assert [(s.x, s.y) for s in SCHIFFE.sicht(z, 1).felder[0].schiffe] == [(1, 0)]


def test_entfernen() -> None:
    z = ziehe(neu(), 1, art="setzen", schiff=4, x=0, y=0, waagrecht=True)
    z = ziehe(z, 1, art="entfernen", schiff=4)
    assert SCHIFFE.sicht(z, 1).felder[0].schiffe == []


def test_zufaellig_aufstellen_setzt_die_ganze_flotte_regelgerecht() -> None:
    for saat in range(30):
        z = SCHIFFE.ziehen(neu(), 2, {"art": "zufall"}, random.Random(saat))
        sicht = SCHIFFE.sicht(z, 2)
        assert len(sicht.felder[1].schiffe) == len(FLOTTE)
        # Regelgerecht heisst: man kann damit bereit melden.
        SCHIFFE.ziehen(z, 2, {"art": "bereit"}, zufall())


def test_bereit_erst_mit_ganzer_flotte() -> None:
    with pytest.raises(Regelverstoss, match="alle Schiffe"):
        ziehe(neu(), 1, art="bereit")


def test_wer_bereit_ist_kann_nichts_mehr_verschieben_ausser_er_nimmt_es_zurueck() -> None:
    z = neu()
    for zug in AUFSTELLUNG:
        z = SCHIFFE.ziehen(z, 1, zug, zufall())
    z = ziehe(z, 1, art="bereit")
    assert SCHIFFE.am_zug(z) == frozenset({2})
    with pytest.raises(Regelverstoss):
        ziehe(z, 1, art="entfernen", schiff=0)
    z = ziehe(z, 1, art="zurueck")
    z = ziehe(z, 1, art="entfernen", schiff=0)


def test_sind_beide_bereit_beginnt_das_gefecht_mit_dem_beginner() -> None:
    z = aufgestellt(beginner=2)
    assert SCHIFFE.sicht(z, None).phase == "gefecht"
    assert SCHIFFE.am_zug(z) == frozenset({2})
    with pytest.raises(Regelverstoss):
        ziehe(z, 1, art="zurueck")


def test_im_gefecht_wird_nicht_mehr_aufgestellt() -> None:
    with pytest.raises(Regelverstoss):
        ziehe(aufgestellt(), 1, art="setzen", schiff=0, x=0, y=0, waagrecht=True)


def test_unbekannter_zug() -> None:
    with pytest.raises(Regelverstoss):
        ziehe(neu(), 1, art="mogeln")


# --------------------------------------------------------------- Gefecht


def test_wasser_gibt_den_zug_ab() -> None:
    z = ziehe(aufgestellt(), 1, art="schuss", x=9, y=9)
    assert SCHIFFE.am_zug(z) == frozenset({2})
    assert SCHIFFE.sicht(z, 1).felder[1].schuesse[0].ergebnis == "wasser"


def test_ein_treffer_gibt_noch_einen_schuss() -> None:
    z = ziehe(aufgestellt(), 1, art="schuss", x=0, y=0)
    assert SCHIFFE.am_zug(z) == frozenset({1})
    assert SCHIFFE.sicht(z, 1).felder[1].schuesse[0].ergebnis == "treffer"


def test_wer_nicht_dran_ist_schiesst_nicht() -> None:
    with pytest.raises(Regelverstoss, match="nicht dran"):
        ziehe(aufgestellt(beginner=1), 2, art="schuss", x=0, y=0)


def test_zweimal_auf_dasselbe_feld_geht_nicht() -> None:
    z = ziehe(aufgestellt(), 1, art="schuss", x=0, y=0)
    with pytest.raises(Regelverstoss, match="schon"):
        ziehe(z, 1, art="schuss", x=0, y=0)


def test_ausserhalb_des_feldes() -> None:
    with pytest.raises(Regelverstoss):
        ziehe(aufgestellt(), 1, art="schuss", x=10, y=0)


def test_versenkt_zeigt_das_schiff_auch_dem_gegner_und_der_tafel() -> None:
    z = aufgestellt()
    # Der Zerstoerer (2 Felder) liegt bei y=8.
    z = ziehe(z, 1, art="schuss", x=0, y=8)
    assert SCHIFFE.sicht(z, None).felder[1].schiffe == []
    z = ziehe(z, 1, art="schuss", x=1, y=8)
    for sicht in (SCHIFFE.sicht(z, 1), SCHIFFE.sicht(z, None)):
        assert [(s.x, s.y, s.laenge) for s in sicht.felder[1].schiffe] == [(0, 8, 2)]
        assert {s.ergebnis for s in sicht.felder[1].schuesse} == {"versenkt"}
        assert [e.versenkt for e in sicht.flotten[1]] == [False, False, False, False, True]


def test_alle_versenkt_beendet_das_spiel() -> None:
    z = aufgestellt()
    assert SCHIFFE.ergebnis(z) is None
    for i, (_, laenge) in enumerate(FLOTTE):
        for x in range(laenge):
            z = ziehe(z, 1, art="schuss", x=x, y=2 * i)
    ergebnis = SCHIFFE.ergebnis(z)
    assert ergebnis is not None
    assert ergebnis.gewinner == 1
    assert SCHIFFE.am_zug(z) == frozenset()
    with pytest.raises(Regelverstoss):
        ziehe(z, 1, art="schuss", x=9, y=9)


# ------------------------------------------------------ Was wer sieht


def test_die_gegnerischen_schiffe_bleiben_verdeckt() -> None:
    z = aufgestellt()
    assert SCHIFFE.sicht(z, 1).felder[1].schiffe == []
    assert SCHIFFE.sicht(z, 2).felder[0].schiffe == []
    tafel = SCHIFFE.sicht(z, None)
    assert tafel.felder[0].schiffe == [] and tafel.felder[1].schiffe == []


def test_auch_beim_aufstellen_verraet_die_sicht_nichts_vom_gegner() -> None:
    z = neu()
    for zug in AUFSTELLUNG[:3]:
        z = SCHIFFE.ziehen(z, 2, zug, zufall())
    sicht = SCHIFFE.sicht(z, 1)
    assert sicht.felder[1].schiffe == []
    assert all(e.gesetzt is None for e in sicht.flotten[1])
    assert '"x"' not in SCHIFFE.sicht(z, None).model_dump_json().replace(" ", "")


def test_nach_dem_ende_sieht_jeder_alles() -> None:
    z = aufgestellt()
    for i, (_, laenge) in enumerate(FLOTTE):
        for x in range(laenge):
            z = ziehe(z, 1, art="schuss", x=x, y=2 * i)
    tafel = SCHIFFE.sicht(z, None)
    assert len(tafel.felder[0].schiffe) == len(FLOTTE)
    assert tafel.phase == "ende"


def test_der_zustand_uebersteht_den_weg_durch_json() -> None:
    z = ziehe(aufgestellt(), 1, art="schuss", x=0, y=0)
    wieder = SCHIFFE.laden(z.model_dump(mode="json"))
    assert wieder == z
