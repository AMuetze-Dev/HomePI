"""Wettläufe: dasselbe Rätsel für beide, jeder für sich - Sudoku-Rennen,
Wortrennen und das Tageswort."""

from __future__ import annotations

import random
from typing import Any

import pytest

from homepi_spiele.regeln import Regelverstoss
from homepi_spiele.regeln.wettlauf import (
    SUDOKU_RENNEN,
    TAGESWORT,
    WORTLISTE,
    WORTRENNEN,
    RennZustand,
    WortRennZustand,
)


def zug_s(z: RennZustand, sitz: int, **daten: Any) -> RennZustand:
    return SUDOKU_RENNEN.ziehen(z, sitz, daten, random.Random(1))


def zug_w(z: WortRennZustand, sitz: int, wort: str, spiel: Any = WORTRENNEN) -> WortRennZustand:
    return spiel.ziehen(z, sitz, {"art": "raten", "wort": wort}, random.Random(1))  # type: ignore[no-any-return]


@pytest.fixture(scope="module")
def rennen() -> RennZustand:
    return SUDOKU_RENNEN.neu(1, random.Random(7))


# ---------------------------------------------------------- Sudoku-Rennen


def test_beide_bekommen_dasselbe_raetsel(rennen: RennZustand) -> None:
    eins, zwei = SUDOKU_RENNEN.sicht(rennen, 1), SUDOKU_RENNEN.sicht(rennen, 2)
    assert eins.vorgabe == zwei.vorgabe
    assert SUDOKU_RENNEN.am_zug(rennen) == frozenset({1, 2})


def test_eintraege_bleiben_beim_eigenen_handy(rennen: RennZustand) -> None:
    frei = rennen.vorgabe.index(0)
    z = zug_s(rennen, 1, art="eintragen", feld=frei, zahl=rennen.loesung[frei])
    eins, zwei, tafel = (SUDOKU_RENNEN.sicht(z, s) for s in (1, 2, None))
    assert eins.eintraege[frei] == rennen.loesung[frei]
    assert zwei.eintraege[frei] == 0
    assert tafel.eintraege == [0] * 81
    assert zwei.fortschritt == [1, 0]


def test_vorgaben_und_unsinn_werden_abgelehnt(rennen: RennZustand) -> None:
    vorgegeben = next(i for i, v in enumerate(rennen.vorgabe) if v)
    with pytest.raises(Regelverstoss, match="vorgegeben"):
        zug_s(rennen, 1, art="eintragen", feld=vorgegeben, zahl=1)
    for kaputt in (
        {"art": "eintragen", "feld": 81, "zahl": 1},
        {"art": "eintragen", "feld": 0, "zahl": 10},
        {"art": "eintragen", "feld": -1, "zahl": 1},
        {"art": "loesen"},
    ):
        with pytest.raises(Regelverstoss):
            SUDOKU_RENNEN.ziehen(rennen, 1, kaputt, random.Random(1))


def test_wer_zuerst_richtig_voll_hat_gewinnt(rennen: RennZustand) -> None:
    z = rennen
    offen = [i for i, v in enumerate(z.vorgabe) if not v]
    for i in offen[:-1]:
        z = zug_s(z, 2, art="eintragen", feld=i, zahl=z.loesung[i])
    # Ein falsch volles Gitter gewinnt nicht.
    letztes = offen[-1]
    falsch = z.loesung[letztes] % 9 + 1
    z = zug_s(z, 2, art="eintragen", feld=letztes, zahl=falsch)
    assert SUDOKU_RENNEN.ergebnis(z) is None
    z = zug_s(z, 2, art="eintragen", feld=letztes, zahl=z.loesung[letztes])
    ergebnis = SUDOKU_RENNEN.ergebnis(z)
    assert ergebnis is not None and ergebnis.gewinner == 2
    with pytest.raises(Regelverstoss, match="vorbei"):
        zug_s(z, 1, art="eintragen", feld=offen[0], zahl=1)
    # Am Ende sieht jeder die Lösung.
    assert SUDOKU_RENNEN.sicht(z, 1).loesung == z.loesung


def test_loeschen_mit_null(rennen: RennZustand) -> None:
    frei = rennen.vorgabe.index(0)
    z = zug_s(rennen, 1, art="eintragen", feld=frei, zahl=3)
    z = zug_s(z, 1, art="eintragen", feld=frei, zahl=0)
    assert SUDOKU_RENNEN.sicht(z, 1).eintraege[frei] == 0


# ----------------------------------------------------------- Wortrennen


def test_wortliste_ist_sauber() -> None:
    assert len(WORTLISTE) >= 100
    assert len(set(WORTLISTE)) == len(WORTLISTE)
    assert all(len(w) == 5 and w.isalpha() and w == w.upper() for w in WORTLISTE)


def test_beide_raten_dasselbe_wort_jeder_fuer_sich() -> None:
    z = WORTRENNEN.neu(1, random.Random(3))
    assert z.wort in WORTLISTE
    falsch = "ZZZZZ" if z.wort != "ZZZZZ" else "YYYYY"
    z = zug_w(z, 1, falsch)
    zwei = WORTRENNEN.sicht(z, 2)
    assert zwei.versuche[0] == [] and zwei.anzahl == [1, 0]
    assert z.wort not in WORTRENNEN.sicht(z, 1).model_dump_json()
    assert z.wort not in WORTRENNEN.sicht(z, None).model_dump_json()


def test_wer_zuerst_errät_gewinnt_das_rennen() -> None:
    z = WORTRENNEN.neu(1, random.Random(3))
    z = zug_w(z, 2, z.wort.lower())  # klein geschrieben zählt auch
    ergebnis = WORTRENNEN.ergebnis(z)
    assert ergebnis is not None and ergebnis.gewinner == 2
    assert z.wort in WORTRENNEN.sicht(z, 1).model_dump_json()  # am Ende aufgedeckt


def test_niemand_errät_ist_unentschieden() -> None:
    z = WORTRENNEN.neu(1, random.Random(3))
    falsch = [w for w in WORTLISTE if w != z.wort][:6]
    for w in falsch:
        z = zug_w(z, 1, w)
    assert WORTRENNEN.ergebnis(z) is None
    with pytest.raises(Regelverstoss, match="Versuche"):
        zug_w(z, 1, falsch[0])
    for w in falsch:
        z = zug_w(z, 2, w)
    ergebnis = WORTRENNEN.ergebnis(z)
    assert ergebnis is not None and ergebnis.gewinner is None


def test_kaputte_woerter() -> None:
    z = WORTRENNEN.neu(1, random.Random(3))
    for kaputt in ("", "VIER", "SECHSS", "AB1DE", "STRAß", "     "):
        with pytest.raises(Regelverstoss):
            zug_w(z, 1, kaputt)
    with pytest.raises(Regelverstoss):
        WORTRENNEN.ziehen(z, 1, {"art": "raten"}, random.Random(1))


# ------------------------------------------------------------- Tageswort


def test_tageswort_ist_ein_tag_lang_dasselbe() -> None:
    assert TAGESWORT.tagesgebunden
    a = TAGESWORT.neu(1, random.Random("2026-12-26"))
    b = TAGESWORT.neu(2, random.Random("2026-12-26"))
    c = TAGESWORT.neu(1, random.Random("2026-12-27"))
    assert a.wort == b.wort
    assert {a.wort, c.wort} <= set(WORTLISTE)


def test_tageswort_wertet_versuche_nicht_tempo() -> None:
    z = TAGESWORT.neu(1, random.Random("2026-12-26"))
    falsch = next(w for w in WORTLISTE if w != z.wort)
    z = zug_w(z, 1, falsch, TAGESWORT)
    z = zug_w(z, 1, z.wort, TAGESWORT)  # zwei Versuche
    assert TAGESWORT.ergebnis(z) is None  # der andere spielt noch - vielleicht abends
    z = zug_w(z, 2, z.wort, TAGESWORT)  # ein Versuch
    ergebnis = TAGESWORT.ergebnis(z)
    assert ergebnis is not None and ergebnis.gewinner == 2


def test_tageswort_gleich_viele_versuche_ist_unentschieden() -> None:
    z = TAGESWORT.neu(1, random.Random("2026-12-26"))
    z = zug_w(z, 1, z.wort, TAGESWORT)
    z = zug_w(z, 2, z.wort, TAGESWORT)
    ergebnis = TAGESWORT.ergebnis(z)
    assert ergebnis is not None and ergebnis.gewinner is None


def test_tageswort_die_versuche_des_anderen_bleiben_verborgen() -> None:
    """Wer abends spielt, soll morgens nichts gesehen haben."""
    z = TAGESWORT.neu(1, random.Random("2026-12-26"))
    falsch = next(w for w in WORTLISTE if w != z.wort)
    z = zug_w(z, 1, falsch, TAGESWORT)
    assert falsch not in TAGESWORT.sicht(z, 2).model_dump_json()
    assert falsch not in TAGESWORT.sicht(z, None).model_dump_json()
