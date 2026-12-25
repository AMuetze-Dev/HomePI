"""Go 9 x 9: setzen, schlagen, Selbstmord, Ko, passen, zählen."""

from __future__ import annotations

import random

import pytest

from homepi_spiele.regeln import Regelverstoss
from homepi_spiele.regeln.go import GO, GROESSE, KOMI, GoZustand, wertung


def neu(beginner: int = 1) -> GoZustand:
    return GO.neu(beginner, random.Random(1))


def f(x: int, y: int) -> int:
    return y * GROESSE + x


def setz(z: GoZustand, sitz: int, x: int, y: int) -> GoZustand:
    return GO.ziehen(z, sitz, {"art": "setzen", "feld": f(x, y)}, random.Random(1))


def passe(z: GoZustand, sitz: int) -> GoZustand:
    return GO.ziehen(z, sitz, {"art": "passen"}, random.Random(1))


def brett(zeilen: str) -> list[int]:
    """``x`` ist Platz 1, ``o`` Platz 2, ``.`` frei - Zeile für Zeile."""
    werte = {"x": 1, "o": 2, ".": 0}
    felder = [werte[c] for c in zeilen if c in werte]
    return felder + [0] * (GROESSE * GROESSE - len(felder))


def test_ein_stein_ohne_freiheit_wird_geschlagen() -> None:
    z = neu()
    z.brett = brett("""
        .x.......
        xox......
    """)
    z = setz(z, 1, 1, 2)
    assert z.brett[f(1, 1)] == 0
    assert z.gefangen == [1, 0]


def test_selbstmord_ist_verboten_ausser_er_schlaegt() -> None:
    z = neu(2)
    z.brett = brett("""
        .x.......
        x........
    """)
    with pytest.raises(Regelverstoss, match="keine Freiheit"):
        setz(z, 2, 0, 0)


def test_ko_darf_nicht_sofort_zurueckgeschlagen_werden() -> None:
    z = neu()
    z.brett = brett("""
        .xo......
        xo.o.....
        .xo......
    """)
    z = setz(z, 1, 2, 1)  # schlaegt o auf (1, 1)
    assert z.brett[f(1, 1)] == 0
    with pytest.raises(Regelverstoss, match="Ko"):
        setz(z, 2, 1, 1)
    z = setz(z, 2, 8, 8)
    z = setz(z, 1, 8, 7)
    z = setz(z, 2, 1, 1)  # jetzt geht es
    assert z.brett[f(2, 1)] == 0


def test_zweimal_passen_beendet_und_gezaehlt_wird_flaeche() -> None:
    z = neu()
    z.brett = brett("""
        ....xo...
        ....xo...
        ....xo...
        ....xo...
        ....xo...
        ....xo...
        ....xo...
        ....xo...
        ....xo...
    """)
    gebiet, punkte = wertung(z.brett)
    assert punkte == [45, 36]
    assert gebiet[f(0, 0)] == 1
    assert gebiet[f(8, 0)] == 2
    z = passe(z, 1)
    assert GO.ergebnis(z) is None
    z = passe(z, 2)
    ergebnis = GO.ergebnis(z)
    assert ergebnis is not None
    assert ergebnis.gewinner == 1
    assert ergebnis.grund == f"45 zu {str(36 + KOMI).replace('.', ',')}"


def test_ein_zug_zwischen_zwei_passen_setzt_zurueck() -> None:
    z = passe(neu(), 1)
    z = setz(z, 2, 4, 4)
    z = passe(z, 1)
    assert GO.ergebnis(z) is None
