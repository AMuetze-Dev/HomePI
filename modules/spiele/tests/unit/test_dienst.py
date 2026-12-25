"""Der Tisch: Plaetze, Partien, Aufgeben, Bilanz - ohne Datenbank."""

from __future__ import annotations

import datetime as dt
import random

import pytest

from homepi_spiele import dienst
from homepi_spiele.regeln import Regelverstoss

JETZT = dt.datetime(2026, 12, 25, 20, 0, tzinfo=dt.UTC)


def zufall() -> random.Random:
    return random.Random(3)


# ------------------------------------------------------------------ Code


def test_ein_neuer_code_ist_gut_abzutippen() -> None:
    code = dienst.neuer_code()
    assert len(code) == dienst.CODELAENGE
    assert set(code) <= set(dienst.CODEALPHABET)
    assert not set(code) & set("01IOL")


def test_code_wird_so_gelesen_wie_er_getippt_wird() -> None:
    assert dienst.normalisiere_code(" ab-c2 3 ") == "ABC23"


def test_ein_unsinniger_code_ist_ein_unbekannter_tisch() -> None:
    with pytest.raises(dienst.TischUnbekannt):
        dienst.normalisiere_code("Hallo Welt")


# ---------------------------------------------------------------- Plaetze


def test_name_wird_getrimmt_und_darf_nicht_leer_sein() -> None:
    assert dienst.pruefe_name("  Aaron   M. ") == "Aaron M."
    with pytest.raises(dienst.NameUngueltig):
        dienst.pruefe_name("   ")
    with pytest.raises(dienst.NameUngueltig):
        dienst.pruefe_name("x" * 31)


def test_wer_kommt_bekommt_den_ersten_freien_platz() -> None:
    assert dienst.freier_sitz([None, None]) == 1
    assert dienst.freier_sitz(["Aaron", None]) == 2
    assert dienst.freier_sitz([None, "Lisa"]) == 1


def test_ein_voller_tisch_nimmt_niemanden_mehr() -> None:
    with pytest.raises(dienst.TischVoll):
        dienst.freier_sitz(["Aaron", "Lisa"])


def test_derselbe_name_zweimal_ist_verwirrend() -> None:
    with pytest.raises(dienst.NameUngueltig, match="schon"):
        dienst.pruefe_neuer_name("aaron", ["Aaron", None])


def test_verbunden_heisst_kuerzlich_gesehen() -> None:
    assert dienst.verbunden(JETZT - dt.timedelta(seconds=10), JETZT)
    assert not dienst.verbunden(JETZT - dt.timedelta(minutes=2), JETZT)
    assert not dienst.verbunden(None, JETZT)


def test_einen_platz_uebernimmt_nur_wer_ihn_verwaist_vorfindet() -> None:
    # Sonst koennte jeder mit dem Code dem anderen ins Handy schauen.
    with pytest.raises(dienst.PlatzBesetzt):
        dienst.pruefe_uebernahme(JETZT - dt.timedelta(seconds=20), JETZT)
    dienst.pruefe_uebernahme(JETZT - dt.timedelta(minutes=3), JETZT)


# ---------------------------------------------------------------- Partien


def test_katalog_kennt_die_spiele() -> None:
    assert "schiffe" in dienst.SPIELE
    assert all(s.titel and s.beschreibung for s in dienst.SPIELE.values())


@pytest.mark.parametrize("kennung", list(dienst.SPIELE))
def test_jedes_spiel_hat_eine_anleitung(kennung: str) -> None:
    """Hinter dem i steht, worum es geht und wie ein Zug aussieht - nicht
    jeder kennt jedes Spiel."""
    spiel = dienst.SPIELE[kennung]
    assert spiel.ziel.endswith(".")
    assert len(spiel.ablauf) >= 2
    assert all(schritt.endswith((".", "!", "?")) for schritt in spiel.ablauf)


@pytest.mark.parametrize("kennung", list(dienst.SPIELE))
def test_jedes_spiel_hat_spielart_und_familie(kennung: str) -> None:
    """Die Übersicht gruppiert danach: erst Spielart, dann Familie."""
    spiel = dienst.SPIELE[kennung]
    assert spiel.modus in ("einzel", "duell", "gemeinsam", "teams")
    assert spiel.familie in ("brett", "karten", "raten")
    assert spiel.gemeinsam == (spiel.modus == "gemeinsam")


def test_teamwork_steht_nicht_mehr_in_der_beschreibung() -> None:
    """Dass ein Spiel gemeinsam ist, sagt die Gruppe - nicht ein Vorsatz."""
    assert not any(s.beschreibung.startswith("Gemeinsam") for s in dienst.SPIELE.values())


def test_eine_partie_beginnt_erst_wenn_beide_da_sind() -> None:
    with pytest.raises(Regelverstoss, match="zwei"):
        dienst.neue_partie("schiffe", None, beide_da=False, zufall=zufall())


def test_unbekanntes_spiel() -> None:
    with pytest.raises(dienst.SpielUnbekannt):
        dienst.neue_partie("mikado", None, beide_da=True, zufall=zufall())


def test_waehrend_einer_partie_wird_kein_neues_spiel_gewaehlt() -> None:
    laufend = dienst.neue_partie("schiffe", None, beide_da=True, zufall=zufall())
    with pytest.raises(Regelverstoss, match="läuft"):
        dienst.neue_partie("schiffe", laufend, beide_da=True, zufall=zufall())


def test_der_beginner_wechselt_von_partie_zu_partie() -> None:
    erste = dienst.neue_partie("schiffe", None, beide_da=True, zufall=zufall())
    vorbei = dienst.aufgeben(erste, 1)
    zweite = dienst.neue_partie("schiffe", vorbei, beide_da=True, zufall=zufall())
    assert zweite.beginner == 3 - erste.beginner
    assert zweite.nummer == erste.nummer + 1


def test_aufgeben_beendet_die_partie_zugunsten_des_anderen() -> None:
    partie = dienst.neue_partie("schiffe", None, beide_da=True, zufall=zufall())
    vorbei = dienst.aufgeben(partie, 2)
    ergebnis = dienst.ergebnis(vorbei)
    assert ergebnis is not None
    assert ergebnis.gewinner == 1
    assert "aufgegeben" in ergebnis.grund
    assert dienst.am_zug(vorbei) == frozenset()
    with pytest.raises(Regelverstoss):
        dienst.aufgeben(vorbei, 1)


def test_ziehen_geht_an_die_regeln_des_spiels() -> None:
    partie = dienst.neue_partie("schiffe", None, beide_da=True, zufall=zufall())
    weiter = dienst.ziehen(partie, 1, {"art": "zufall"}, zufall())
    assert weiter.zustand != partie.zustand
    with pytest.raises(Regelverstoss):
        dienst.ziehen(weiter, 1, {"art": "schuss", "x": 0, "y": 0}, zufall())


def test_wer_nicht_am_zug_ist_wird_abgelehnt_bevor_das_spiel_es_sieht() -> None:
    partie = dienst.neue_partie("schiffe", None, beide_da=True, zufall=zufall())
    vorbei = dienst.aufgeben(partie, 1)
    with pytest.raises(Regelverstoss, match="vorbei"):
        dienst.ziehen(vorbei, 1, {"art": "zufall"}, zufall())


def test_ein_ergebnis_wird_genau_einmal_abgerechnet() -> None:
    partie = dienst.neue_partie("schiffe", None, beide_da=True, zufall=zufall())
    assert not dienst.abzurechnen(partie)
    vorbei = dienst.aufgeben(partie, 1)
    assert dienst.abzurechnen(vorbei)
    assert not dienst.abzurechnen(dienst.abgerechnet(vorbei))


def test_die_sicht_kommt_vom_spiel() -> None:
    partie = dienst.neue_partie("schiffe", None, beide_da=True, zufall=zufall())
    assert dienst.sicht(partie, None).spiel == "schiffe"


# ----------------------------------------------------------------- Bilanz


def test_bilanz_zaehlt_unabhaengig_von_platz_und_schreibweise() -> None:
    partien = [
        dienst.Abgelegt(spiel="schiffe", namen=("Aaron", "Lisa"), gewinner=1),
        dienst.Abgelegt(spiel="schiffe", namen=("lisa", "aaron"), gewinner=1),
        dienst.Abgelegt(spiel="vier", namen=("Lisa", "Aaron"), gewinner=None),
        dienst.Abgelegt(spiel="vier", namen=("Lisa", "Tom"), gewinner=1),
    ]
    bilanz = dienst.bilanz(partien, ("Aaron", "Lisa"))
    assert bilanz.siege == [1, 1]
    assert bilanz.remis == 1
    assert bilanz.partien == 3


def test_bilanz_ohne_zwei_namen_ist_leer() -> None:
    assert dienst.bilanz([], ("Aaron", None)).partien == 0


def test_gemeinsam_aufgeben_deckt_auf_und_zaehlt_nicht_in_der_bilanz() -> None:
    partie = dienst.neue_partie("sudoku", None, beide_da=True, zufall=random.Random(1))
    vorbei = dienst.aufgeben(partie, 1)
    ergebnis = dienst.ergebnis(vorbei)
    assert ergebnis is not None
    assert ergebnis.gemeinsam and not ergebnis.geschafft
    assert ergebnis.gewinner is None
    assert not dienst.abzurechnen(vorbei)
    assert dienst.sicht(vorbei, 1).loesung is not None  # type: ignore[attr-defined]
