"""Begriffe und Zeichnen: einer erklärt (oder malt), sein Partner rät -
gegen die Uhr, und die Uhr kommt vom Server."""

from __future__ import annotations

import datetime as dt
import random
from typing import Any

import pytest

from homepi_spiele.regeln import Regelverstoss
from homepi_spiele.regeln.party import (
    BEGRIFFE,
    BEGRIFFE_ZU_ZWEIT,
    MALBAR,
    WOERTER,
    ZEICHNEN,
    ZEICHNEN_ZU_ZWEIT,
    RateZustand,
)

T0 = dt.datetime(2026, 12, 26, 20, 0, tzinfo=dt.UTC)


def zug(spiel: Any, z: RateZustand, sitz: int, sek: float = 0, **daten: Any) -> RateZustand:
    daten["jetzt"] = (T0 + dt.timedelta(seconds=sek)).isoformat()
    return spiel.ziehen(z, sitz, daten, random.Random(1))


def test_wortlisten() -> None:
    assert len(WOERTER) >= 150 and len(set(WOERTER)) == len(WOERTER)
    assert len(MALBAR) >= 100 and len(set(MALBAR)) == len(MALBAR)
    assert BEGRIFFE.zeitgebunden and ZEICHNEN.zeitgebunden


def test_wer_erklaert_und_wer_das_wort_sieht() -> None:
    z = BEGRIFFE.neu(2, random.Random(1))
    assert BEGRIFFE.modus == "teams" and BEGRIFFE_ZU_ZWEIT.modus == "gemeinsam"
    assert z.erklaerer == 2 and z.phase == "bereit"
    assert BEGRIFFE.am_zug(z) == {2}
    with pytest.raises(Regelverstoss, match="erklärt"):
        zug(BEGRIFFE, z, 4, art="start")
    z = zug(BEGRIFFE, z, 2, art="start")
    assert z.phase == "laeuft" and z.frist == T0 + dt.timedelta(seconds=BEGRIFFE.sekunden)
    wort = z.begriffe[z.pos]
    assert BEGRIFFE.sicht(z, 2).begriff == wort
    assert BEGRIFFE.sicht(z, 2).rolle == "erklaeren"
    # Der Partner rät - er sieht das Wort nicht, das andere Team schon.
    assert BEGRIFFE.sicht(z, 4).begriff is None and BEGRIFFE.sicht(z, 4).rolle == "raten"
    assert BEGRIFFE.sicht(z, 1).begriff == wort and BEGRIFFE.sicht(z, 1).rolle == "zuschauen"
    assert BEGRIFFE.sicht(z, None).begriff is None


def test_richtig_zaehlt_ueberspringen_nicht() -> None:
    z = zug(BEGRIFFE, BEGRIFFE.neu(1, random.Random(1)), 1, art="start")
    erstes, zweites = z.begriffe[z.pos], z.begriffe[z.pos + 1]
    z = zug(BEGRIFFE, z, 1, 5, art="richtig")
    z = zug(BEGRIFFE, z, 1, 9, art="passe")
    assert z.punkte == [1, 0]
    assert z.diese_runde == [(erstes, True), (zweites, False)]
    with pytest.raises(Regelverstoss, match="läuft noch"):
        zug(BEGRIFFE, z, 3, 30, art="zeit")


def test_nach_ablauf_ist_der_naechste_dran() -> None:
    z = zug(BEGRIFFE, BEGRIFFE.neu(1, random.Random(1)), 1, art="start")
    z = zug(BEGRIFFE, z, 1, 5, art="richtig")
    # Zu spät: Der Tipp zählt nicht mehr, die Runde ist vorbei.
    z = zug(BEGRIFFE, z, 1, BEGRIFFE.sekunden + 1, art="richtig")
    assert z.punkte == [1, 0]
    assert z.phase == "bereit" and z.erklaerer == 2 and z.runde == 1
    assert z.zuletzt[0][1] is True and z.zuletzt[-1][1] is False


def test_nach_allen_runden_gewinnt_das_bessere_team() -> None:
    z = BEGRIFFE.neu(1, random.Random(1))
    for runde in range(BEGRIFFE.runden):
        erklaerer = z.erklaerer
        z = zug(BEGRIFFE, z, erklaerer, runde * 100, art="start")
        if erklaerer in (1, 3):
            z = zug(BEGRIFFE, z, erklaerer, runde * 100 + 1, art="richtig")
        z = zug(BEGRIFFE, z, 2, runde * 100 + 99, art="zeit")
    ergebnis = BEGRIFFE.ergebnis(z)
    assert ergebnis is not None and ergebnis.gewinner == 1
    assert BEGRIFFE.am_zug(z) == frozenset()


def test_zu_zweit_zaehlt_gemeinsam() -> None:
    z = BEGRIFFE_ZU_ZWEIT.neu(1, random.Random(1))
    for runde in range(BEGRIFFE_ZU_ZWEIT.runden):
        e = z.erklaerer
        z = zug(BEGRIFFE_ZU_ZWEIT, z, e, runde * 100, art="start")
        z = zug(BEGRIFFE_ZU_ZWEIT, z, e, runde * 100 + 1, art="richtig")
        z = zug(BEGRIFFE_ZU_ZWEIT, z, 3 - e, runde * 100 + 99, art="zeit")
    ergebnis = BEGRIFFE_ZU_ZWEIT.ergebnis(z)
    assert ergebnis is not None and ergebnis.geschafft
    assert ergebnis.grund == f"{BEGRIFFE_ZU_ZWEIT.runden} Begriffe erraten"


def test_zeichnen_striche_nur_vom_maler() -> None:
    z = zug(ZEICHNEN, ZEICHNEN.neu(1, random.Random(1)), 1, art="start")
    z = zug(ZEICHNEN, z, 1, 2, art="strich", punkte=[[0, 0], [500, 500], [1000, 1000]])
    assert z.striche == [[(0, 0), (500, 500), (1000, 1000)]]
    assert ZEICHNEN.sicht(z, None).striche == z.striche
    with pytest.raises(Regelverstoss, match="malt"):
        zug(ZEICHNEN, z, 3, 3, art="strich", punkte=[[1, 1], [2, 2]])
    with pytest.raises(Regelverstoss):
        zug(ZEICHNEN, z, 1, 3, art="strich", punkte=[[1, 1], [2000, 2]])
    z = zug(ZEICHNEN, z, 1, 4, art="richtig")
    # Neues Wort, neues Blatt.
    assert z.striche == []
    z = zug(ZEICHNEN, z, 1, 5, art="strich", punkte=[[1, 1], [2, 2]])
    z = zug(ZEICHNEN, z, 1, 6, art="loeschen")
    assert z.striche == []
    assert ZEICHNEN_ZU_ZWEIT.modus == "gemeinsam"
    with pytest.raises(Regelverstoss):
        zug(BEGRIFFE, BEGRIFFE.neu(1, random.Random(1)), 1, art="strich", punkte=[[1, 1], [2, 2]])
