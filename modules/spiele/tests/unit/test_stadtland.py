"""Stadt, Land, Fluss: abgeben, Nachfrist, werten, streichen."""

from __future__ import annotations

import datetime as dt
import random
from typing import Any

import pytest

from homepi_spiele.regeln import Regelverstoss
from homepi_spiele.regeln.stadtland import (
    STADTLAND,
    STADTLAND_TEAM,
    StadtZustand,
    normal,
    passt,
)

T0 = dt.datetime(2026, 12, 28, 20, 0, tzinfo=dt.UTC)


def zug(z: StadtZustand, sitz: int, sekunden: int = 0, spiel: Any = STADTLAND, **daten: Any):
    jetzt = (T0 + dt.timedelta(seconds=sekunden)).isoformat()
    return spiel.ziehen(z, sitz, {**daten, "jetzt": jetzt}, random.Random(1))


def test_vergleichen() -> None:
    assert normal("  Bad  Ems ") == "bad ems"
    assert passt("Ägypten", "A") and passt("österreich", "O") and not passt("", "A")


def test_abgeben_werten_punkte() -> None:
    z = STADTLAND.neu(1, random.Random(2))
    z.aktuell.buchstabe = "B"
    z = zug(z, 1, antworten=["Berlin", "Belgien", "Bode", "Bernd", "Bär", "Bäcker"], art="abgeben")
    # Abgegeben - die anderen haben die Nachfrist, die eigenen Wörter sind noch verborgen.
    assert z.aktuell.stopp_um == T0 + dt.timedelta(seconds=20)
    assert STADTLAND.sicht(z, 2).tabelle == [] and STADTLAND.sicht(z, 2).meine is None
    with pytest.raises(Regelverstoss, match="schon abgegeben"):
        zug(z, 1, art="abgeben", antworten=[""] * 6)
    z = zug(z, 2, 12, art="abgeben", antworten=["berlin", "Brasilien", "", "Anna", "Biber", ""])
    assert z.aktuell.phase == "werten"
    tabelle = STADTLAND.sicht(z, None).tabelle
    assert [c.punkte for c in tabelle[0]] == [5, 10, 20, 20, 10, 20]
    assert [c.punkte for c in tabelle[1]] == [5, 10, 0, 0, 10, 0]
    assert tabelle[1][3].falsch
    # Gestrichen zählt nicht - und der andere steht dann allein in der Spalte.
    z = zug(z, 2, art="streichen", platz=1, spalte=4)
    assert STADTLAND.sicht(z, None).tabelle[1][4].punkte == 20
    z = zug(z, 1, art="weiter", runde=1)
    assert z.runde == 2 and z.punkte == [75, 35] and z.aktuell.phase == "schreiben"
    # Zweimal gedrückt bleibt einmal.
    assert zug(z, 2, art="weiter", runde=1).runde == 2


def test_auswerten_ohne_den_letzten_erst_nach_der_frist() -> None:
    z = STADTLAND.neu(1, random.Random(2))
    z = zug(z, 1, art="abgeben", antworten=[""] * 6)
    with pytest.raises(Regelverstoss, match="läuft noch"):
        zug(z, 1, 25, art="werten")
    z = zug(z, 1, 30, art="werten")
    assert z.aktuell.phase == "werten"


def test_nach_fuenf_runden_und_im_team() -> None:
    z = STADTLAND_TEAM.neu(1, random.Random(2))
    assert len(z.aktuell.antworten) == 4
    z.runde, z.punkte = z.runden, [10, 20, 30, 0]
    z.aktuell.phase = "werten"
    z = zug(z, 3, spiel=STADTLAND_TEAM, art="weiter", runde=z.runden)
    erg = STADTLAND_TEAM.ergebnis(z)
    assert erg is not None and erg.gewinner == 1 and erg.grund == "40 zu 20 Punkte"
