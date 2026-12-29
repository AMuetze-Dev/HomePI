"""Wie schwer: Wer ein Rätsel wählt, das der Computer legt, sagt auch, wie
schwer es sein soll - leicht, mittel oder schwer.

Nur wo der Computer die Schwierigkeit wirklich in der Hand hat: bei Sudoku,
Nonogramm, Minenfeld, Memory, Schiebepuzzle und Codeknacker. Ein Spiel des
Tages bleibt für alle gleich, Poker oder Kniffel kennen keine Stufen.
"""

from __future__ import annotations

import random
from typing import Any

import pytest

from homepi_spiele import dienst
from homepi_spiele.regeln import STUFEN, Regelverstoss

MIT_STUFEN = {
    "sudoku",
    "sudokuallein",
    "sudokurennen",
    "nonogramm",
    "nonogrammzusammen",
    "minenfeld",
    "memory",
    "memoryallein",
    "schiebepuzzle",
    "code",
    "codeallein",
}


def neu(kennung: str, stufe: Any = None) -> dienst.Partie:
    return dienst.neue_partie(kennung, None, besetzt={1, 2}, zufall=random.Random(3), stufe=stufe)


def zustand(partie: dienst.Partie) -> dict[str, Any]:
    z = partie.zustand
    return z["innen"] if "innen" in z and partie.spiel.endswith("allein") else z


def sicht(partie: dienst.Partie, sitz: int = 1) -> dict[str, Any]:
    return dienst.sicht(partie, sitz).model_dump(mode="json")


def test_genau_diese_spiele_kennen_stufen() -> None:
    assert {k for k, s in dienst.SPIELE.items() if s.stufen} == MIT_STUFEN


@pytest.mark.parametrize("kennung", sorted(MIT_STUFEN))
def test_jede_stufe_ist_in_einem_satz_beschrieben(kennung: str) -> None:
    stufen = dienst.SPIELE[kennung].stufen
    assert tuple(stufen) == STUFEN
    assert all(text.strip() for text in stufen.values())


def test_kein_spiel_des_tages_hat_stufen() -> None:
    tages = [k for k, s in dienst.SPIELE.items() if s.tagesgebunden]
    assert tages and not any(dienst.SPIELE[k].stufen for k in tages)


@pytest.mark.parametrize("kennung", sorted(MIT_STUFEN))
def test_ohne_angabe_ist_es_mittel(kennung: str) -> None:
    assert neu(kennung).stufe == "mittel"


def test_ein_spiel_ohne_stufen_merkt_sich_keine() -> None:
    assert neu("schach").stufe is None


def test_wer_bei_schach_eine_stufe_will_bekommt_eine_klare_absage() -> None:
    with pytest.raises(Regelverstoss, match="Schwierigkeit"):
        neu("schach", "schwer")


def vorgaben(partie: dienst.Partie) -> int:
    return sum(1 for v in zustand(partie)["vorgabe"] if v)


@pytest.mark.parametrize("kennung", ["sudoku", "sudokuallein", "sudokurennen"])
def test_sudoku_leichter_heisst_mehr_zahlen_vorgegeben(kennung: str) -> None:
    leicht, mittel, schwer = (vorgaben(neu(kennung, s)) for s in STUFEN)
    assert leicht == 38
    assert mittel == 28
    assert schwer < mittel


@pytest.mark.parametrize("kennung", ["nonogramm", "nonogrammzusammen"])
def test_nonogramm_waechst_mit_der_stufe(kennung: str) -> None:
    seiten = [sicht(neu(kennung, s))["breite"] for s in STUFEN]
    assert seiten == [7, 10, 15]
    schwer = sicht(neu(kennung, "schwer"))
    assert schwer["hoehe"] == 15 and len(schwer["felder"]) == 225


def test_minenfeld_schwer_ist_groesser_und_dichter() -> None:
    sichten = [sicht(neu("minenfeld", s)) for s in STUFEN]
    assert [(s["seite"], s["minen"]) for s in sichten] == [(8, 8), (9, 10), (12, 25)]
    assert len(sichten[2]["felder"]) == 144


def test_minenfeld_schwer_laesst_sich_bis_zum_ende_spielen() -> None:
    partie = neu("minenfeld", "schwer")
    partie = dienst.ziehen(partie, 1, {"art": "aufdecken", "feld": 143}, random.Random(1))
    minen = set(partie.zustand["minen"])
    assert len(minen) == 25 and 143 not in minen
    for feld in range(144):
        if feld not in minen and not partie.zustand["offen"][feld]:
            partie = dienst.ziehen(partie, 1, {"art": "aufdecken", "feld": feld}, random.Random(1))
    ergebnis = dienst.ergebnis(partie)
    assert ergebnis is not None and ergebnis.geschafft


def test_minenfeld_kennt_kein_feld_jenseits_des_bretts() -> None:
    with pytest.raises(Regelverstoss):
        dienst.ziehen(
            neu("minenfeld", "leicht"), 1, {"art": "aufdecken", "feld": 64}, random.Random(1)
        )


@pytest.mark.parametrize("kennung", ["memory", "memoryallein"])
def test_memory_mehr_karten_je_schwerer(kennung: str) -> None:
    karten = [len(sicht(neu(kennung, s))["karten"]) for s in STUFEN]
    assert karten == [16, 36, 48]
    assert sicht(neu(kennung, "leicht"))["spalten"] == 4


def test_schiebepuzzle_drei_vier_fuenf() -> None:
    assert [sicht(neu("schiebepuzzle", s))["seite"] for s in STUFEN] == [3, 4, 5]


def code_sicht(partie: dienst.Partie) -> dict[str, Any]:
    s = sicht(partie)
    return s["innen"] if s.get("spiel") == "allein" else s


@pytest.mark.parametrize("kennung", ["code", "codeallein"])
def test_codeknacker_farben_und_stellen(kennung: str) -> None:
    sichten = [code_sicht(neu(kennung, s)) for s in STUFEN]
    assert [(s["farben"], s["laenge"]) for s in sichten] == [(4, 4), (6, 4), (6, 5)]


def test_codeknacker_leicht_kennt_nur_vier_farben() -> None:
    partie = neu("code", "leicht")
    with pytest.raises(Regelverstoss, match="Farbe"):
        dienst.ziehen(partie, 1, {"art": "verstecken", "code": [0, 1, 2, 4]}, random.Random(1))


def test_codeknacker_schwer_will_fuenf_stellen() -> None:
    partie = neu("code", "schwer")
    with pytest.raises(Regelverstoss):
        dienst.ziehen(partie, 1, {"art": "verstecken", "code": [0, 1, 2, 3]}, random.Random(1))
    partie = dienst.ziehen(
        partie, 1, {"art": "verstecken", "code": [0, 1, 2, 3, 4]}, random.Random(1)
    )
    partie = dienst.ziehen(
        partie, 2, {"art": "verstecken", "code": [5, 5, 5, 5, 5]}, random.Random(1)
    )
    partie = dienst.ziehen(partie, 2, {"art": "raten", "code": [0, 1, 2, 3, 4]}, random.Random(1))
    assert code_sicht(partie)["versuche"][1][0]["schwarz"] == 5


def test_codeknacker_allein_schwer_geknackt_mit_fuenf_schwarzen() -> None:
    partie = neu("codeallein", "schwer")
    geheim = partie.zustand["innen"]["codes"][1]
    assert len(geheim) == 5
    partie = dienst.ziehen(partie, 1, {"art": "raten", "code": geheim}, random.Random(1))
    ergebnis = dienst.ergebnis(partie)
    assert ergebnis is not None and ergebnis.geschafft


def test_die_revanche_behaelt_die_stufe_wenn_sie_wieder_gewaehlt_wird() -> None:
    erste = neu("memory", "schwer")
    zweite = dienst.neue_partie(
        "memory",
        dienst.aufgeben(erste, 1),
        besetzt={1, 2},
        zufall=random.Random(4),
        stufe="schwer",
    )
    assert zweite.stufe == "schwer" and len(zweite.zustand["karten"]) == 48


def test_alte_partien_ohne_stufe_laden_weiter() -> None:
    """Was vor den Stufen in der Datenbank stand, läuft unverändert weiter."""
    alt = neu("minenfeld").model_dump(mode="json")
    alt.pop("stufe")
    for feld in ("seite", "anzahl"):
        alt["zustand"].pop(feld)
    partie = dienst.Partie.model_validate(alt)
    assert sicht(partie)["seite"] == 9
    dienst.ziehen(partie, 1, {"art": "aufdecken", "feld": 80}, random.Random(1))
