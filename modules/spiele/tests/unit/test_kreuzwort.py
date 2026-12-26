"""Kreuzwort zu zweit: jeder sieht nur seine Hälfte der Hinweise."""

from __future__ import annotations

import random

import pytest

from homepi_spiele.regeln import Regelverstoss
from homepi_spiele.regeln.kreuzwort import KREUZWORT, WOERTER, KreuzZustand, zellen


def neu(saat: int = 1) -> KreuzZustand:
    return KREUZWORT.neu(1, random.Random(saat))


def tu(z: KreuzZustand, sitz: int, **zug: object) -> KreuzZustand:
    return KREUZWORT.ziehen(z, sitz, zug, random.Random(1))


def test_die_wortliste_ist_sauber() -> None:
    woerter = [w for w, _ in WOERTER]
    assert len(woerter) >= 120
    assert len(set(woerter)) == len(woerter)
    assert all(w.isascii() and w.isalpha() and w.isupper() and 3 <= len(w) <= 9 for w in woerter)


@pytest.mark.parametrize("saat", range(10))
def test_das_gitter_passt_zusammen(saat: int) -> None:
    z = neu(saat)
    assert len(z.woerter) >= 6
    assert z.breite <= 13 and z.hoehe <= 13
    buchstaben: dict[int, str] = {}
    for w in z.woerter:
        for zelle, b in zip(zellen(w, z.breite), w.wort, strict=True):
            assert buchstaben.setdefault(zelle, b) == b
    # Jedes Wort kreuzt mindestens ein anderes.
    for w in z.woerter:
        eigene = set(zellen(w, z.breite))
        assert any(eigene & set(zellen(v, z.breite)) for v in z.woerter if v is not w)
    assert {w.sitz for w in z.woerter} == {1, 2}


def test_jeder_sieht_nur_seine_hinweise_die_tafel_keine() -> None:
    z = neu()
    eins = KREUZWORT.sicht(z, 1).woerter
    assert all((w.hinweis is not None) == (w.sitz == 1) for w in eins)
    assert all(w.hinweis is None for w in KREUZWORT.sicht(z, None).woerter)


def test_ein_wort_eintragen_und_es_ist_richtig() -> None:
    z = neu()
    w = z.woerter[0]
    z = tu(z, 2, art="wort", wort=0, text=w.wort.lower() + " ")
    sicht = KREUZWORT.sicht(z, 1)
    assert sicht.woerter[0].richtig
    erste = zellen(w, z.breite)[0]
    assert sicht.felder[erste] == w.wort[0]
    assert sicht.von[erste] == 2
    with pytest.raises(Regelverstoss, match="Buchstaben"):
        tu(z, 1, art="wort", wort=0, text="X")
    z = tu(z, 1, art="leeren", wort=0)
    assert KREUZWORT.sicht(z, 1).felder[erste] == ""


def test_alles_richtig_ist_geschafft() -> None:
    z = neu()
    for i, w in enumerate(z.woerter):
        z = tu(z, 1 + i % 2, art="wort", wort=i, text=w.wort)
    ergebnis = KREUZWORT.ergebnis(z)
    assert ergebnis is not None and ergebnis.geschafft
    assert all(w.hinweis is not None for w in KREUZWORT.sicht(z, None).woerter)


def test_einzelne_buchstaben_direkt_ins_gitter() -> None:
    z = neu()
    w = z.woerter[0]
    erste, zweite = zellen(w, z.breite)[:2]
    z = tu(z, 1, art="buchstabe", feld=erste, zeichen="x")
    assert (z.felder[erste], z.von[erste]) == ("X", 1)
    z = tu(z, 2, art="buchstabe", feld=zweite, zeichen="Q")
    assert z.von[zweite] == 2
    # Leer heißt: wegradieren - dann gehört das Feld niemandem mehr.
    z = tu(z, 1, art="buchstabe", feld=zweite, zeichen="")
    assert (z.felder[zweite], z.von[zweite]) == ("", 0)
    with pytest.raises(Regelverstoss, match="Buchstabe"):
        tu(z, 1, art="buchstabe", feld=erste, zeichen="1")
    schwarz = next(
        i for i in range(z.breite * z.hoehe) if not any(i in zellen(v, z.breite) for v in z.woerter)
    )
    with pytest.raises(Regelverstoss, match="schwarz"):
        tu(z, 1, art="buchstabe", feld=schwarz, zeichen="A")


def test_ein_fertiges_wort_bleibt_stehen_gleicher_buchstabe_ist_kein_fehler() -> None:
    z = neu()
    w = z.woerter[0]
    z = tu(z, 1, art="wort", wort=0, text=w.wort)
    erste = zellen(w, z.breite)[0]
    # Beim Durchtippen eines kreuzenden Worts derselbe Buchstabe: nichts passiert.
    assert tu(z, 2, art="buchstabe", feld=erste, zeichen=w.wort[0]).felder == z.felder
    with pytest.raises(Regelverstoss, match="fertig"):
        tu(z, 2, art="buchstabe", feld=erste, zeichen="")
