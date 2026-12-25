"""Mühle: setzen, ziehen, springen, schlagen, verlieren."""

from __future__ import annotations

import random

import pytest

from homepi_spiele.regeln import Regelverstoss
from homepi_spiele.regeln.muehle import MUEHLE, MUEHLEN, NACHBARN, PUNKTE, MuehleZustand, punkt


def neu(beginner: int = 1) -> MuehleZustand:
    return MUEHLE.neu(beginner, random.Random(1))


def p(name: str) -> int:
    return punkt(name)


def tu(z: MuehleZustand, sitz: int, **zug: object) -> MuehleZustand:
    return MUEHLE.ziehen(z, sitz, zug, random.Random(1))


def setze(z: MuehleZustand, *namen: str) -> MuehleZustand:
    """Abwechselnd setzen, beginnend mit dem, der dran ist."""
    for name in namen:
        z = tu(z, z.dran, art="setzen", nach=p(name))
    return z


def gesetzt(dran: int = 1, **steine: list[str]) -> MuehleZustand:
    """Alle Steine gesetzt; auf dem Brett nur die genannten: eins=["a1"]."""
    z = neu(dran)
    z.zu_setzen = [0, 0]
    for sitz, name in ((1, "eins"), (2, "zwei")):
        for feld in steine.get(name, []):
            z.steine[p(feld)] = sitz
    return z


def test_das_brett_hat_24_punkte_und_16_muehlen() -> None:
    assert len(PUNKTE) == 24
    assert len(MUEHLEN) == 16
    assert sorted(NACHBARN[p("d7")]) == sorted([p("a7"), p("g7"), p("d6")])
    assert sorted(NACHBARN[p("d6")]) == sorted([p("d7"), p("b6"), p("f6"), p("d5")])
    assert sorted(NACHBARN[p("a1")]) == sorted([p("a4"), p("d1")])


def test_erst_setzt_jeder_neun_steine() -> None:
    z = neu()
    assert z.zu_setzen == [9, 9]
    z = setze(z, "a7")
    assert z.steine[p("a7")] == 1
    assert z.zu_setzen == [8, 9]
    assert MUEHLE.am_zug(z) == frozenset({2})
    with pytest.raises(Regelverstoss, match="besetzt"):
        tu(z, 2, art="setzen", nach=p("a7"))
    with pytest.raises(Regelverstoss, match="setzen"):
        tu(z, 2, art="ziehen", von=p("a7"), nach=p("d7"))


def test_eine_muehle_beim_setzen_erlaubt_einen_stein_zu_nehmen() -> None:
    z = setze(neu(), "a7", "a1", "d7", "g1")
    z = tu(z, 1, art="setzen", nach=p("g7"))
    assert z.muss_schlagen
    assert MUEHLE.am_zug(z) == frozenset({1})
    sicht = MUEHLE.sicht(z, 1)
    assert sicht.aktion == "schlagen"
    assert sorted(sicht.ziele) == sorted([p("a1"), p("g1")])
    with pytest.raises(Regelverstoss, match="nehmen"):
        tu(z, 1, art="setzen", nach=p("d6"))
    z = tu(z, 1, art="schlagen", feld=p("a1"))
    assert z.steine[p("a1")] == 0
    assert not z.muss_schlagen
    assert z.geschlagen == p("a1")
    assert MUEHLE.am_zug(z) == frozenset({2})


def test_steine_in_einer_muehle_sind_geschuetzt_solange_es_andere_gibt() -> None:
    z = gesetzt(eins=["a7", "d7", "g4"], zwei=["a1", "d1", "g1", "b4"])
    z = tu(z, 1, art="ziehen", von=p("g4"), nach=p("g7"))
    assert z.muss_schlagen
    assert z.muehle == sorted([p("a7"), p("d7"), p("g7")])
    with pytest.raises(Regelverstoss, match="Mühle"):
        tu(z, 1, art="schlagen", feld=p("d1"))
    z = tu(z, 1, art="schlagen", feld=p("b4"))
    assert z.steine[p("b4")] == 0


def test_stehen_alle_in_einer_muehle_darf_jeder_genommen_werden() -> None:
    z = gesetzt(eins=["a7", "d7", "g4", "b4"], zwei=["a1", "d1", "g1"])
    z = tu(z, 1, art="ziehen", von=p("g4"), nach=p("g7"))
    z = tu(z, 1, art="schlagen", feld=p("d1"))
    assert z.steine[p("d1")] == 0


def test_gezogen_wird_nur_auf_einen_freien_nachbarpunkt() -> None:
    z = gesetzt(eins=["a7", "d6", "b4", "f4"], zwei=["d7", "a1", "g1", "d2"])
    with pytest.raises(Regelverstoss, match="nicht erlaubt"):
        tu(z, 1, art="ziehen", von=p("a7"), nach=p("g7"))
    with pytest.raises(Regelverstoss, match="nicht erlaubt"):
        tu(z, 1, art="ziehen", von=p("a7"), nach=p("d7"))
    with pytest.raises(Regelverstoss, match="nicht dein"):
        tu(z, 1, art="ziehen", von=p("d7"), nach=p("g7"))
    z = tu(z, 1, art="ziehen", von=p("a7"), nach=p("a4"))
    assert z.steine[p("a4")] == 1
    assert z.letzter == [p("a7"), p("a4")]


def test_mit_drei_steinen_darf_man_springen() -> None:
    z = gesetzt(eins=["a7", "d6", "b4"], zwei=["d7", "a1", "g1", "d2"])
    sicht = MUEHLE.sicht(z, 1)
    assert sicht.springen[0] is True
    z = tu(z, 1, art="ziehen", von=p("a7"), nach=p("e3"))
    assert z.steine[p("e3")] == 1


def test_wer_nur_noch_zwei_steine_hat_verliert() -> None:
    z = gesetzt(eins=["a7", "d7", "g4"], zwei=["a1", "g1", "f4"])
    z = tu(z, 1, art="ziehen", von=p("g4"), nach=p("g7"))
    assert MUEHLE.ergebnis(z) is None
    z = tu(z, 1, art="schlagen", feld=p("f4"))
    ergebnis = MUEHLE.ergebnis(z)
    assert ergebnis is not None
    assert ergebnis.gewinner == 1
    assert ergebnis.grund == "Nur noch zwei Steine"
    assert MUEHLE.am_zug(z) == frozenset()


def test_wer_nicht_mehr_ziehen_kann_verliert() -> None:
    # Die vier Ecken aussen gehoeren 2, jeder Nachbar ist besetzt.
    z = gesetzt(dran=2, zwei=["a7", "g7", "a1", "g1"], eins=["d7", "a4", "d1", "g4"])
    ergebnis = MUEHLE.ergebnis(z)
    assert ergebnis is not None
    assert ergebnis.gewinner == 1
    assert ergebnis.grund == "Kein Zug mehr möglich"


def test_ohne_muehle_endet_es_irgendwann_unentschieden() -> None:
    z = gesetzt(eins=["a7", "d6", "b4", "f4"], zwei=["g1", "d2", "b2", "f2"])
    hin = [("a7", "a4"), ("g1", "g4")]
    zurueck = [("a4", "a7"), ("g4", "g1")]
    zuege = 0
    while MUEHLE.ergebnis(z) is None:
        for von, nach in hin if zuege % 4 < 2 else zurueck:
            z = tu(z, z.dran, art="ziehen", von=p(von), nach=p(nach))
            zuege += 1
        assert zuege < 200
    ergebnis = MUEHLE.ergebnis(z)
    assert ergebnis is not None
    assert ergebnis.gewinner is None


def test_die_sicht_nennt_die_moeglichkeiten_nur_dem_der_dran_ist() -> None:
    z = setze(neu(), "a7")
    eins = MUEHLE.sicht(z, 1)
    zwei = MUEHLE.sicht(z, 2)
    tafel = MUEHLE.sicht(z, None)
    assert eins.aktion is None and eins.ziele == []
    assert tafel.aktion is None
    assert zwei.aktion == "setzen"
    assert len(zwei.ziele) == 23
    assert zwei.zu_setzen == [8, 9]
    assert len(tafel.orte) == 24
    assert tafel.namen[p("d7")] == "d7"
    z = gesetzt(eins=["a7", "d6", "b4", "f4"], zwei=["d7", "a1", "g1", "d2"])
    sicht = MUEHLE.sicht(z, 1)
    assert sicht.aktion == "ziehen"
    zuege = {zug.von: zug.nach for zug in sicht.zuege}
    assert zuege[p("a7")] == [p("a4")]
