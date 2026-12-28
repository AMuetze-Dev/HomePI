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
    assert dienst.freier_sitz(["Aaron", "Lisa", None, None]) == 3


def test_ein_voller_tisch_nimmt_niemanden_mehr() -> None:
    with pytest.raises(dienst.TischVoll):
        dienst.freier_sitz(["Aaron", "Lisa", "Tom", "Mia"])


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
        dienst.neue_partie("schiffe", None, besetzt={1}, zufall=zufall())


def test_unbekanntes_spiel() -> None:
    with pytest.raises(dienst.SpielUnbekannt):
        dienst.neue_partie("mikado", None, besetzt={1, 2}, zufall=zufall())


def test_waehrend_einer_partie_wird_kein_neues_spiel_gewaehlt() -> None:
    laufend = dienst.neue_partie("schiffe", None, besetzt={1, 2}, zufall=zufall())
    with pytest.raises(Regelverstoss, match="läuft"):
        dienst.neue_partie("schiffe", laufend, besetzt={1, 2}, zufall=zufall())


def test_der_beginner_wechselt_von_partie_zu_partie() -> None:
    erste = dienst.neue_partie("schiffe", None, besetzt={1, 2}, zufall=zufall())
    vorbei = dienst.aufgeben(erste, 1)
    zweite = dienst.neue_partie("schiffe", vorbei, besetzt={1, 2}, zufall=zufall())
    assert zweite.beginner == 3 - erste.beginner
    assert zweite.nummer == erste.nummer + 1


def test_aufgeben_beendet_die_partie_zugunsten_des_anderen() -> None:
    partie = dienst.neue_partie("schiffe", None, besetzt={1, 2}, zufall=zufall())
    vorbei = dienst.aufgeben(partie, 2)
    ergebnis = dienst.ergebnis(vorbei)
    assert ergebnis is not None
    assert ergebnis.gewinner == 1
    assert "aufgegeben" in ergebnis.grund
    assert dienst.am_zug(vorbei) == frozenset()
    with pytest.raises(Regelverstoss):
        dienst.aufgeben(vorbei, 1)


def test_ziehen_geht_an_die_regeln_des_spiels() -> None:
    partie = dienst.neue_partie("schiffe", None, besetzt={1, 2}, zufall=zufall())
    weiter = dienst.ziehen(partie, 1, {"art": "zufall"}, zufall())
    assert weiter.zustand != partie.zustand
    with pytest.raises(Regelverstoss):
        dienst.ziehen(weiter, 1, {"art": "schuss", "x": 0, "y": 0}, zufall())


def test_wer_nicht_am_zug_ist_wird_abgelehnt_bevor_das_spiel_es_sieht() -> None:
    partie = dienst.neue_partie("schiffe", None, besetzt={1, 2}, zufall=zufall())
    vorbei = dienst.aufgeben(partie, 1)
    with pytest.raises(Regelverstoss, match="vorbei"):
        dienst.ziehen(vorbei, 1, {"art": "zufall"}, zufall())


def test_ein_ergebnis_wird_genau_einmal_abgerechnet() -> None:
    partie = dienst.neue_partie("schiffe", None, besetzt={1, 2}, zufall=zufall())
    assert not dienst.abzurechnen(partie)
    vorbei = dienst.aufgeben(partie, 1)
    assert dienst.abzurechnen(vorbei)
    assert not dienst.abzurechnen(dienst.abgerechnet(vorbei))


def test_die_sicht_kommt_vom_spiel() -> None:
    partie = dienst.neue_partie("schiffe", None, besetzt={1, 2}, zufall=zufall())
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
    partie = dienst.neue_partie("sudoku", None, besetzt={1, 2}, zufall=random.Random(1))
    vorbei = dienst.aufgeben(partie, 1)
    ergebnis = dienst.ergebnis(vorbei)
    assert ergebnis is not None
    assert ergebnis.gemeinsam and not ergebnis.geschafft
    assert ergebnis.gewinner is None
    assert not dienst.abzurechnen(vorbei)
    assert dienst.sicht(vorbei, 1).loesung is not None  # type: ignore[attr-defined]


# --------------------------------------------------- Allein, Teams, Tage


def test_allein_spielt_wer_waehlt_auch_ohne_zweiten() -> None:
    partie = dienst.neue_partie("minenfeld", None, besetzt={2}, waehler=2, zufall=zufall())
    assert partie.beginner == 2
    assert dienst.am_zug(partie) == frozenset({2})
    assert dienst.spielt_mit(partie, 2) and not dienst.spielt_mit(partie, 1)
    with pytest.raises(Regelverstoss, match="zu"):
        dienst.ziehen(partie, 1, {"art": "aufdecken", "feld": 0}, zufall())
    vorbei = dienst.aufgeben(partie, 2)
    ergebnis = dienst.ergebnis(vorbei)
    assert ergebnis is not None and ergebnis.gemeinsam and not ergebnis.geschafft
    assert not dienst.abzurechnen(vorbei)


def test_zuschauer_koennen_ein_allein_spiel_nicht_aufgeben() -> None:
    partie = dienst.neue_partie("patience", None, besetzt={1, 2}, waehler=1, zufall=zufall())
    with pytest.raises(Regelverstoss, match="zu"):
        dienst.aufgeben(partie, 2)


def test_teams_brauchen_vier() -> None:
    with pytest.raises(Regelverstoss, match="vier"):
        dienst.neue_partie("teamschiffe", None, besetzt={1, 2, 3}, zufall=zufall())
    partie = dienst.neue_partie("teamschiffe", None, besetzt={1, 2, 3, 4}, zufall=zufall())
    assert all(dienst.spielt_mit(partie, p) for p in (1, 2, 3, 4))
    vorbei = dienst.aufgeben(partie, 3)
    ergebnis = dienst.ergebnis(vorbei)
    assert ergebnis is not None and ergebnis.gewinner == 2  # Team 2
    assert not dienst.abzurechnen(vorbei)  # die Bilanz ist zwischen zwei Namen


def test_wer_bei_einem_duell_dritter_ist_schaut_zu() -> None:
    partie = dienst.neue_partie("vier", None, besetzt={1, 2, 3}, zufall=zufall())
    assert not dienst.spielt_mit(partie, 3)
    with pytest.raises(Regelverstoss, match="zu"):
        dienst.ziehen(partie, 3, {"art": "einwurf", "spalte": 0}, zufall())
    with pytest.raises(Regelverstoss, match="zu"):
        dienst.aufgeben(partie, 3)
    # Er sieht, was die Tafel sieht.
    assert dienst.sicht(partie, 3) == dienst.sicht(partie, None)


def test_duelle_brauchen_platz_eins_und_zwei() -> None:
    with pytest.raises(Regelverstoss, match="zwei"):
        dienst.neue_partie("vier", None, besetzt={1, 3}, zufall=zufall())


def test_tagesgebundene_spiele_sind_am_selben_tag_gleich() -> None:
    heute = dt.date(2026, 12, 26)
    a = dienst.neue_partie("tageswort", None, besetzt={1, 2}, zufall=random.Random(1), heute=heute)
    b = dienst.neue_partie("tageswort", None, besetzt={1, 2}, zufall=random.Random(2), heute=heute)
    morgen = dienst.neue_partie(
        "tageswort",
        None,
        besetzt={1, 2},
        zufall=random.Random(1),
        heute=heute + dt.timedelta(days=1),
    )
    assert a.zustand["wort"] == b.zustand["wort"]
    tage = {
        dienst.neue_partie(
            "tageswort",
            None,
            besetzt={1, 2},
            zufall=random.Random(1),
            heute=heute + dt.timedelta(days=n),
        ).zustand["wort"]
        for n in range(10)
    }
    assert morgen.zustand["wort"] in tage and len(tage) > 1


@pytest.mark.parametrize("kennung", list(dienst.SPIELE))
def test_jedes_spiel_beginnt_und_zeigt_jedem_platz_eine_sicht(kennung: str) -> None:
    """Rauchtest über alle Spiele: anlegen, jede Sicht bauen, aufgeben."""
    spiel = dienst.SPIELE[kennung]
    besetzt = {1, 2, 3, 4} if spiel.modus == "teams" else {1, 2}
    partie = dienst.neue_partie(kennung, None, besetzt=besetzt, zufall=random.Random(5))
    for sitz in (None, 1, 2, 3, 4):
        assert dienst.sicht(partie, sitz).model_dump()["spiel"]
    if dienst.ist_tagesspiel(kennung):
        return
    vorbei = dienst.aufgeben(partie, partie.beginner)
    assert dienst.ergebnis(vorbei) is not None


@pytest.mark.parametrize("kennung", list(dienst.SPIELE))
def test_nach_dem_aufgeben_ist_niemand_mehr_dran(kennung: str) -> None:
    """Die Regeln wissen nichts vom Aufgeben - die Sicht darf trotzdem
    niemanden mehr ziehen lassen, sonst tippt man auf Karten einer
    beendeten Partie."""
    if dienst.ist_tagesspiel(kennung):
        pytest.skip("Ein Spiel des Tages gibt man nicht auf - siehe test_tagesteile.")
    spiel = dienst.SPIELE[kennung]
    besetzt = {1, 2, 3, 4} if spiel.modus == "teams" else {1, 2}
    partie = dienst.neue_partie(kennung, None, besetzt=besetzt, zufall=random.Random(5))
    vorbei = dienst.aufgeben(partie, partie.beginner)
    for sitz in (None, 1, 2):
        daten = dienst.sicht(vorbei, sitz).model_dump()
        assert daten.get("dran") is None, (kennung, sitz)
        assert not daten.get("am_zug"), (kennung, sitz)
        assert daten.get("schuetze") is None, (kennung, sitz)
