"""Jede ausgeteilte Patience geht auf.

Pyramide und Patience teilen nur Blätter aus, für die ein
Löser einen Weg gefunden hat. Der Beweis hier ist kein Vertrauen in den
Löser: Sein Weg wird Zug für Zug durch die echten Regeln gespielt - und
muss mit „geschafft" enden.
"""

from __future__ import annotations

import random
from typing import Any

import pytest

from homepi_spiele.regeln import Spiel
from homepi_spiele.regeln.einzel import PATIENCE, PATIENCE_ZUSAMMEN, PatienceZustand
from homepi_spiele.regeln.machbar import (
    Talonzug,
    patience_weg,
    pyramide_unmoeglich,
    pyramiden_weg,
)
from homepi_spiele.regeln.solitaer import PYRAMIDE, _blatt

SAATEN = range(12)


def durchspielen(spiel: Spiel[Any], zustand: Any, zuege: list[dict[str, Any]]) -> Any:
    for zug in zuege:
        sitz = getattr(zustand, "dran", None) or zustand.spieler
        zustand = spiel.ziehen(zustand, sitz, zug, random.Random(0))
    return zustand


# ---------------------------------------------------------------- Pyramide


@pytest.mark.parametrize("saat", SAATEN)
def test_jede_ausgeteilte_pyramide_geht_auf(saat: int) -> None:
    z = PYRAMIDE.neu(1, random.Random(saat))
    weg = pyramiden_weg(z.pyramide, z.stapel)
    assert weg is not None
    ende = durchspielen(PYRAMIDE, z, weg)
    ergebnis = PYRAMIDE.ergebnis(ende)
    assert ergebnis is not None and ergebnis.geschafft


FARBEN = ("kreuz", "pik", "herz", "karo")
RAENGE = ("A", "2", "3", "4", "5", "6", "7", "8", "9", "10", "B", "D", "K")


def pyramide_mit(plaetze: dict[int, str]) -> tuple[list[str | None], list[str]]:
    """Ein Blatt, in dem die genannten Karten auf den genannten Plätzen liegen."""
    rest = [f"{f}-{r}" for f in FARBEN for r in RAENGE if f"{f}-{r}" not in plaetze.values()]
    pyramide: list[str | None] = [plaetze.get(i) or rest.pop() for i in range(28)]
    return pyramide, rest


def test_ein_bube_ueber_allen_zweien_geht_nie_auf() -> None:
    """Der Fall vom Abend: Der Bube liegt auf allen vier Zweien. Er braucht
    eine Zwei, und keine Zwei wird frei, solange er liegt."""
    pyramide, stapel = pyramide_mit(
        {0: "kreuz-2", 1: "pik-2", 2: "herz-2", 4: "karo-2", 7: "kreuz-B"}
    )
    assert pyramide_unmoeglich(pyramide)
    assert pyramiden_weg(pyramide, stapel) is None


def test_ein_bube_unter_allen_zweien_geht_nie_auf() -> None:
    """Andersherum genauso: An der Spitze wird der Bube erst frei, wenn alle
    Zweien schon weg sind."""
    pyramide, stapel = pyramide_mit(
        {0: "kreuz-B", 21: "kreuz-2", 22: "pik-2", 26: "herz-2", 27: "karo-2"}
    )
    assert pyramide_unmoeglich(pyramide)
    assert pyramiden_weg(pyramide, stapel) is None


def test_liegt_eine_zwei_im_stapel_ist_der_bube_kein_hindernis() -> None:
    pyramide, stapel = pyramide_mit({0: "kreuz-2", 1: "pik-2", 2: "herz-2", 7: "kreuz-B"})
    if "karo-2" in pyramide:
        pyramide[pyramide.index("karo-2")], stapel[0] = stapel[0], "karo-2"
    assert not pyramide_unmoeglich(pyramide)


def test_die_pyramide_mischt_neu_bis_sie_aufgeht() -> None:
    neu_gemischt = 0
    for saat in range(10):
        z = PYRAMIDE.neu(1, random.Random(saat))
        erstes = _blatt(random.Random(saat))
        neu_gemischt += z.pyramide != erstes[:28]
        assert sorted([*(k for k in z.pyramide if k), *z.stapel]) == sorted(erstes)
    # Die meisten Blätter gehen nicht auf - also wird fast immer neu gemischt.
    assert neu_gemischt >= 5


# ----------------------------------------------------------------- Patience


def patience_zuege(z: PatienceZustand, weg: list[Talonzug | dict[str, Any]]) -> Any:
    """Spielt den Weg; eine Karte vom Talon wird gezogen, bis sie oben liegt."""
    spiel = PATIENCE_ZUSAMMEN if z.dran is not None else PATIENCE
    for schritt in weg:
        if isinstance(schritt, Talonzug):
            for _ in range(200):
                if z.abfall and z.abfall[-1] == schritt.karte:
                    break
                z = durchspielen(spiel, z, [{"art": "ziehen"}])
            else:
                pytest.fail(f"{schritt.karte} kommt nie nach oben")
            zug = {"art": "bewegen", "von": "abfall", "karte": schritt.karte, "nach": schritt.nach}
        else:
            zug = schritt
        z = durchspielen(spiel, z, [zug])
    return z


@pytest.mark.parametrize("saat", SAATEN)
@pytest.mark.parametrize("spiel", [PATIENCE, PATIENCE_ZUSAMMEN], ids=["allein", "zusammen"])
def test_jede_ausgeteilte_patience_geht_auf(saat: int, spiel: Any) -> None:
    z = spiel.neu(1, random.Random(saat))
    weg = patience_weg(z.reihen, z.verdeckt, z.stapel)
    assert weg is not None
    ende = patience_zuege(z, weg)
    ergebnis = spiel.ergebnis(ende)
    assert ergebnis is not None and ergebnis.geschafft


def test_die_patience_mischt_neu_bis_sie_aufgeht() -> None:
    neu_gemischt = 0
    for saat in range(20):
        z = PATIENCE.neu(1, random.Random(saat))
        erstes = random.Random(saat)
        karten = [f"{f}-{r}" for f in FARBEN for r in RAENGE]
        erstes.shuffle(karten)
        neu_gemischt += z.reihen[0] != [karten[-1]]
    assert neu_gemischt >= 1
