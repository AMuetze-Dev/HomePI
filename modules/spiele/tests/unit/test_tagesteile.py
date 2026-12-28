"""Spiele des Tages ohne den anderen am Tisch.

Aaron spielt mittags allein, Lisa nachmittags an ihrem Handy - abends
sitzen beide an einem Tisch und sehen, wer besser war. Dafür hebt der
Dienst den eigenen Teil jedes Spielers auf (``tagesteil``) und setzt ihn
an einem anderen Tisch, auch auf einem anderen Platz, wieder ein.
"""

from __future__ import annotations

import datetime as dt
import random
from typing import Any

import pytest

from homepi_spiele import dienst
from homepi_spiele.regeln import Regelverstoss

HEUTE = dt.date(2026, 12, 28)
T0 = dt.datetime(2026, 12, 28, 12, 0, tzinfo=dt.UTC)
TAGESSPIELE = sorted(k for k in dienst.SPIELE if dienst.ist_tagesspiel(k))


def zufall() -> random.Random:
    return random.Random(7)


def neu(kennung: str, besetzt: set[int], vorige: dienst.Partie | None = None) -> dienst.Partie:
    return dienst.neue_partie(kennung, vorige, besetzt=besetzt, zufall=zufall(), heute=HEUTE)


def anfangen(partie: dienst.Partie, sitz: int) -> dienst.Partie:
    """Der erste Zug, der etwas vom eigenen Teil festlegt."""
    if partie.spiel == "tageswort":
        zug: dict[str, Any] = {"art": "raten", "wort": "XXXXX"}
    else:
        zug = {"art": "los"}
    return dienst.ziehen(partie, sitz, zug, zufall(), T0)


def memory_loesen(partie: dienst.Partie, sitz: int, sekunden: float) -> dienst.Partie:
    partie = dienst.ziehen(partie, sitz, {"art": "los"}, zufall(), T0)
    karten = partie.zustand["innen"][sitz - 1]["karten"]
    paare: dict[int, list[int]] = {}
    for feld, bild in enumerate(karten):
        paare.setdefault(bild, []).append(feld)
    for a, b in paare.values():
        for feld in (a, b):
            partie = dienst.ziehen(partie, sitz, {"art": "aufdecken", "feld": feld}, zufall(), T0)
    ende = T0 + dt.timedelta(seconds=sekunden)
    # Der letzte Zug bestimmt die Zeit - hier nachgestellt.
    partie.zustand["ende"][sitz - 1] = ende.isoformat()
    return partie


def test_es_gibt_spiele_des_tages() -> None:
    assert {"memorytag", "tageswort", "quiztag"} <= set(TAGESSPIELE)


@pytest.mark.parametrize("kennung", TAGESSPIELE)
def test_ein_spiel_des_tages_beginnt_auch_allein(kennung: str) -> None:
    partie = neu(kennung, {1})
    assert partie.tag == HEUTE
    assert dienst.ergebnis(partie) is None


def test_ein_duell_braucht_weiter_zwei() -> None:
    with pytest.raises(Regelverstoss, match="zwei"):
        neu("schiffe", {1})


@pytest.mark.parametrize("kennung", TAGESSPIELE)
def test_der_eigene_teil_zieht_mit_an_einen_anderen_platz(kennung: str) -> None:
    mittags = neu(kennung, {1})
    assert dienst.tagesteil(mittags, 1) is None
    mittags = anfangen(mittags, 1)
    teil = dienst.tagesteil(mittags, 1)
    assert teil is not None
    assert dienst.tagesteil(mittags, 2) is None

    # Abends sitzt Aaron auf Platz 2 eines anderen Tisches.
    abends = dienst.tagesteile_einsetzen(neu(kennung, {1, 2}), {2: teil})
    assert dienst.tagesteil(abends, 2) == teil
    assert dienst.tagesteil(abends, 1) is None
    vorher = dienst.sicht(mittags, 1).model_dump(mode="json")
    nachher = dienst.sicht(abends, 2).model_dump(mode="json")
    assert _ohne_plaetze(vorher) == _ohne_plaetze(nachher)


def _ohne_plaetze(sicht: dict[str, Any]) -> Any:
    """Was zum eigenen Teil gehört, ohne die Listen je Platz."""
    return {k: v for k, v in sicht.items() if not isinstance(v, list)}


def test_der_aufgehobene_teil_gilt_auch_hier_angefangen() -> None:
    # Angefangen an diesem Tisch, fertig gespielt an einem anderen - zurück
    # hier steht, was zuletzt gespielt wurde.
    hier = anfangen(neu("memorytag", {1, 2}), 1)
    anderswo = memory_loesen(neu("memorytag", {1}), 1, 90)
    teil = dienst.tagesteil(anderswo, 1)
    assert teil is not None
    danach = dienst.tagesteile_einsetzen(hier, {1: teil})
    assert dienst.tagesteil(danach, 1) == teil
    assert dienst.sicht(danach, 1).model_dump()["fertig"] == [True, False]


def test_abends_steht_der_vergleich_sofort_da() -> None:
    aaron = memory_loesen(neu("memorytag", {1}), 1, 100)
    lisa = memory_loesen(neu("memorytag", {1}), 1, 60)
    teile = {1: dienst.tagesteil(aaron, 1), 2: dienst.tagesteil(lisa, 1)}
    abends = dienst.tagesteile_einsetzen(neu("memorytag", {1, 2}), teile)  # type: ignore[arg-type]
    ergebnis = dienst.ergebnis(abends)
    assert ergebnis is not None and ergebnis.gewinner == 2
    assert dienst.abzurechnen(abends)


def test_ohne_den_anderen_bleibt_die_partie_offen() -> None:
    aaron = memory_loesen(neu("memorytag", {1}), 1, 100)
    assert dienst.ergebnis(aaron) is None
    assert not dienst.abzurechnen(aaron)


def test_nach_einem_spiel_des_tages_geht_es_mit_einem_anderen_weiter() -> None:
    # Der eigene Teil ist aufgehoben - nichts geht verloren.
    offen = anfangen(neu("memorytag", {1}), 1)
    weiter = neu("sudokutag", {1}, vorige=offen)
    assert weiter.spiel == "sudokutag"
    allein = dienst.neue_partie("sudokuallein", offen, besetzt={1}, zufall=zufall(), heute=HEUTE)
    assert allein.spiel == "sudokuallein"


def test_ein_laufendes_duell_haelt_weiter_fest() -> None:
    laufend = dienst.neue_partie("schiffe", None, besetzt={1, 2}, zufall=zufall())
    with pytest.raises(Regelverstoss, match="läuft"):
        neu("memorytag", {1, 2}, vorige=laufend)


def test_ein_spiel_des_tages_gibt_man_nicht_auf() -> None:
    offen = anfangen(neu("memorytag", {1, 2}), 1)
    with pytest.raises(Regelverstoss, match="anderes"):
        dienst.aufgeben(offen, 1)


def test_ein_spiel_von_gestern_nimmt_keine_teile_von_heute() -> None:
    gestern = dienst.neue_partie(
        "memorytag", None, besetzt={1}, zufall=zufall(), heute=HEUTE - dt.timedelta(days=1)
    )
    assert not dienst.tagesteil_gilt(gestern, HEUTE)
    assert dienst.tagesteil_gilt(neu("memorytag", {1}), HEUTE)
    assert not dienst.tagesteil_gilt(neu("schiffe", {1, 2}), HEUTE)
