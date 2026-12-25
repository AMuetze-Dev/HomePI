"""Die Statistik der Saison — rein, also in Millisekunden."""

from __future__ import annotations

from datetime import date
from typing import Any

import pytest

from homepi_staffelpilot.statistik import (
    KarteSicht,
    SpielSicht,
    abschnitt,
    fairnesspunkte,
    kartenstatistik,
    saisonstatistik,
    tore,
    verwarnungen_seit_sperre,
)

GELB, GELBROT, ROT = "Gelbe Karte", "Gelb-Rote Karte", "Rote Karte"


def k(
    art: str = GELB,
    mannschaft: str = "SG Gittersee",
    person: str = "Max",
    pass_nr: str = "P-1",
    **rest: Any,
) -> KarteSicht:
    return KarteSicht(art=art, mannschaft=mannschaft, person=person, pass_nr=pass_nr, **rest)


def s(kennung: str = "M-1", ergebnis: str = "2 : 1", **rest: Any) -> SpielSicht:
    felder = {
        "staffel": "Stadtliga C",
        "datum": date(2026, 9, 13),
        "heim": "SG Gittersee",
        "gast": "SV Pillnitz",
        **rest,
    }
    return SpielSicht(kennung=kennung, ergebnis=ergebnis, **felder)


class TestKartenJeMannschaft:
    def test_ohne_karten_ist_die_liste_leer(self) -> None:
        assert kartenstatistik([]) == []

    def test_je_mannschaft_getrennt_nach_farbe(self) -> None:
        zeilen = kartenstatistik([k(), k(), k(GELBROT), k(ROT, mannschaft="SV Pillnitz")])

        gittersee = next(z for z in zeilen if z.mannschaft == "SG Gittersee")
        assert (gittersee.gelb, gittersee.gelbrot, gittersee.rot) == (2, 1, 0)

    def test_die_meisten_karten_zuerst(self) -> None:
        zeilen = kartenstatistik([k(mannschaft="A"), k(mannschaft="B"), k(mannschaft="B")])

        assert [z.mannschaft for z in zeilen] == ["B", "A"]

    def test_aufgeklappt_je_spieler_nach_passnummer(self) -> None:
        """Dieselbe Person heisst mal "Mueller, Max" und mal "Müller, Max"."""
        zeilen = kartenstatistik(
            [k(person="Müller, Max"), k(person="Mueller, Max"), k(person="Moritz", pass_nr="P-2")]
        )

        spieler = zeilen[0].spieler
        assert [(x.pass_nr, x.gelb) for x in spieler] == [("P-1", 2), ("P-2", 1)]
        assert spieler[0].person == "Müller, Max"

    def test_eine_mannschaft_ohne_karte_steht_mit_ihren_spielen_da(self) -> None:
        """Die fairste Mannschaft fehlte sonst ausgerechnet in der Fairnessliste."""
        zeilen = kartenstatistik([k(spiel="M-1")], [s(), s("M-2")])

        assert [(z.mannschaft, z.spiele, z.gelb) for z in zeilen] == [
            ("SG Gittersee", 2, 1),
            ("SV Pillnitz", 2, 0),
        ]


class TestVorDerSperre:
    """§ 58 SpO: gezählt wird wie im Prüfdienst."""

    def test_vier_verwarnungen_sind_eine_vorwarnung(self) -> None:
        zeilen = kartenstatistik([k() for _ in range(4)] + [k(pass_nr="P-2", person="Moritz")])

        assert {x.pass_nr: x.vorwarnung for x in zeilen[0].spieler} == {"P-1": True, "P-2": False}

    def test_die_gelbe_eines_spiels_mit_gelb_rot_ist_verbraucht(self) -> None:
        """DFBnet fuehrt neben jeder Gelb-Roten auch die Gelbe davor. Mitgezaehlt
        galt der Spieler als vorgewarnt, obwohl sein Zaehler bei null steht."""
        karten = [k(spiel=f"M-{n}", datum=date(2026, 9, n)) for n in range(1, 4)]
        karten += [
            k(spiel="M-4", datum=date(2026, 9, 4)),
            k(GELBROT, spiel="M-4", datum=date(2026, 9, 4)),
        ]

        assert verwarnungen_seit_sperre(karten) == 0

    def test_nach_der_fuenften_beginnt_der_zaehler_von_vorn(self) -> None:
        assert verwarnungen_seit_sperre([k() for _ in range(5)]) == 0
        assert verwarnungen_seit_sperre([k() for _ in range(9)]) == 4

    def test_gezaehlt_wird_nach_datum_und_nicht_nach_eingang(self) -> None:
        karten = [
            k(spiel="M-2", datum=date(2026, 10, 1)),
            k(ROT, spiel="M-1", datum=date(2026, 9, 1)),
        ]

        assert verwarnungen_seit_sperre(karten) == 1

    @pytest.mark.parametrize("wettbewerb", ["Kreispokal Herren", "Hallenturnier"])
    def test_pokal_und_turnier_zaehlen_nicht_mit(self, wettbewerb: str) -> None:
        karten = [k(wettbewerb="Meisterschaft"), k(wettbewerb=wettbewerb)]

        assert verwarnungen_seit_sperre(karten) == 1


class TestFairness:
    @pytest.mark.parametrize(
        ("arten", "punkte"),
        [([GELB], 1), ([GELB, GELBROT], 3), ([ROT], 5), ([GELB, ROT], 6), ([GELBROT], 3)],
    )
    def test_die_wertung_des_dfb(self, arten: list[str], punkte: int) -> None:
        assert fairnesspunkte([k(art, spiel="M-1") for art in arten]) == punkte

    def test_verschiedene_spiele_zaehlen_einzeln(self) -> None:
        assert fairnesspunkte([k(spiel="M-1"), k(GELBROT, spiel="M-2")]) == 4

    def test_je_mannschaft_zusammengezaehlt(self) -> None:
        zeilen = kartenstatistik([k(), k(ROT, pass_nr="P-2", person="Moritz")])

        assert zeilen[0].fairness == 6


@pytest.mark.parametrize(
    ("ergebnis", "erwartet"),
    [("2 : 1", (2, 1)), ("10:0", (10, 0)), ("", None), ("abgesagt", None)],
)
def test_tore_aus_dem_ergebnis(ergebnis: str, erwartet: tuple[int, int] | None) -> None:
    assert tore(ergebnis) == erwartet


@pytest.mark.parametrize(
    ("minute", "stelle"),
    [("1", 0), ("15", 0), ("16", 1), ("45+2", 2), ("46", 3), ("90+3", 5), ("", None)],
)
def test_die_nachspielzeit_gehoert_zu_ihrer_halbzeit(minute: str, stelle: int | None) -> None:
    assert abschnitt(minute) == stelle


class TestSaison:
    def test_ohne_spiele_steht_alles_auf_null(self) -> None:
        saison = saisonstatistik([], [])

        assert (saison.spiele, saison.tore, saison.monate) == (0, 0, [])
        assert saison.torreichstes is None

    def test_heimsieg_remis_auswaertssieg(self) -> None:
        saison = saisonstatistik(
            [s("1", "2 : 1"), s("2", "3 : 0"), s("3", "1 : 1"), s("4", "0 : 4")], []
        )

        assert (saison.heimsiege, saison.remis, saison.auswaertssiege) == (2, 1, 1)
        assert (saison.mit_ergebnis, saison.tore) == (4, 12)

    def test_ein_ausgefallenes_spiel_zaehlt_nicht(self) -> None:
        """Es drueckte sonst jeden Durchschnitt und galt als Spiel ohne Karte."""
        saison = saisonstatistik([s("1"), s("2", "")], [])

        assert (saison.spiele, saison.ohne_karte) == (1, 1)

    def test_ein_abgebrochenes_spiel_mit_karte_zaehlt_ohne_ergebnis(self) -> None:
        saison = saisonstatistik([s("1", "")], [k(spiel="1")])

        assert (saison.spiele, saison.mit_ergebnis, saison.gelb) == (1, 0, 1)

    def test_die_besonderen_spiele(self) -> None:
        saison = saisonstatistik([s("1", "4 : 4"), s("2", "0 : 6"), s("3", "6 : 0")], [])

        assert saison.torreichstes is not None
        assert saison.torreichstes.ergebnis == "4:4"
        assert saison.hoechster_sieg is not None
        # Bei Gleichstand das erste.
        assert saison.hoechster_sieg.ergebnis == "0:6"

    def test_der_verlauf_laesst_keinen_monat_aus(self) -> None:
        saison = saisonstatistik(
            [s("1", datum=date(2026, 11, 7)), s("2", datum=date(2027, 2, 6))],
            [k(spiel="2")],
        )

        assert [(m.monat, m.spiele, m.gelb) for m in saison.monate] == [
            ("2026-11", 1, 0),
            ("2026-12", 0, 0),
            ("2027-01", 0, 0),
            ("2027-02", 1, 1),
        ]

    def test_karten_nach_spielminute(self) -> None:
        saison = saisonstatistik(
            [s()], [k(spiel="M-1", minute="12"), k(ROT, spiel="M-1", minute="90+1"), k(minute="")]
        )

        assert [a.summe for a in saison.abschnitte] == [1, 0, 0, 0, 0, 1]
        assert saison.abschnitte[-1].rot == 1

    def test_tore_je_mannschaft(self) -> None:
        saison = saisonstatistik([s("1", "2 : 1"), s("2", "0 : 3")], [])

        assert [(m.mannschaft, m.spiele, m.tore, m.gegentore) for m in saison.mannschaften] == [
            ("SV Pillnitz", 2, 4, 2),
            ("SG Gittersee", 2, 2, 4),
        ]

    def test_die_staffeln_nebeneinander(self) -> None:
        saison = saisonstatistik(
            [s("1", befunde=2), s("2", "1 : 0", staffel="Stadtliga B")], [k(spiel="2")]
        )

        assert [(z.staffel, z.spiele, z.tore, z.summe, z.befunde) for z in saison.staffeln] == [
            ("Stadtliga B", 1, 1, 1, 0),
            ("Stadtliga C", 1, 3, 0, 2),
        ]
