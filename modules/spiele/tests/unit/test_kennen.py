"""Wer kennt wen besser: antworten, tippen, aufdecken, zählen."""

from __future__ import annotations

import random

import pytest

from homepi_spiele.regeln import Regelverstoss
from homepi_spiele.regeln.kennen import FRAGEN, KENNEN, RUNDEN, KennenZustand


def neu() -> KennenZustand:
    return KENNEN.neu(1, random.Random(5))


def antworte(z: KennenZustand, sitz: int, selbst: int, tipp: int) -> KennenZustand:
    zug = {"art": "antworten", "selbst": selbst, "tipp": tipp}
    return KENNEN.ziehen(z, sitz, zug, random.Random(1))


def weiter(z: KennenZustand, sitz: int = 1) -> KennenZustand:
    return KENNEN.ziehen(z, sitz, {"art": "weiter"}, random.Random(1))


def test_die_fragen_sind_brauchbar() -> None:
    assert len(FRAGEN) >= 3 * RUNDEN
    for frage, optionen in FRAGEN:
        assert frage.endswith("?")
        assert 2 <= len(optionen) <= 4
        assert len(set(optionen)) == len(optionen)


def test_eine_partie_zieht_verschiedene_fragen() -> None:
    z = neu()
    assert len(set(z.fragen)) == RUNDEN


def test_beide_antworten_dann_wird_aufgedeckt_und_gezaehlt() -> None:
    z = antworte(neu(), 1, 0, 1)
    assert z.phase == "fragen"
    sicht = KENNEN.sicht(z, 2)
    assert sicht.beantwortet == [True, False]
    assert sicht.antworten == [None, None]
    z = antworte(z, 2, 1, 0)
    assert z.phase == "aufgedeckt"
    assert z.punkte == [1, 1]
    sicht = KENNEN.sicht(z, None)
    assert sicht.antworten == [[0, 1], [1, 0]]


def test_wer_schon_geantwortet_hat_kann_nicht_noch_mal() -> None:
    z = antworte(neu(), 1, 0, 1)
    with pytest.raises(Regelverstoss, match="schon"):
        antworte(z, 1, 1, 1)


def test_eine_antwort_muss_es_geben() -> None:
    with pytest.raises(Regelverstoss, match="Antwort"):
        antworte(neu(), 1, 7, 0)


def test_nach_der_letzten_runde_gewinnt_wer_mehr_richtig_getippt_hat() -> None:
    z = neu()
    for runde in range(RUNDEN):
        z = antworte(z, 1, 0, 0)
        z = antworte(z, 2, 0, 1 if runde == 0 else 0)
        if runde < RUNDEN - 1:
            assert KENNEN.ergebnis(z) is None
            z = weiter(z, 2)
    ergebnis = KENNEN.ergebnis(z)
    assert ergebnis is not None
    assert ergebnis.gewinner == 1
    assert ergebnis.grund == f"{RUNDEN} zu {RUNDEN - 1} richtige Tipps"


# ------------------------------------------------------ Paar gegen Paar

from homepi_spiele.regeln.kennen import PAARE  # noqa: E402


def test_paar_gegen_paar_jeder_tippt_seinen_partner() -> None:
    z = PAARE.neu(1, random.Random(5))
    assert PAARE.modus == "teams"
    assert PAARE.am_zug(z) == {1, 2, 3, 4}
    # 1 und 3 sind ein Paar, 2 und 4 das andere.
    z = PAARE.ziehen(z, 1, {"art": "antworten", "selbst": 0, "tipp": 1}, random.Random(1))
    z = PAARE.ziehen(z, 3, {"art": "antworten", "selbst": 1, "tipp": 0}, random.Random(1))
    z = PAARE.ziehen(z, 2, {"art": "antworten", "selbst": 0, "tipp": 0}, random.Random(1))
    assert z.phase == "fragen" and PAARE.am_zug(z) == {4}
    assert PAARE.sicht(z, 1).antworten == [[0, 1], None, None, None]
    z = PAARE.ziehen(z, 4, {"art": "antworten", "selbst": 1, "tipp": 1}, random.Random(1))
    assert z.phase == "aufgedeckt"
    # 1 tippt 3 richtig, 3 tippt 1 richtig; 2 tippt 4 falsch, 4 tippt 2 falsch.
    assert z.punkte == [1, 0, 1, 0]
    assert PAARE.sicht(z, None).partner == [3, 4, 1, 2]


def test_paar_gegen_paar_gewinnt_das_paar_mit_mehr_treffern() -> None:
    z = PAARE.neu(1, random.Random(5))
    for runde in range(RUNDEN):
        for sitz in (1, 2, 3, 4):
            tipp = 0 if sitz in (1, 3) else 1
            z = PAARE.ziehen(
                z, sitz, {"art": "antworten", "selbst": 0, "tipp": tipp}, random.Random(1)
            )
        if runde < RUNDEN - 1:
            z = PAARE.ziehen(z, 2, {"art": "weiter"}, random.Random(1))
    ergebnis = PAARE.ergebnis(z)
    assert ergebnis is not None and ergebnis.gewinner == 1
    assert ergebnis.grund == "20 zu 0 richtige Tipps"
