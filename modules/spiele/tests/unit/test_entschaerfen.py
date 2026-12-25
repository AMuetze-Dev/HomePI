"""Entschärfen: getrenntes Wissen, Module, Fehler, Uhr."""

from __future__ import annotations

import datetime as dt
import random

import pytest

from homepi_spiele.regeln import Regelverstoss
from homepi_spiele.regeln.entschaerfen import (
    ENTSCHAERFEN,
    FEHLER,
    MINUTEN,
    BombenZustand,
    richtiger_draht,
)

ANFANG = dt.datetime(2026, 12, 25, 20, 0, tzinfo=dt.UTC)


def neu(seed: int = 1) -> BombenZustand:
    return ENTSCHAERFEN.neu(1, random.Random(seed))


def tu(z: BombenZustand, sitz: int, sekunden: float = 10, **zug: object) -> BombenZustand:
    jetzt = ANFANG + dt.timedelta(seconds=sekunden)
    return ENTSCHAERFEN.ziehen(z, sitz, {**zug, "jetzt": jetzt.isoformat()}, random.Random(1))


def gestartet(seed: int = 1) -> BombenZustand:
    return tu(neu(seed), 2, 0, art="start")


def modul(z: BombenZustand, art: str) -> int:
    return next(i for i, m in enumerate(z.module) if m.art == art)


def loese(z: BombenZustand, i: int, sekunden: float = 10) -> BombenZustand:
    m = z.module[i]
    if m.art == "draehte":
        return tu(
            z,
            1,
            sekunden,
            art="schneiden",
            modul=i,
            draht=richtiger_draht(m.draehte, z.seriennummer),
        )
    if m.art == "wort":
        return tu(z, 1, sekunden, art="einstellen", modul=i, zahl=z.woerter[m.wort or ""])
    gerade = int(z.seriennummer[-1]) % 2 == 0
    stellung = z.muster[m.lampe or ""][0 if gerade else 1]
    return tu(z, 1, sekunden, art="schalten", modul=i, stellung=stellung)


@pytest.mark.parametrize(
    ("draehte", "serie", "richtig"),
    [
        (["rot", "blau", "gelb"], "AB1", 1),
        (["rot", "blau", "rot"], "AB1", 1),
        (["gelb", "gelb", "gelb"], "AB1", 0),
        (["schwarz", "gelb", "rot", "blau"], "AB1", 1),
        (["schwarz", "rot", "rot", "blau"], "AB1", 3),
        (["rot", "rot", "blau", "rot"], "AB1", 1),
        (["rot", "blau", "blau", "gelb", "weiß"], "AB2", 3),
        (["rot", "blau", "blau", "gelb", "weiß"], "AB3", 1),
        (["rot", "rot", "blau", "gelb", "weiß"], "AB3", 2),
        (["rot", "blau", "gelb", "rot", "blau", "schwarz"], "AB3", 4),
        (["schwarz", "weiß", "schwarz", "rot", "blau", "gelb"], "AB3", 2),
        (["schwarz", "weiß", "rot", "rot", "blau", "gelb"], "AB3", 5),
    ],
)
def test_der_richtige_draht(draehte: list[str], serie: str, richtig: int) -> None:
    assert richtiger_draht(draehte, serie) == richtig


def test_das_geraet_sieht_das_geraet_das_handbuch_das_handbuch() -> None:
    z = neu()
    geraet = ENTSCHAERFEN.sicht(z, 1)
    handbuch = ENTSCHAERFEN.sicht(z, 2)
    tafel = ENTSCHAERFEN.sicht(z, None)
    assert geraet.rolle == "geraet" and geraet.seriennummer and geraet.handbuch is None
    assert any(m.draehte for m in geraet.module)
    assert handbuch.rolle == "handbuch" and handbuch.seriennummer is None
    assert handbuch.handbuch is not None
    assert not any(m.draehte or m.wort or m.lampe for m in handbuch.module)
    assert tafel.handbuch is None and tafel.seriennummer is None


def test_erst_starten_und_nur_das_geraet_arbeitet_am_geraet() -> None:
    z = neu()
    with pytest.raises(Regelverstoss, match="starten"):
        loese(z, 0)
    z = gestartet()
    with pytest.raises(Regelverstoss, match="Gerät"):
        tu(z, 2, art="schneiden", modul=modul(z, "draehte"), draht=0)


def test_alle_module_geloest_heisst_entschaerft() -> None:
    z = gestartet(3)
    for i in range(len(z.module)):
        z = loese(z, i, sekunden=30 * (i + 1))
    ergebnis = ENTSCHAERFEN.ergebnis(z)
    assert ergebnis is not None and ergebnis.geschafft
    assert ergebnis.grund == "Entschärft nach 1:30"


def test_drei_fehler_und_es_knallt() -> None:
    z = gestartet(4)
    i = modul(z, "wort")
    falsch = (z.woerter[z.module[i].wort or ""] + 1) % 10
    for _ in range(FEHLER):
        z = tu(z, 1, art="einstellen", modul=i, zahl=falsch)
    assert z.fehler == FEHLER
    ergebnis = ENTSCHAERFEN.ergebnis(z)
    assert ergebnis is not None and not ergebnis.geschafft
    assert "Fehler" in ergebnis.grund


def test_nach_der_zeit_zaehlt_kein_zug_mehr() -> None:
    z = gestartet(5)
    with pytest.raises(Regelverstoss, match="Uhr"):
        tu(z, 2, 60, art="zeit")
    z = loese(z, 0, sekunden=MINUTEN * 60 + 1)
    assert not z.module[0].geloest
    ergebnis = ENTSCHAERFEN.ergebnis(z)
    assert ergebnis is not None and ergebnis.grund == "Die Zeit ist um"


def test_aufloesen_zeigt_beiden_alles() -> None:
    z = ENTSCHAERFEN.aufloesen(gestartet(6))
    handbuch = ENTSCHAERFEN.sicht(z, 2)
    assert handbuch.seriennummer is not None
    assert handbuch.loesung is not None and len(handbuch.loesung) == len(z.module)
