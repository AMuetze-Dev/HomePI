"""Allein spielen: Minenfeld und Patience."""

from __future__ import annotations

import random
from typing import Any

import pytest

from homepi_spiele.regeln import Regelverstoss
from homepi_spiele.regeln.einzel import (
    MINEN,
    MINENFELD,
    PATIENCE,
    MinenZustand,
    PatienceZustand,
    nachbarn,
)


def zug_m(z: MinenZustand, sitz: int, **daten: Any) -> MinenZustand:
    return MINENFELD.ziehen(z, sitz, daten, random.Random(2))


def zug_p(z: PatienceZustand, sitz: int, **daten: Any) -> PatienceZustand:
    return PATIENCE.ziehen(z, sitz, daten, random.Random(2))


def test_beide_sind_allein_spiele() -> None:
    assert MINENFELD.modus == "einzel" and PATIENCE.modus == "einzel"


# --------------------------------------------------------------- Minenfeld


def test_der_erste_klick_ist_immer_sicher() -> None:
    for saat in range(30):
        z = MINENFELD.neu(1, random.Random(saat))
        assert z.minen == []
        feld = saat % 81
        z = MINENFELD.ziehen(z, 1, {"art": "aufdecken", "feld": feld}, random.Random(saat))
        assert len(z.minen) == MINEN
        assert feld not in z.minen
        assert not set(nachbarn(feld)) & set(z.minen)
        assert MINENFELD.ergebnis(z) is None or MINENFELD.ergebnis(z).geschafft  # type: ignore[union-attr]


def test_null_deckt_die_nachbarn_auf() -> None:
    z = MINENFELD.neu(1, random.Random(1))
    z = zug_m(z, 1, art="aufdecken", feld=40)
    assert sum(z.offen) > 1


def test_fahne_setzen_wegnehmen_und_nicht_darauf_klicken() -> None:
    z = MINENFELD.neu(1, random.Random(1))
    z = zug_m(z, 1, art="aufdecken", feld=40)
    zu = z.offen.index(False)
    z = zug_m(z, 1, art="fahne", feld=zu)
    assert z.fahnen[zu]
    with pytest.raises(Regelverstoss, match="Fahne"):
        zug_m(z, 1, art="aufdecken", feld=zu)
    z = zug_m(z, 1, art="fahne", feld=zu)
    assert not z.fahnen[zu]
    offen = z.offen.index(True)
    with pytest.raises(Regelverstoss, match="offen"):
        zug_m(z, 1, art="fahne", feld=offen)
    with pytest.raises(Regelverstoss, match="offen"):
        zug_m(z, 1, art="aufdecken", feld=offen)


def test_mine_heisst_verloren_alles_frei_heisst_geschafft() -> None:
    z = MINENFELD.neu(1, random.Random(1))
    z = zug_m(z, 1, art="aufdecken", feld=40)
    mine = z.minen[0]
    verloren = zug_m(z, 1, art="aufdecken", feld=mine)
    ergebnis = MINENFELD.ergebnis(verloren)
    assert ergebnis is not None and not ergebnis.geschafft
    sicht = MINENFELD.sicht(verloren, 1)
    assert sicht.felder[mine] == "X"
    with pytest.raises(Regelverstoss, match="vorbei"):
        zug_m(verloren, 1, art="aufdecken", feld=0)
    for i in range(81):
        if i not in z.minen and not z.offen[i]:
            z = zug_m(z, 1, art="aufdecken", feld=i)
    ergebnis = MINENFELD.ergebnis(z)
    assert ergebnis is not None and ergebnis.geschafft


def test_minen_bleiben_verborgen_und_nur_der_spieler_spielt() -> None:
    z = MINENFELD.neu(2, random.Random(1))
    with pytest.raises(Regelverstoss, match="zu"):
        zug_m(z, 1, art="aufdecken", feld=0)
    z = zug_m(z, 2, art="aufdecken", feld=40)
    for sitz in (1, 2, None):
        assert "*" not in MINENFELD.sicht(z, sitz).felder
    for kaputt in ({"art": "aufdecken", "feld": 81}, {"art": "aufdecken"}, {"art": "sprengen"}):
        with pytest.raises(Regelverstoss):
            MINENFELD.ziehen(z, 2, kaputt, random.Random(1))


# ---------------------------------------------------------------- Patience


def test_patience_austeilen() -> None:
    z = PATIENCE.neu(1, random.Random(3))
    assert [len(r) for r in z.reihen] == [1, 2, 3, 4, 5, 6, 7]
    assert z.verdeckt == [0, 1, 2, 3, 4, 5, 6]
    assert len(z.stapel) == 52 - 28
    sicht = PATIENCE.sicht(z, 1)
    for reihe, verdeckt in zip(z.reihen, z.verdeckt, strict=True):
        for k in reihe[:verdeckt]:
            assert f'"{k}"' not in sicht.model_dump_json().replace(f'"{reihe[-1]}"', "")


def lage() -> PatienceZustand:
    z = PATIENCE.neu(1, random.Random(3))
    z.reihen = [["herz-K"], ["pik-D"], [], ["kreuz-5", "karo-4"], ["pik-3"], [], []]
    z.verdeckt = [0, 0, 0, 1, 0, 0, 0]
    z.ziele = {"herz": [], "karo": [], "pik": ["pik-A", "pik-2"], "kreuz": []}
    z.stapel = ["herz-2"]
    z.abfall = ["herz-A"]
    return z


def test_anlegen_abwechselnd_farbe_und_absteigend() -> None:
    z = lage()
    z = zug_p(z, 1, von="reihe-1", karte="pik-D", nach="reihe-0")
    assert z.reihen[0] == ["herz-K", "pik-D"] and z.reihen[1] == []
    with pytest.raises(Regelverstoss, match="passt"):
        zug_p(z, 1, von="reihe-4", karte="pik-3", nach="reihe-0")


def test_nur_koenige_auf_leere_reihen() -> None:
    z = lage()
    with pytest.raises(Regelverstoss, match="König"):
        zug_p(z, 1, von="reihe-4", karte="pik-3", nach="reihe-2")
    z = zug_p(z, 1, von="reihe-0", karte="herz-K", nach="reihe-2")
    assert z.reihen[2] == ["herz-K"]


def test_ablage_aufbauen_und_verdeckte_umdrehen() -> None:
    z = lage()
    z = zug_p(z, 1, von="abfall", karte="herz-A", nach="ziel")
    assert z.ziele["herz"] == ["herz-A"]
    z = zug_p(z, 1, von="reihe-4", karte="pik-3", nach="ziel")
    assert z.ziele["pik"][-1] == "pik-3"
    # karo-4 weg - kreuz-5 darunter war verdeckt und wird umgedreht
    z.ziele["karo"] = ["karo-A", "karo-2", "karo-3"]
    z = zug_p(z, 1, von="reihe-3", karte="karo-4", nach="ziel")
    assert z.verdeckt[3] == 0
    with pytest.raises(Regelverstoss, match="passt"):
        zug_p(z, 1, von="reihe-0", karte="herz-K", nach="ziel")


def test_verdeckte_und_fremde_karten_lassen_sich_nicht_bewegen() -> None:
    z = lage()
    with pytest.raises(Regelverstoss, match="verdeckt"):
        zug_p(z, 1, von="reihe-3", karte="kreuz-5", nach="reihe-0")
    with pytest.raises(Regelverstoss, match="liegt dort nicht"):
        zug_p(z, 1, von="reihe-4", karte="herz-K", nach="reihe-2")
    with pytest.raises(Regelverstoss):
        zug_p(z, 1, von="reihe-9", karte="herz-K", nach="reihe-2")
    with pytest.raises(Regelverstoss):
        zug_p(z, 1, von="reihe-0", karte="herz-K", nach="reihe-0")


def test_ziehen_und_neu_durchgehen() -> None:
    z = lage()
    z = zug_p(z, 1, art="ziehen")
    assert z.abfall == ["herz-A", "herz-2"] and z.stapel == []
    z = zug_p(z, 1, art="ziehen")
    assert z.stapel == ["herz-2", "herz-A"] and z.abfall == []
    z.stapel, z.abfall = [], []
    with pytest.raises(Regelverstoss, match="Nichts"):
        zug_p(z, 1, art="ziehen")


def test_alles_auf_den_zielen_ist_geschafft() -> None:
    z = lage()
    reihen = ("A", "2", "3", "4", "5", "6", "7", "8", "9", "10", "B", "D", "K")
    z.ziele = {f: [f"{f}-{r}" for r in reihen] for f in ("herz", "karo", "pik", "kreuz")}
    z.ziele["herz"].pop()
    z.reihen = [["herz-K"], [], [], [], [], [], []]
    z.verdeckt = [0] * 7
    z.stapel, z.abfall = [], []
    z = zug_p(z, 1, von="reihe-0", karte="herz-K", nach="ziel")
    ergebnis = PATIENCE.ergebnis(z)
    assert ergebnis is not None and ergebnis.geschafft


# ------------------------------------------------------ Patience zu zweit

from homepi_spiele.regeln.einzel import PATIENCE_ZUSAMMEN  # noqa: E402


def test_zu_zweit_wer_vom_stapel_zieht_gibt_ab() -> None:
    z = PATIENCE_ZUSAMMEN.neu(2, random.Random(3))
    assert PATIENCE_ZUSAMMEN.modus == "gemeinsam"
    assert PATIENCE_ZUSAMMEN.am_zug(z) == {2}
    with pytest.raises(Regelverstoss, match="nicht dran"):
        PATIENCE_ZUSAMMEN.ziehen(z, 1, {"art": "ziehen"}, random.Random(1))
    z = PATIENCE_ZUSAMMEN.ziehen(z, 2, {"art": "ziehen"}, random.Random(1))
    assert PATIENCE_ZUSAMMEN.am_zug(z) == {1}
    assert PATIENCE_ZUSAMMEN.sicht(z, 2).dran == 1
    # Anlegen gibt nicht ab - man legt, so viel man sieht.
    z.reihen[0] = ["herz-8"]
    z.reihen[1] = ["pik-7"]
    z.verdeckt[0] = z.verdeckt[1] = 0
    z = PATIENCE_ZUSAMMEN.ziehen(
        z,
        1,
        {"art": "bewegen", "von": "reihe-1", "karte": "pik-7", "nach": "reihe-0"},
        random.Random(1),
    )
    assert PATIENCE_ZUSAMMEN.am_zug(z) == {1}


def test_allein_bleibt_wie_es_war() -> None:
    z = PATIENCE.neu(1, random.Random(3))
    z = zug_p(z, 1, art="ziehen")
    assert PATIENCE.am_zug(z) == {1}
    assert PATIENCE.sicht(z, 1).dran is None
