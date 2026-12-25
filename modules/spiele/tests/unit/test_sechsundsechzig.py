"""Sechsundsechzig: Stiche, Trumpf, Melden, Farbzwang, Runden und Punkte."""

from __future__ import annotations

import random

import pytest

from homepi_spiele.regeln import Regelverstoss
from homepi_spiele.regeln.sechsundsechzig import SECHSUNDSECHZIG, SechsZustand


def neu(beginner: int = 1) -> SechsZustand:
    return SECHSUNDSECHZIG.neu(beginner, random.Random(6))


def lage(
    h1: list[str],
    h2: list[str],
    trumpf: str = "herz-9",
    talon: list[str] | None = None,
    dran: int = 1,
) -> SechsZustand:
    z = neu(dran)
    z.haende = [h1, h2]
    z.trumpfkarte = trumpf
    z.trumpf = trumpf.split("-")[0]
    z.talon = talon if talon is not None else ["kreuz-9", "kreuz-B"]
    z.dran = dran
    z.ausspieler = dran
    z.stich = []
    return z


def leg(z: SechsZustand, sitz: int, karte: str) -> SechsZustand:
    return SECHSUNDSECHZIG.ziehen(z, sitz, {"art": "legen", "karte": karte}, random.Random(1))


def test_austeilen() -> None:
    z = neu()
    assert [len(h) for h in z.haende] == [6, 6]
    assert z.trumpfkarte is not None
    assert len(z.talon) == 24 - 12 - 1


def test_hoehere_karte_der_farbe_sticht_und_zieht_zuerst() -> None:
    z = lage(["pik-10", "karo-9"], ["pik-K", "karo-A"], talon=["kreuz-B"])
    z = leg(z, 1, "pik-10")
    assert z.dran == 2
    z = leg(z, 2, "pik-K")
    assert z.punkte == [14, 0]
    assert z.dran == 1
    # Gewinner zieht zuerst die oberste Karte, der andere die Trumpfkarte.
    assert "kreuz-B" in z.haende[0]
    assert "herz-9" in z.haende[1]
    assert z.trumpfkarte is None


def test_trumpf_sticht_und_ohne_farbzwang_solange_der_talon_offen_ist() -> None:
    z = lage(["pik-A", "karo-9"], ["herz-B", "pik-9"], talon=["kreuz-9", "kreuz-B", "kreuz-D"])
    z = leg(z, 1, "pik-A")
    z = leg(z, 2, "herz-B")
    assert z.punkte == [0, 13]
    assert z.dran == 2


def test_nach_dem_talon_gilt_farbzwang_und_stichzwang() -> None:
    z = lage(["pik-10", "karo-9"], ["pik-K", "pik-A", "herz-9"], talon=[])
    z.trumpfkarte = None
    z = leg(z, 1, "pik-10")
    with pytest.raises(Regelverstoss, match="bedienen"):
        leg(z, 2, "herz-9")
    with pytest.raises(Regelverstoss, match="stechen"):
        leg(z, 2, "pik-K")
    z = leg(z, 2, "pik-A")
    assert z.punkte == [0, 21]


def test_koenig_und_dame_melden_beim_ausspielen() -> None:
    z = lage(["karo-K", "karo-D", "pik-9"], ["karo-A", "pik-A"])
    z.stiche = [1, 0]
    z = leg(z, 1, "karo-K")
    assert z.punkte == [20, 0]
    assert z.meldungen == [(1, "karo", 20)]


def test_eine_meldung_zaehlt_erst_mit_dem_ersten_stich() -> None:
    z = lage(["herz-K", "herz-D", "pik-9"], ["pik-A", "karo-A"])
    z = leg(z, 1, "herz-K")
    assert z.punkte == [0, 0]
    assert z.gemeldet == [40, 0]
    z = leg(z, 2, "pik-A")  # Platz 2 sticht nicht: Herz ist Trumpf
    assert z.punkte == [55, 0]
    assert z.gemeldet == [0, 0]


def test_trumpf_neun_gegen_die_trumpfkarte_tauschen() -> None:
    z = lage(
        ["herz-9", "pik-9"], ["pik-A"], trumpf="herz-A", talon=["kreuz-9", "kreuz-B", "kreuz-D"]
    )
    z = SECHSUNDSECHZIG.ziehen(z, 1, {"art": "tauschen"}, random.Random(1))
    assert "herz-A" in z.haende[0]
    assert z.trumpfkarte == "herz-9"


def test_wer_66_erreicht_gewinnt_die_runde_mit_punkten() -> None:
    z = lage(["pik-A", "karo-9"], ["pik-10", "karo-A"])
    z.punkte = [50, 40]
    z.stiche = [2, 1]
    z = leg(z, 1, "pik-A")
    z = leg(z, 2, "pik-10")
    assert z.phase == "auswertung"
    assert z.spielpunkte == [1, 0]
    assert z.rundensieger == 1


def test_schneider_und_schwarz() -> None:
    z = lage(["pik-A", "karo-9"], ["pik-10", "karo-A"])
    z.punkte = [50, 0]
    z.stiche = [3, 0]
    z = leg(z, 1, "pik-A")
    z = leg(z, 2, "pik-10")
    assert z.spielpunkte == [3, 0]


def test_sieben_spielpunkte_gewinnen_die_partie() -> None:
    z = lage(["pik-A", "karo-9"], ["pik-10", "karo-A"])
    z.punkte = [50, 40]
    z.stiche = [3, 3]
    z.spielpunkte = [6, 2]
    z = leg(z, 1, "pik-A")
    z = leg(z, 2, "pik-10")
    ergebnis = SECHSUNDSECHZIG.ergebnis(z)
    assert ergebnis is not None and ergebnis.gewinner == 1


def test_naechste_runde() -> None:
    z = lage(["pik-A", "karo-9"], ["pik-10", "karo-A"])
    z.punkte = [50, 40]
    z.stiche = [3, 3]
    z = leg(z, 1, "pik-A")
    z = leg(z, 2, "pik-10")
    z = SECHSUNDSECHZIG.ziehen(z, 2, {"art": "weiter"}, random.Random(3))
    assert z.phase == "spiel"
    assert z.punkte == [0, 0]
    assert [len(h) for h in z.haende] == [6, 6]


def test_letzter_stich_entscheidet_wenn_keiner_66_hat() -> None:
    z = lage(["pik-A"], ["pik-10"], talon=[])
    z.trumpfkarte = None
    z.punkte = [30, 40]
    z.stiche = [2, 3]
    z = leg(z, 1, "pik-A")
    z = leg(z, 2, "pik-10")
    assert z.phase == "auswertung"
    assert z.rundensieger == 1


def test_sicht_verbirgt_die_andere_hand() -> None:
    z = lage(["pik-A"], ["pik-10"])
    assert SECHSUNDSECHZIG.sicht(z, 1).hand == ["pik-A"]
    assert SECHSUNDSECHZIG.sicht(z, None).hand is None
    assert SECHSUNDSECHZIG.sicht(z, 1).karten == [1, 1]
