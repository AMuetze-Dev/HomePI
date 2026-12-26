"""Tatort: ein Fall mit genau einer Lösung, gemeinsam gelöst."""

from __future__ import annotations

import random

import pytest

from homepi_spiele.regeln import Regelverstoss
from homepi_spiele.regeln.tatort import (
    GROESSE,
    OPFER,
    TATORT,
    VERSUCHE,
    TatortZustand,
    erfuellt,
    loesungen,
)


def neu(saat: int = 1) -> TatortZustand:
    return TATORT.neu(1, random.Random(saat))


def tu(z: TatortZustand, sitz: int, **zug: object) -> TatortZustand:
    return TATORT.ziehen(z, sitz, zug, random.Random(1))


@pytest.mark.parametrize("saat", range(8))
def test_jeder_fall_hat_genau_eine_loesung_und_die_regeln_stimmen(saat: int) -> None:
    z = neu(saat)
    assert loesungen(z.fall, 2) == [z.fall.loesung]
    zeilen = {f // GROESSE for f in z.fall.loesung}
    spalten = {f % GROESSE for f in z.fall.loesung}
    assert len(zeilen) == len(spalten) == len(z.fall.loesung)
    raum = z.fall.raeume[z.fall.loesung[OPFER]]
    im_raum = [p for p, f in enumerate(z.fall.loesung) if z.fall.raeume[f] == raum]
    assert sorted(im_raum) == sorted([OPFER, z.fall.taeter])
    assert all(erfuellt(h, z.fall, z.fall.loesung) for h in z.fall.hinweise)
    assert 3 <= len(z.fall.hinweise) <= 16


def test_beide_stellen_figuren_und_kreuze() -> None:
    z = neu()
    frei = next(f for f in range(GROESSE * GROESSE) if f not in z.fall.gesperrt)
    z = tu(z, 2, art="setzen", person=0, feld=frei)
    assert z.platz[0] == frei
    z = tu(z, 1, art="kreuz", feld=frei)
    assert frei in z.kreuze
    z = tu(z, 1, art="kreuz", feld=frei)
    assert frei not in z.kreuze
    z = tu(z, 1, art="setzen", person=0, feld=None)
    assert z.platz[0] is None
    z = tu(z, 2, art="abhaken", hinweis=0)
    assert z.abgehakt == [0]
    if z.fall.gesperrt:
        with pytest.raises(Regelverstoss, match="niemand"):
            tu(z, 1, art="setzen", person=1, feld=z.fall.gesperrt[0])


def test_der_richtige_taeter_loest_den_fall() -> None:
    z = neu()
    z = tu(z, 1, art="anklagen", person=z.fall.taeter)
    ergebnis = TATORT.ergebnis(z)
    assert ergebnis is not None and ergebnis.geschafft and ergebnis.gemeinsam
    assert TATORT.sicht(z, None).loesung == z.fall.loesung


def test_drei_falsche_verdaechtigungen_und_der_fall_ist_verloren() -> None:
    z = neu()
    falsche = [p for p in range(OPFER) if p != z.fall.taeter]
    for p in falsche[:VERSUCHE]:
        assert TATORT.ergebnis(z) is None
        z = tu(z, 1, art="anklagen", person=p)
    ergebnis = TATORT.ergebnis(z)
    assert ergebnis is not None and not ergebnis.geschafft
    assert TATORT.sicht(z, 1).angeklagt == falsche[:VERSUCHE]


def test_das_opfer_klagt_man_nicht_an() -> None:
    with pytest.raises(Regelverstoss):
        tu(neu(), 1, art="anklagen", person=OPFER)


def test_die_loesung_bleibt_verdeckt_bis_zum_ende() -> None:
    z = neu()
    sicht = TATORT.sicht(z, 1)
    assert sicht.loesung is None and sicht.taeter is None
    assert len(sicht.hinweise) == len(z.fall.hinweise)
    aufgeloest = TATORT.sicht(TATORT.aufloesen(z), 2)
    assert aufgeloest.taeter == z.fall.taeter


def test_notizen_mehrere_personen_je_feld_und_wieder_weg() -> None:
    z = neu()
    frei = [f for f in range(GROESSE * GROESSE) if f not in z.fall.gesperrt]
    z = tu(z, 1, art="notiz", feld=frei[0], person=2)
    z = tu(z, 2, art="notiz", feld=frei[0], person=0)
    z = tu(z, 2, art="notiz", feld=frei[1], person=2)
    # Sortiert nach Feld, dann Person - beide Handys sehen dasselbe.
    assert z.notizen == [[frei[0], 0], [frei[0], 2], [frei[1], 2]]
    z = tu(z, 1, art="notiz", feld=frei[0], person=2)
    assert z.notizen == [[frei[0], 0], [frei[1], 2]]
    assert TATORT.sicht(z, 1).notizen == z.notizen
    # Notizen stellen niemanden auf.
    assert z.platz == [None] * len(z.platz)


def test_notizen_nicht_auf_moebeln_und_nicht_nach_dem_ende() -> None:
    z = neu()
    if z.fall.gesperrt:
        with pytest.raises(Regelverstoss, match="niemand"):
            tu(z, 1, art="notiz", feld=z.fall.gesperrt[0], person=0)
    z = tu(z, 1, art="anklagen", person=z.fall.taeter)
    with pytest.raises(Regelverstoss, match="abgeschlossen"):
        tu(z, 1, art="notiz", feld=0, person=0)


def test_ein_alter_spielstand_ohne_notizen_laedt() -> None:
    roh = neu().model_dump()
    del roh["notizen"]
    assert TatortZustand.model_validate(roh).notizen == []
