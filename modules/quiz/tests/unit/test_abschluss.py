"""Das Ende eines Quizabends: die persoenliche Bilanz und die Reaktionen -
rein, ohne Datenbank."""

from __future__ import annotations

import pytest

from homepi_quiz.abschluss import (
    REAKTION_PAUSE,
    REAKTIONEN,
    Gespielt,
    ReaktionNichtMoeglich,
    ReaktionZuSchnell,
    pruefe_reaktion,
    urteil,
    zusammenfassung,
)


def _g(richtig: bool | None, kategorie: str = "", punkte: int = 0) -> Gespielt:
    return Gespielt(kategorie=kategorie, punkte=punkte, richtig=richtig)


# ------------------------------------------------------------------ urteil


def test_richtige_antwort_ist_richtig() -> None:
    assert urteil(antwort=(True, 2), buzzer=None) is True


def test_falsche_antwort_ist_falsch() -> None:
    assert urteil(antwort=(False, 0), buzzer=None) is False


def test_ohne_urteil_entscheiden_die_punkte() -> None:
    # Schaetzfragen und Handbewertung setzen nur Punkte.
    assert urteil(antwort=(None, 1), buzzer=None) is True
    assert urteil(antwort=(None, 0), buzzer=None) is False


def test_unbewertete_antwort_bleibt_offen() -> None:
    assert urteil(antwort=(None, None), buzzer=None) is None


def test_buzzer_richtig_zaehlt() -> None:
    assert urteil(antwort=None, buzzer="richtig") is True


def test_buzzer_falsch_zaehlt_als_falsch() -> None:
    assert urteil(antwort=None, buzzer="falsch") is False


def test_buzzer_wartet_ist_offen() -> None:
    assert urteil(antwort=None, buzzer="wartet") is None


def test_ohne_alles_offen() -> None:
    assert urteil(antwort=None, buzzer=None) is None


def test_richtig_gewinnt_gegen_falsch() -> None:
    assert urteil(antwort=(False, 0), buzzer="richtig") is True


# ------------------------------------------------------------------ Bilanz


def test_leere_runde() -> None:
    b = zusammenfassung([])
    assert (b.richtig, b.gespielt, b.serie, b.beste_kategorie, b.verlauf) == (0, 0, 0, None, [])


def test_zaehlt_richtige_von_allen_gespielten() -> None:
    b = zusammenfassung([_g(True), _g(False), _g(None), _g(True)])
    assert (b.richtig, b.gespielt) == (2, 4)


def test_verlauf_in_der_gespielten_reihenfolge() -> None:
    b = zusammenfassung([_g(True), _g(False), _g(None)])
    assert b.verlauf == ["richtig", "falsch", "offen"]


def test_laengste_serie() -> None:
    b = zusammenfassung([_g(True), _g(True), _g(False), _g(True), _g(True), _g(True), _g(None)])
    assert b.serie == 3


def test_offen_unterbricht_die_serie() -> None:
    assert zusammenfassung([_g(True), _g(None), _g(True)]).serie == 1


def test_serie_am_ende() -> None:
    assert zusammenfassung([_g(False), _g(True), _g(True)]).serie == 2


def test_beste_kategorie_nach_anteil() -> None:
    b = zusammenfassung(
        [
            _g(True, "Musik"),
            _g(False, "Musik"),
            _g(True, "Sport"),
            _g(True, "Sport"),
        ]
    )
    assert b.beste_kategorie == "Sport"


def test_bei_gleichem_anteil_mehr_richtige() -> None:
    b = zusammenfassung([_g(True, "Musik"), _g(True, "Sport"), _g(True, "Sport")])
    assert b.beste_kategorie == "Sport"


def test_bei_gleichstand_mehr_punkte() -> None:
    b = zusammenfassung([_g(True, "Musik", 1), _g(True, "Sport", 3)])
    assert b.beste_kategorie == "Sport"


def test_bei_voelligem_gleichstand_alphabetisch() -> None:
    b = zusammenfassung([_g(True, "Sport", 1), _g(True, "Musik", 1)])
    assert b.beste_kategorie == "Musik"


def test_nur_eine_kategorie_ist_keine_beste() -> None:
    # "Beste Kategorie: Musik" in einer Runde nur aus Musik sagt nichts.
    assert zusammenfassung([_g(True, "Musik"), _g(True, "Musik")]).beste_kategorie is None


def test_ohne_kategorie_zaehlt_nicht() -> None:
    assert zusammenfassung([_g(True, ""), _g(True, "Musik")]).beste_kategorie is None


def test_ohne_richtige_keine_beste_kategorie() -> None:
    b = zusammenfassung([_g(False, "Musik"), _g(False, "Sport")])
    assert b.beste_kategorie is None


def test_kategorie_ohne_gross_klein_unterschied() -> None:
    # "musik" und "Musik" sind dieselbe - genannt wird die erste Schreibweise.
    b = zusammenfassung([_g(True, "Musik"), _g(True, "musik "), _g(False, "Sport")])
    assert b.beste_kategorie == "Musik"


# ------------------------------------------------------------------ Reaktionen


def _pruefe(
    zeichen: str = REAKTIONEN[0],
    *,
    an: bool = True,
    phase: str = "aufgeloest",
    letzte: float | None = None,
    jetzt: float = 100.0,
) -> None:
    pruefe_reaktion(zeichen, an=an, phase=phase, letzte=letzte, jetzt=jetzt)


def test_reaktion_erlaubt() -> None:
    _pruefe()


@pytest.mark.parametrize("zeichen", ["", "x", "\U0001f4a9", "\U0001f44f\U0001f44f", "<script>"])
def test_nur_die_feste_auswahl(zeichen: str) -> None:
    with pytest.raises(ReaktionNichtMoeglich):
        _pruefe(zeichen)


def test_jede_reaktion_der_auswahl_geht() -> None:
    for zeichen in REAKTIONEN:
        _pruefe(zeichen)


def test_auswahl_ist_klein() -> None:
    # Eine Handvoll, keine Tastatur - sonst wird daraus ein Chat.
    assert 3 <= len(REAKTIONEN) <= 6
    assert len(set(REAKTIONEN)) == len(REAKTIONEN)


def test_ausgeschaltet() -> None:
    with pytest.raises(ReaktionNichtMoeglich, match="ausgeschaltet"):
        _pruefe(an=False)


def test_still_waehrend_eine_frage_laeuft() -> None:
    with pytest.raises(ReaktionNichtMoeglich, match="Frage"):
        _pruefe(phase="offen")


@pytest.mark.parametrize("phase", ["keine", "gezeigt", "gesperrt", "aufgeloest"])
def test_sonst_jederzeit(phase: str) -> None:
    _pruefe(phase=phase)


def test_zu_schnell_hintereinander() -> None:
    with pytest.raises(ReaktionZuSchnell):
        _pruefe(letzte=99.0, jetzt=100.0)


def test_nach_der_pause_wieder() -> None:
    _pruefe(letzte=100.0 - REAKTION_PAUSE, jetzt=100.0)


def test_status_codes() -> None:
    assert ReaktionZuSchnell.status == 429
    assert ReaktionNichtMoeglich.status == 409
