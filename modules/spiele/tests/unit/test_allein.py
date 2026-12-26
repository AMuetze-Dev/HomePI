"""Allein-Fassungen der Rätsel: dasselbe Spiel, ein Handy, alle Hinweise."""

from __future__ import annotations

import random

import pytest

from homepi_spiele.regeln import Regelverstoss
from homepi_spiele.regeln.allein import (
    CODE_ALLEIN,
    KREUZWORT_ALLEIN,
    SUDOKU_ALLEIN,
    TATORT_ALLEIN,
    WORT_ALLEIN,
    AlleinZustand,
)
from homepi_spiele.regeln.codeknacker import CODE, CodeZustand
from homepi_spiele.regeln.kreuzwort import KREUZWORT, KreuzZustand, zellen
from homepi_spiele.regeln.sudoku import SUDOKU, SudokuZustand
from homepi_spiele.regeln.wettlauf import WortRennZustand

ALLE = (SUDOKU_ALLEIN, KREUZWORT_ALLEIN, TATORT_ALLEIN, WORT_ALLEIN, CODE_ALLEIN)


@pytest.mark.parametrize("spiel", ALLE, ids=lambda s: s.kennung)
def test_allein_spielt_nur_wer_gewaehlt_hat(spiel: object) -> None:
    z = spiel.neu(3, random.Random(1))  # type: ignore[attr-defined]
    assert spiel.modus == "einzel"  # type: ignore[attr-defined]
    assert spiel.am_zug(z) == frozenset({3})  # type: ignore[attr-defined]
    with pytest.raises(Regelverstoss, match="schaust zu"):
        spiel.ziehen(z, 1, {"art": "egal"}, random.Random(1))  # type: ignore[attr-defined]


@pytest.mark.parametrize("spiel", ALLE, ids=lambda s: s.kennung)
def test_die_sicht_ist_die_des_spiels_von_platz_eins(spiel: object) -> None:
    z = spiel.neu(2, random.Random(1))  # type: ignore[attr-defined]
    sicht = spiel.sicht(z, 2)  # type: ignore[attr-defined]
    assert sicht.spiel == "allein"
    assert sicht.innen["spiel"] == spiel.innen.sicht(spiel.innen.laden(z.innen), 1).spiel  # type: ignore[attr-defined]


def test_kreuzwort_allein_zeigt_jeden_hinweis() -> None:
    z = KREUZWORT_ALLEIN.neu(4, random.Random(2))
    hinweise = [w["hinweis"] for w in KREUZWORT_ALLEIN.sicht(z, 4).innen["woerter"]]
    assert hinweise and all(hinweise)


def test_kreuzwort_allein_ist_geschafft_wenn_alles_stimmt() -> None:
    z = KREUZWORT_ALLEIN.neu(1, random.Random(2))
    innen = KreuzZustand.model_validate(z.innen)
    for w in innen.woerter:
        for feld, zeichen in zip(zellen(w, innen.breite), w.wort, strict=True):
            innen.felder[feld] = zeichen
    z = z.model_copy(update={"innen": innen.model_dump(mode="json")})
    ergebnis = KREUZWORT_ALLEIN.ergebnis(z)
    assert ergebnis is not None and ergebnis.geschafft and ergebnis.gemeinsam


def test_aufgeben_loest_auf() -> None:
    z = SUDOKU_ALLEIN.aufloesen(SUDOKU_ALLEIN.neu(1, random.Random(2)))
    ergebnis = SUDOKU_ALLEIN.ergebnis(z)
    assert ergebnis is not None and not ergebnis.geschafft
    assert SudokuZustand.model_validate(z.innen).aufgedeckt
    assert SUDOKU_ALLEIN.am_zug(z) == frozenset()


def test_ein_zug_geht_an_das_spiel_dahinter() -> None:
    z = SUDOKU_ALLEIN.neu(2, random.Random(2))
    innen = SudokuZustand.model_validate(z.innen)
    feld = next(i for i, v in enumerate(innen.vorgabe) if v == 0)
    z = SUDOKU_ALLEIN.ziehen(
        z, 2, {"art": "eintragen", "feld": feld, "zahl": innen.loesung[feld]}, random.Random(1)
    )
    assert SudokuZustand.model_validate(z.innen).eintraege[feld] == innen.loesung[feld]
    assert SUDOKU.ergebnis(SudokuZustand.model_validate(z.innen)) is None


def test_wort_allein_erraten_und_verraten() -> None:
    z = WORT_ALLEIN.neu(1, random.Random(5))
    wort = WortRennZustand.model_validate(z.innen).wort
    assert WORT_ALLEIN.sicht(z, 1).innen["wort"] is None
    z = WORT_ALLEIN.ziehen(z, 1, {"art": "raten", "wort": wort}, random.Random(1))
    ergebnis = WORT_ALLEIN.ergebnis(z)
    assert ergebnis is not None and ergebnis.geschafft and "1 Versuch" in ergebnis.grund
    assert WORT_ALLEIN.sicht(z, 1).innen["wort"] == wort
    assert WORT_ALLEIN.tagesgebunden


def test_wort_allein_nach_sechs_falschen_ist_schluss() -> None:
    z = WORT_ALLEIN.neu(1, random.Random(5))
    wort = WortRennZustand.model_validate(z.innen).wort
    falsch = "KATZE" if wort != "KATZE" else "HONIG"
    for _ in range(6):
        z = WORT_ALLEIN.ziehen(z, 1, {"art": "raten", "wort": falsch}, random.Random(1))
    ergebnis = WORT_ALLEIN.ergebnis(z)
    assert ergebnis is not None and not ergebnis.geschafft and wort in ergebnis.grund
    assert WORT_ALLEIN.sicht(z, 1).innen["wort"] == wort


def test_code_allein_der_code_ist_schon_versteckt_und_wird_geknackt() -> None:
    z = CODE_ALLEIN.neu(1, random.Random(5))
    innen = CodeZustand.model_validate(z.innen)
    assert CODE.sicht(innen, 1).phase == "raten"
    geheim = innen.codes[1]
    assert geheim is not None
    assert CODE_ALLEIN.sicht(z, 1).innen["codes"][1] is None
    z = CODE_ALLEIN.ziehen(z, 1, {"art": "raten", "code": geheim}, random.Random(1))
    ergebnis = CODE_ALLEIN.ergebnis(z)
    assert ergebnis is not None and ergebnis.geschafft
    sicht = CODE_ALLEIN.sicht(z, 1).innen
    assert sicht["phase"] == "ende" and sicht["codes"][1] == geheim


def test_tatort_allein_laesst_sich_aufloesen() -> None:
    z = TATORT_ALLEIN.aufloesen(TATORT_ALLEIN.neu(1, random.Random(5)))
    assert TATORT_ALLEIN.ergebnis(z) is not None
    assert TATORT_ALLEIN.sicht(z, 1).innen["loesung"] is not None


def test_ein_alter_zustand_bleibt_ladbar() -> None:
    z = KREUZWORT_ALLEIN.neu(1, random.Random(2))
    assert KREUZWORT_ALLEIN.laden(z.model_dump(mode="json")) == z
    assert isinstance(z, AlleinZustand)
    assert KREUZWORT.laden(z.innen).woerter
