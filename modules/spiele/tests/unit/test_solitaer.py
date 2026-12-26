"""Pyramide und Freie Zellen - zwei Patiencen für einen."""

from __future__ import annotations

import random
from typing import Any

import pytest

from homepi_spiele.regeln import Regelverstoss
from homepi_spiele.regeln.solitaer import (
    FREIE_ZELLEN,
    PYRAMIDE,
    PyramidenZustand,
    ZellenZustand,
    frei,
)


def zug_py(z: PyramidenZustand, **daten: Any) -> PyramidenZustand:
    return PYRAMIDE.ziehen(z, 1, daten, random.Random(1))


def zug_fz(z: ZellenZustand, **daten: Any) -> ZellenZustand:
    return FREIE_ZELLEN.ziehen(z, 1, daten, random.Random(1))


# ---------------------------------------------------------------- Pyramide


def test_pyramide_austeilen() -> None:
    z = PYRAMIDE.neu(1, random.Random(4))
    assert PYRAMIDE.modus == "einzel"
    assert len(z.pyramide) == 28 and len(z.stapel) == 24
    assert len(set(z.pyramide) | set(z.stapel)) == 52
    # Frei ist nur die unterste Reihe.
    assert [i for i in range(28) if frei(z.pyramide, i)] == list(range(21, 28))


def lage(pyramide: dict[int, str], stapel: list[str] | None = None) -> PyramidenZustand:
    z = PYRAMIDE.neu(1, random.Random(4))
    z.pyramide = [pyramide.get(i) for i in range(28)]
    z.stapel = stapel or []
    z.abfall = []
    return z


def test_paare_zu_dreizehn_und_koenige_allein() -> None:
    z = lage({0: "herz-K", 1: "pik-6", 2: "karo-7", 21: "kreuz-D"})
    # 1 und 2 decken 0 zu - erst wenn beide weg sind, ist der König frei.
    with pytest.raises(Regelverstoss, match="verdeckt"):
        zug_py(z, art="paar", karten=["herz-K"])
    z = zug_py(z, art="paar", karten=["pik-6", "karo-7"])
    assert z.pyramide[1] is None and z.pyramide[2] is None
    z = zug_py(z, art="paar", karten=["herz-K"])
    with pytest.raises(Regelverstoss, match="13"):
        zug_py(z, art="paar", karten=["kreuz-D"])
    assert PYRAMIDE.ergebnis(z) is None


def test_abfall_zaehlt_mit_und_leere_pyramide_ist_geschafft() -> None:
    z = lage({0: "herz-6"}, stapel=["pik-7"])
    z = zug_py(z, art="ziehen")
    assert z.abfall == ["pik-7"]
    z = zug_py(z, art="paar", karten=["herz-6", "pik-7"])
    ergebnis = PYRAMIDE.ergebnis(z)
    assert ergebnis is not None and ergebnis.geschafft


def test_stapel_zweimal_dann_ist_schluss() -> None:
    z = lage({0: "herz-6", 1: "pik-2", 2: "karo-2"}, stapel=["kreuz-3"])
    z = zug_py(z, art="ziehen")
    z = zug_py(z, art="ziehen")  # umdrehen
    assert z.stapel == ["kreuz-3"] and z.durchgang == 2
    z = zug_py(z, art="ziehen")
    # Kein Stapel, kein Paar: Die Partie endet von selbst.
    with pytest.raises(Regelverstoss, match="vorbei"):
        zug_py(z, art="ziehen")
    ergebnis = PYRAMIDE.ergebnis(z)
    assert ergebnis is not None and not ergebnis.geschafft
    assert ergebnis.grund == "Kein Paar mehr - 3 Karten in der Pyramide"


# ------------------------------------------------------------ Freie Zellen


def test_freie_zellen_austeilen() -> None:
    z = FREIE_ZELLEN.neu(1, random.Random(4))
    assert FREIE_ZELLEN.modus == "einzel"
    assert [len(s) for s in z.spalten] == [7, 7, 7, 7, 6, 6, 6, 6]
    assert z.zellen == [None] * 4


def leer_fz() -> ZellenZustand:
    z = FREIE_ZELLEN.neu(1, random.Random(4))
    z.spalten = [[] for _ in range(8)]
    return z


def test_eine_karte_in_die_zelle_und_aufs_ziel() -> None:
    z = leer_fz()
    z.spalten[0] = ["herz-A", "pik-5"]
    z = zug_fz(z, art="bewegen", von="spalte-0", karte="pik-5", nach="zelle")
    assert z.zellen[0] == "pik-5"
    z = zug_fz(z, art="bewegen", von="spalte-0", karte="herz-A", nach="ziel")
    assert z.ziele["herz"] == ["herz-A"]
    with pytest.raises(Regelverstoss, match="kleinere"):
        zug_fz(z, art="bewegen", von="zelle-0", karte="pik-5", nach="ziel")


def test_anlegen_absteigend_und_farbe_wechseln() -> None:
    z = leer_fz()
    z.spalten[0] = ["herz-8"]
    z.spalten[1] = ["pik-7"]
    z.spalten[2] = ["karo-7"]
    with pytest.raises(Regelverstoss, match="anderen Farbe"):
        zug_fz(z, art="bewegen", von="spalte-2", karte="karo-7", nach="spalte-0")
    z = zug_fz(z, art="bewegen", von="spalte-1", karte="pik-7", nach="spalte-0")
    assert z.spalten[0] == ["herz-8", "pik-7"]


def test_reihen_wandern_nur_so_weit_wie_platz_ist() -> None:
    z = leer_fz()
    z.spalten[0] = ["herz-9", "pik-8", "herz-7", "pik-6"]
    z.spalten[1] = ["kreuz-10"]
    for i in range(2, 8):
        z.spalten[i] = ["karo-2"] if i % 2 else ["kreuz-2"]
    z.zellen = ["herz-2", "pik-2", "karo-3", None]
    # Eine freie Zelle, keine leere Spalte: zwei Karten.
    with pytest.raises(Regelverstoss, match="höchstens 2"):
        zug_fz(z, art="bewegen", von="spalte-0", karte="herz-9", nach="spalte-1")
    z.zellen = [None] * 4
    z = zug_fz(z, art="bewegen", von="spalte-0", karte="herz-9", nach="spalte-1")
    assert z.spalten[1] == ["kreuz-10", "herz-9", "pik-8", "herz-7", "pik-6"]


def test_nur_eine_folge_darf_wandern() -> None:
    z = leer_fz()
    z.spalten[0] = ["herz-9", "herz-8"]
    z.spalten[1] = ["pik-10"]
    with pytest.raises(Regelverstoss, match="Folge"):
        zug_fz(z, art="bewegen", von="spalte-0", karte="herz-9", nach="spalte-1")


def test_alles_auf_den_zielen_ist_geschafft() -> None:
    z = leer_fz()
    for f in ("herz", "karo", "pik", "kreuz"):
        z.ziele[f] = [
            f"{f}-{r}" for r in ("A", "2", "3", "4", "5", "6", "7", "8", "9", "10", "B", "D")
        ]
    z.spalten[0] = ["herz-K", "karo-K", "pik-K"]
    z.zellen[0] = "kreuz-K"
    for karte in ("pik-K", "karo-K", "herz-K"):
        z = zug_fz(z, art="bewegen", von="spalte-0", karte=karte, nach="ziel")
    z = zug_fz(z, art="bewegen", von="zelle-0", karte="kreuz-K", nach="ziel")
    ergebnis = FREIE_ZELLEN.ergebnis(z)
    assert ergebnis is not None and ergebnis.geschafft
