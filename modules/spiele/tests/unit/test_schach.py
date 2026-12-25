"""Schach: vollstaendige Regeln.

Die Zugerzeugung pruefen Perft-Zaehlungen bekannter Stellungen - die Zahl
aller Zugfolgen bis zu einer Tiefe. Sie stimmt nur, wenn Rochade, en
passant, Umwandlung, Fesselung und Schach alle richtig sind.
"""

from __future__ import annotations

import random

import pytest

from homepi_spiele.regeln import Regelverstoss
from homepi_spiele.regeln.schach import SCHACH, SchachZustand, aus_fen, legale_zuege, perft

START = "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1"
KIWIPETE = "r3k2r/p1ppqpb1/bn2pnp1/3PN3/1p2P3/2N2Q1p/PPPBBPPP/R3K2R w KQkq - 0 1"
POSITION_3 = "8/2p5/3p4/KP5r/1R3p1k/8/4P1P1/8 w - - 0 1"
POSITION_4 = "r3k2r/Pppp1ppp/1b3nbN/nP6/BBP1P3/q4N2/Pp1P2PP/R2Q1RK1 w kq - 0 1"


def zufall() -> random.Random:
    return random.Random(5)


def neu() -> SchachZustand:
    return SCHACH.neu(1, zufall())


def zieh(z: SchachZustand, von: str, nach: str, umwandlung: str | None = None) -> SchachZustand:
    """Zieht fuer den, der dran ist."""
    sitz = next(iter(SCHACH.am_zug(z)))
    zug: dict[str, object] = {"art": "zug", "von": von, "nach": nach}
    if umwandlung:
        zug["umwandlung"] = umwandlung
    return SCHACH.ziehen(z, sitz, zug, zufall())


def folge(z: SchachZustand, *zuege: str) -> SchachZustand:
    for z_ in zuege:
        von, nach = z_.split("-")
        z = zieh(z, von, nach)
    return z


# ------------------------------------------------------------- Perft


@pytest.mark.parametrize(
    ("fen", "tiefe", "anzahl"),
    [
        (START, 1, 20),
        (START, 2, 400),
        (START, 3, 8902),
        (KIWIPETE, 1, 48),
        (KIWIPETE, 2, 2039),
        (POSITION_3, 1, 14),
        (POSITION_3, 2, 191),
        (POSITION_3, 3, 2812),
        (POSITION_4, 1, 6),
        (POSITION_4, 2, 264),
        (POSITION_4, 3, 9467),
    ],
)
def test_perft(fen: str, tiefe: int, anzahl: int) -> None:
    assert perft(aus_fen(fen), tiefe) == anzahl


# ------------------------------------------------------------- Zuege


def test_weiss_beginnt_und_ist_der_beginner() -> None:
    z = SCHACH.neu(2, zufall())
    assert SCHACH.am_zug(z) == frozenset({2})
    assert SCHACH.sicht(z, 2).weiss == 2


def test_ein_illegaler_zug_wird_abgelehnt() -> None:
    with pytest.raises(Regelverstoss, match="nicht erlaubt"):
        zieh(neu(), "e2", "e5")


def test_wer_nicht_dran_ist() -> None:
    with pytest.raises(Regelverstoss, match="nicht dran"):
        SCHACH.ziehen(neu(), 2, {"art": "zug", "von": "e7", "nach": "e5"}, zufall())


def test_fremde_figuren_zieht_man_nicht() -> None:
    with pytest.raises(Regelverstoss):
        zieh(neu(), "e7", "e5")


def test_unsinnige_felder() -> None:
    with pytest.raises(Regelverstoss):
        zieh(neu(), "z9", "e4")


def test_kurze_rochade() -> None:
    z = folge(neu(), "e2-e4", "e7-e5", "g1-f3", "b8-c6", "f1-c4", "g8-f6", "e1-g1")
    felder = SCHACH.sicht(z, None).felder
    assert felder[6] == "wK" and felder[5] == "wR"
    assert felder[4] == felder[7] == ""


def test_keine_rochade_durch_ein_bedrohtes_feld() -> None:
    # Der schwarze Laeufer auf a6 bedroht f1 - darueber geht der Koenig nicht.
    z = aus_fen("4k3/8/b7/8/8/8/8/4K2R w K - 0 1")
    with pytest.raises(Regelverstoss):
        zieh(z, "e1", "g1")


def test_keine_rochade_aus_dem_schach() -> None:
    z = aus_fen("4k3/8/8/8/8/8/4r3/4K2R w K - 0 1")
    with pytest.raises(Regelverstoss):
        zieh(z, "e1", "g1")


def test_nach_einem_koenigszug_ist_die_rochade_weg() -> None:
    z = aus_fen("4k3/8/8/8/8/8/8/4K2R w K - 0 1")
    z = folge(z, "e1-e2", "e8-d8", "e2-e1", "d8-e8")
    with pytest.raises(Regelverstoss):
        zieh(z, "e1", "g1")


def test_en_passant_nur_sofort() -> None:
    z = folge(neu(), "e2-e4", "a7-a6", "e4-e5", "d7-d5")
    geschlagen = zieh(z, "e5", "d6")
    felder = SCHACH.sicht(geschlagen, None).felder
    assert felder[4 * 8 + 3] == ""  # der Bauer auf d5 ist weg
    assert felder[5 * 8 + 3] == "wP"
    # Einen Zug spaeter geht es nicht mehr.
    spaeter = folge(z, "h2-h3", "h7-h6")
    with pytest.raises(Regelverstoss):
        zieh(spaeter, "e5", "d6")


def test_umwandlung_verlangt_eine_figur() -> None:
    z = aus_fen("8/4P3/8/8/8/8/8/k6K w - - 0 1")
    with pytest.raises(Regelverstoss, match="umwandeln"):
        zieh(z, "e7", "e8")
    springer = zieh(z, "e7", "e8", "S")
    assert SCHACH.sicht(springer, None).felder[7 * 8 + 4] == "wN"
    dame = zieh(z, "e7", "e8", "D")
    assert SCHACH.sicht(dame, None).felder[7 * 8 + 4] == "wQ"


# ---------------------------------------------------------- Ergebnis


def test_narrenmatt() -> None:
    z = folge(neu(), "f2-f3", "e7-e5", "g2-g4", "d8-h4")
    ergebnis = SCHACH.ergebnis(z)
    assert ergebnis is not None
    assert ergebnis.gewinner == 2
    assert ergebnis.grund == "Schachmatt"
    assert SCHACH.am_zug(z) == frozenset()


def test_schach_wird_angezeigt() -> None:
    z = folge(neu(), "e2-e4", "f7-f6", "d1-h5")
    assert SCHACH.sicht(z, None).schach is True


def test_patt_ist_unentschieden() -> None:
    z = aus_fen("7k/8/6Q1/8/8/8/8/K7 w - - 0 1")
    z = zieh(z, "g6", "f7")
    ergebnis = SCHACH.ergebnis(z)
    assert ergebnis is not None and ergebnis.gewinner is None
    assert ergebnis.grund == "Patt"


def test_zu_wenig_material() -> None:
    z = aus_fen("7k/8/8/8/8/8/5r2/K5B1 w - - 0 1")
    z = zieh(z, "g1", "f2")  # nimmt den Turm: Koenig + Laeufer gegen Koenig
    ergebnis = SCHACH.ergebnis(z)
    assert ergebnis is not None and ergebnis.grund == "Zu wenig Material"


def test_dreifache_wiederholung() -> None:
    z = neu()
    for _ in range(2):
        z = folge(z, "g1-f3", "g8-f6", "f3-g1", "f6-g8")
    ergebnis = SCHACH.ergebnis(z)
    assert ergebnis is not None and ergebnis.grund == "Dreifache Wiederholung"


def test_fuenfzig_zuege_ohne_bauernzug_und_schlagen() -> None:
    z = aus_fen("7k/8/8/8/8/8/8/R6K w - - 99 80")
    z = zieh(z, "a1", "a2")
    ergebnis = SCHACH.ergebnis(z)
    assert ergebnis is not None and ergebnis.grund == "50-Züge-Regel"


def test_remis_anbieten_und_annehmen() -> None:
    z = folge(neu(), "e2-e4")
    z = SCHACH.ziehen(z, 2, {"art": "remis_anbieten"}, zufall())
    assert SCHACH.sicht(z, 1).remis_angeboten == 2
    with pytest.raises(Regelverstoss):
        SCHACH.ziehen(z, 2, {"art": "remis_annehmen"}, zufall())
    z = SCHACH.ziehen(z, 1, {"art": "remis_annehmen"}, zufall())
    ergebnis = SCHACH.ergebnis(z)
    assert ergebnis is not None and ergebnis.gewinner is None


def test_ein_zug_lehnt_das_angebot_ab() -> None:
    z = SCHACH.ziehen(neu(), 2, {"art": "remis_anbieten"}, zufall())
    z = zieh(z, "e2", "e4")
    assert SCHACH.sicht(z, None).remis_angeboten is None


# ------------------------------------------------------------- Sicht


def test_die_sicht_nennt_die_erlaubten_zuege_des_spielers_am_zug() -> None:
    sicht = SCHACH.sicht(neu(), 1)
    assert sorted(sicht.zuege["e2"]) == ["e3", "e4"]
    assert "e7" not in sicht.zuege
    # Wer nicht dran ist, bekommt keine.
    assert SCHACH.sicht(neu(), 2).zuege == {}


def test_letzter_zug_und_geschlagene() -> None:
    z = folge(neu(), "e2-e4", "d7-d5", "e4-d5")
    sicht = SCHACH.sicht(z, None)
    assert sicht.letzter == ["e4", "d5"]
    assert sicht.geschlagen == ["bP"]
    assert sicht.notation[-1] == "e4xd5"


def test_json_hin_und_zurueck() -> None:
    z = folge(neu(), "e2-e4", "c7-c5")
    assert SCHACH.laden(z.model_dump(mode="json")) == z
    assert len(legale_zuege(z)) > 0
