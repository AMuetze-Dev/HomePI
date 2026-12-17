"""Der Kochablauf: wer wann an welchem Geraet steht."""

from __future__ import annotations

from homepi_vorkochen import kochablauf
from homepi_vorkochen.dienst import Schritt
from homepi_vorkochen.kochablauf import Aufgabe, Kueche


def aufgabe(name: str, *schritte: Schritt) -> Aufgabe:
    return Aufgabe(rezept=name, name=name.capitalize(), schritte=list(schritte))


KUECHE = Kueche(herdplatten=4, bleche=2, koeche=1)


def test_passives_laeuft_parallel() -> None:
    reis = aufgabe("reis", Schritt("Reis in den Topf", "schnellkochtopf", 3, 20))
    huhn = aufgabe("huhn", Schritt("Huhn aufs Blech", "ofen", 5, 35, 200))
    ablauf = kochablauf.plane([reis, huhn], KUECHE)
    # Der laengere Weg zuerst: Huhn ab 0, Reis nach den 5 aktiven Minuten.
    assert [(s.rezept, s.start) for s in ablauf.schritte] == [("huhn", 0), ("reis", 5)]
    assert ablauf.dauer == 40


def test_schritte_eines_rezepts_nacheinander() -> None:
    sosse = aufgabe(
        "sosse",
        Schritt("Zwiebeln anschwitzen", "herd", 5),
        Schritt("Köcheln lassen", "herd", 2, 15),
        Schritt("Pürieren", "mixer", 2),
    )
    ablauf = kochablauf.plane([sosse], KUECHE)
    starts = [s.start for s in ablauf.schritte]
    assert starts == [0, 5, 22]
    assert ablauf.dauer == 24


def test_ein_koch_kann_nicht_zwei_dinge_gleichzeitig_schneiden() -> None:
    a = aufgabe("a", Schritt("Schneiden", "hand", 10))
    b = aufgabe("b", Schritt("Schneiden", "hand", 10))
    ablauf = kochablauf.plane([a, b], KUECHE)
    assert sorted(s.start for s in ablauf.schritte) == [0, 10]


def test_zwei_koeche_schaffen_es_gleichzeitig() -> None:
    a = aufgabe("a", Schritt("Schneiden", "hand", 10))
    b = aufgabe("b", Schritt("Schneiden", "hand", 10))
    ablauf = kochablauf.plane([a, b], Kueche(koeche=2))
    assert [s.start for s in ablauf.schritte] == [0, 0]


def test_ofen_teilt_sich_nur_bei_gleicher_temperatur() -> None:
    a = aufgabe("a", Schritt("Blech A", "ofen", 2, 30, 200))
    b = aufgabe("b", Schritt("Blech B", "ofen", 2, 30, 200))
    c = aufgabe("c", Schritt("Blech C", "ofen", 2, 30, 180))
    ablauf = kochablauf.plane([a, b, c], KUECHE)
    start = {s.rezept: s.start for s in ablauf.schritte}
    assert start["a"] < 30 and start["b"] < 30
    assert start["c"] >= 30


def test_nur_ein_schnellkochtopf() -> None:
    a = aufgabe("a", Schritt("Reis", "schnellkochtopf", 2, 20))
    b = aufgabe("b", Schritt("Linsen", "schnellkochtopf", 2, 15))
    ablauf = kochablauf.plane([a, b], KUECHE)
    start = sorted(s.start for s in ablauf.schritte)
    assert start[1] >= start[0] + 20


def test_herdplatten_sind_begrenzt() -> None:
    toepfe = [aufgabe(f"t{i}", Schritt("Kochen", "herd", 1, 20)) for i in range(3)]
    ablauf = kochablauf.plane(toepfe, Kueche(herdplatten=2))
    start = sorted(s.start for s in ablauf.schritte)
    assert start[2] >= 20


def test_timer_nur_fuer_wartezeiten() -> None:
    ablauf = kochablauf.plane(
        [aufgabe("a", Schritt("Schneiden", "hand", 5), Schritt("Backen", "ofen", 1, 25, 200))],
        KUECHE,
    )
    assert [s.timer_min for s in ablauf.schritte] == [None, 25]


def test_reihenfolge_nach_startzeit() -> None:
    lang = aufgabe("lang", Schritt("Ofen", "ofen", 5, 40, 200))
    kurz = aufgabe("kurz", Schritt("Mixen", "mixer", 3))
    ablauf = kochablauf.plane([kurz, lang], KUECHE)
    assert [s.rezept for s in ablauf.schritte] == ["lang", "kurz"]
    assert [s.nummer for s in ablauf.schritte] == [1, 2]


def test_leerer_ablauf() -> None:
    ablauf = kochablauf.plane([], KUECHE)
    assert ablauf.schritte == [] and ablauf.dauer == 0


def test_uhrzeit_lesbar() -> None:
    assert kochablauf.uhr(0) == "0:00"
    assert kochablauf.uhr(65) == "1:05"
