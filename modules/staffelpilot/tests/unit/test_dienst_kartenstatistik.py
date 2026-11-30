"""Die Kartenstatistik — rein, also in Millisekunden.

Gewuenscht am 30.11.2026: unter "Statistik" die erfassten Karten, je
Mannschaft und aufklappbar bis zum Spieler. In DFBnet stehen sie auch, aber
hier werden sie ohnehin nachgehalten.
"""

from __future__ import annotations

from homepi_staffelpilot.dienst import KarteSicht, kartenstatistik


def k(
    art: str = "Gelbe Karte",
    mannschaft: str = "SG Gittersee",
    person: str = "Max",
    pass_nr: str = "P-1",
) -> KarteSicht:
    return KarteSicht(art=art, mannschaft=mannschaft, person=person, pass_nr=pass_nr)


def test_ohne_karten_ist_die_liste_leer() -> None:
    assert kartenstatistik([]) == []


def test_je_mannschaft_getrennt_nach_farbe() -> None:
    zeilen = kartenstatistik(
        [k(), k(), k("Gelb-Rote Karte"), k("Rote Karte", mannschaft="SV Pillnitz")]
    )

    gittersee = next(z for z in zeilen if z.mannschaft == "SG Gittersee")
    assert (gittersee.gelb, gittersee.gelbrot, gittersee.rot) == (2, 1, 0)


def test_die_meisten_karten_zuerst() -> None:
    zeilen = kartenstatistik([k(mannschaft="A"), k(mannschaft="B"), k(mannschaft="B")])

    assert [z.mannschaft for z in zeilen] == ["B", "A"]


def test_aufgeklappt_je_spieler_nach_passnummer() -> None:
    """Dieselbe Person heisst mal "Mueller, Max" und mal "Müller, Max"."""
    zeilen = kartenstatistik(
        [k(person="Müller, Max"), k(person="Mueller, Max"), k(person="Moritz", pass_nr="P-2")]
    )

    spieler = zeilen[0].spieler
    assert [(s.pass_nr, s.gelb) for s in spieler] == [("P-1", 2), ("P-2", 1)]
    assert spieler[0].person == "Müller, Max"


def test_vier_gelbe_sind_eine_vorwarnung() -> None:
    """Die naechste sperrt -- das ist die Zahl, nach der ein Verein fragt."""
    zeilen = kartenstatistik([k() for _ in range(4)] + [k(pass_nr="P-2", person="Moritz")])

    vorgewarnt = {s.pass_nr: s.vorwarnung for s in zeilen[0].spieler}
    assert vorgewarnt == {"P-1": True, "P-2": False}
