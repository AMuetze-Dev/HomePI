"""Die Urkunde zum Mitnehmen: Titel, Auszeichnungen, und ein echtes PDF."""

from __future__ import annotations

import datetime as dt
import re

import pytest

from homepi_quiz.urkunde import (
    Blockzeile,
    UrkundenDaten,
    auszeichnungen,
    druckbar,
    titel,
    urkunden,
)


def _daten(**mehr: object) -> UrkundenDaten:
    werte: dict[str, object] = {
        "quiz": "Kneipenquiz",
        "datum": dt.date(2026, 11, 29),
        "code": "ABC234",
        "name": "Anna",
        "team": None,
        "platz": 1,
        "von": 6,
        "punkte": 14,
        "richtig": 7,
        "gespielt": 10,
        "serie": 4,
        "beste_kategorie": "Erdkunde",
        "joker": 2,
        "verlauf": ["richtig", "falsch", "offen", "richtig"],
        "bloecke": [Blockzeile(titel="Erdkunde", punkte=6, rang=1, von=6)],
    }
    werte.update(mehr)
    return UrkundenDaten(**werte)  # type: ignore[arg-type]


# ------------------------------------------------------------------ Titel


@pytest.mark.parametrize(
    ("platz", "erwartet"),
    [(1, "Champion des Abends"), (2, "Silber"), (3, "Bronze"), (4, "Platz 4")],
)
def test_titel_nach_platz(platz: int, erwartet: str) -> None:
    assert titel(platz, 6) == erwartet


def test_letzter_platz_bekommt_einen_freundlichen_titel() -> None:
    assert titel(6, 6) == "Tapfer bis zur letzten Frage"


def test_allein_ist_man_champion() -> None:
    assert titel(1, 1) == "Champion des Abends"


def test_auszeichnungen_aus_der_bilanz() -> None:
    liste = auszeichnungen(_daten())
    assert "4 richtige am Stück" in liste
    assert "Stark in Erdkunde" in liste
    assert "Joker-Strategie: 2 eingesetzt" in liste
    assert "Block-Sieg: Erdkunde" in liste


def test_ohne_besonderes_keine_auszeichnung() -> None:
    liste = auszeichnungen(
        _daten(serie=1, beste_kategorie=None, joker=0, bloecke=[], richtig=0, gespielt=10)
    )
    assert liste == []


def test_volle_quote_wird_gefeiert() -> None:
    assert "Alles richtig!" in auszeichnungen(_daten(richtig=10, gespielt=10))


def test_hoechstens_vier_auszeichnungen() -> None:
    viele = _daten(
        richtig=10,
        bloecke=[Blockzeile(titel=f"B{i}", punkte=1, rang=1, von=3) for i in range(5)],
    )
    assert len(auszeichnungen(viele)) <= 4


def test_druckbar_ersetzt_was_die_schrift_nicht_kann() -> None:
    assert druckbar("Zoë „Ö“ – Šime") == "Zoë „Ö“ – Šime"  # noqa: RUF001
    assert druckbar("Łukasz 🦊") == "Lukasz"
    assert druckbar("Ł") == "L"


# ------------------------------------------------------------------ PDF


def test_ein_pdf_mit_einer_seite_je_spieler() -> None:
    roh = urkunden([_daten(), _daten(name="Ben", platz=2)], komprimiert=False)
    assert roh.startswith(b"%PDF-")
    assert len(re.findall(rb"/Type /Page\b", roh)) == 2
    assert b"(Anna)" in roh and b"(Ben)" in roh
    assert b"Champion des Abends" in roh


def test_umlaute_und_sonderzeichen_im_pdf() -> None:
    roh = urkunden([_daten(name="Jürgen", quiz="Fußball „Spezial“")], komprimiert=False)
    assert roh.startswith(b"%PDF-")
    # WinAnsi: ü ist 0xFC - als Oktal im Textoperator.
    assert b"J\\374rgen" in roh or "Jürgen".encode("cp1252") in roh


def test_ohne_spieler_kein_pdf() -> None:
    with pytest.raises(ValueError):
        urkunden([])


def test_mit_team_und_ohne_gespielte_fragen() -> None:
    roh = urkunden(
        [_daten(team="Eulen", gespielt=0, richtig=0, verlauf=[], bloecke=[], serie=0)],
        komprimiert=False,
    )
    assert b"Eulen" in roh
