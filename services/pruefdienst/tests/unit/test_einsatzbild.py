"""Die Einsatzübersicht: aus DFBnets Einsatzstatistik wird ein Blatt.

Die Zahlen sind nachgebaut, die Form ist die echte (abgelesen am 06.12.2026):
die Statistik eines Spielers nennt **alle** Spiele seiner Mannschaften, auch
die ohne Einsatz, und trennt Mannschaften gleichen Namens nur über `teamId`.
"""

from __future__ import annotations

import dataclasses
import datetime as dt
from typing import Any

from einsatzbeispiel import (
    OLE,
    SPIEL,
    TINO,
    UE35,
    W1,
    W2,
    W3,
    aufstellung,
    bild,
    dieses,
    einsatz,
    person,
)
from homepi_pruefdienst import einsatzbild


class TestDieSpalten:
    def test_die_hinterlegten_hoeheren_und_die_eigene(self) -> None:
        blatt = bild(aufstellung(OLE), {"p-ole": [dieses(90), einsatz(W2, "11-22", 90)]})

        assert [(m.name, m.hoeher) for m in blatt.mannschaften] == [
            ("SG Weixdorf", True),
            ("SG Weixdorf 2", True),
            ("SG Weixdorf 3", False),
        ]

    def test_ohne_hinterlegte_bleibt_die_eigene(self) -> None:
        blatt = bild(aufstellung(OLE), {"p-ole": [dieses(90)]}, hoehere=())

        assert [m.name for m in blatt.mannschaften] == ["SG Weixdorf 3"]

    def test_die_eigene_steht_nicht_zweimal_da(self) -> None:
        blatt = bild(aufstellung(OLE), {"p-ole": [dieses(90)]}, hoehere=("SG Weixdorf 3",))

        assert [(m.name, m.hoeher) for m in blatt.mannschaften] == [("SG Weixdorf 3", False)]

    def test_die_spielklasse_kommt_aus_der_meisterschaft(self) -> None:
        blatt = bild(
            aufstellung(OLE),
            {
                "p-ole": [
                    dieses(90),
                    einsatz(W2, "08-23", 64, art="Pokal", klasse="Qualifikationsrunde (+3)"),
                    einsatz(W2, "08-30", 50),
                ]
            },
        )

        assert blatt.mannschaften[1].spielklasse == "Stadtliga A"


class TestGleicherNameAndereAltersklasse:
    """Herren, Ü35 und Ü50 heißen bei DFBnet alle "SG Weixdorf"."""

    def test_die_ue35_zaehlt_nicht_als_erste_mannschaft(self) -> None:
        blatt = bild(
            aufstellung(OLE),
            {"p-ole": [dieses(90), einsatz(UE35, "09-04", 70), einsatz(W1, "09-06", 20)]},
        )

        assert blatt.spieler[0].vorher(0) == (1, 20)

    def test_auch_nicht_im_pokal_wo_die_spielklasse_nichts_verraet(self) -> None:
        blatt = bild(
            aufstellung(OLE),
            {
                "p-ole": [
                    dieses(90),
                    einsatz(UE35, "09-04", 70),
                    einsatz(UE35, "09-11", 70, art="Pokal", klasse="Qualifikationsrunde (+1)"),
                ]
            },
        )

        assert blatt.spieler[0].vorher(0) == (0, 0)
        assert blatt.mannschaften[0].pflichtspiele == 0

    def test_sie_steht_als_vermerk_beim_spieler(self) -> None:
        blatt = bild(aufstellung(OLE), {"p-ole": [dieses(90), einsatz(UE35, "09-04", 70)]})

        assert blatt.spieler[0].sonstige == "Ü35: 1"


class TestWasZaehlt:
    def test_freundschaftsspiele_nicht(self) -> None:
        blatt = bild(
            aufstellung(OLE),
            {"p-ole": [dieses(90), einsatz(W2, "07-20", 60, art="Freundschaftsspiel")]},
        )

        assert blatt.spieler[0].vorher(1) == (0, 0)
        assert blatt.mannschaften[1].pflichtspiele == 0

    def test_ohne_minute_kein_einsatz_aber_ein_spiel_der_mannschaft(self) -> None:
        blatt = bild(aufstellung(OLE), {"p-ole": [dieses(90), einsatz(W2, "09-13", 0)]})

        assert blatt.spieler[0].vorher(1) == (0, 0)
        assert blatt.mannschaften[1].pflichtspiele == 1

    def test_nur_was_vor_dem_spiel_lag(self) -> None:
        blatt = bild(
            aufstellung(OLE),
            {"p-ole": [dieses(90), einsatz(W2, "11-22", 90), einsatz(W2, "12-05", 90)]},
        )

        assert blatt.spieler[0].vorher(1) == (1, 90)
        assert blatt.mannschaften[1].pflichtspiele == 1

    def test_die_spiele_einer_mannschaft_kommen_aus_dem_ganzen_kader(self) -> None:
        blatt = bild(
            aufstellung(OLE, TINO),
            {
                "p-ole": [dieses(90), einsatz(W2, "09-13", 90)],
                "p-tino": [dieses(90), einsatz(W2, "09-13", 90), einsatz(W2, "09-20", 0)],
            },
        )

        assert blatt.mannschaften[1].pflichtspiele == 2
        assert blatt.mannschaften[1].pokal == 0

    def test_pokal_wird_getrennt_gezaehlt(self) -> None:
        blatt = bild(
            aufstellung(OLE), {"p-ole": [dieses(90), einsatz(W2, "08-23", 64, art="Pokal")]}
        )

        assert (blatt.mannschaften[1].meisterschaft, blatt.mannschaften[1].pokal) == (0, 1)


class TestDerSpieler:
    def test_die_minuten_in_diesem_spiel(self) -> None:
        blatt = bild(aufstellung(OLE), {"p-ole": [dieses(62)]})

        assert blatt.spieler[0].minuten == 62

    def test_wer_auf_der_bank_blieb_hat_null(self) -> None:
        blatt = bild(aufstellung(bank=(OLE,)), {"p-ole": [dieses(0)]})

        assert blatt.spieler[0].minuten == 0

    def test_kam_seine_statistik_nicht_ist_er_unbekannt_und_nicht_ohne_einsatz(self) -> None:
        blatt = bild(aufstellung(OLE, TINO), {"p-ole": [dieses(90)], "p-tino": None})

        assert [s.unbekannt for s in blatt.spieler] == [False, True]
        assert blatt.spieler[1].minuten is None

    def test_startelf_vor_ersatz_und_darin_nach_nummer(self) -> None:
        dritter = person("p-x", "Max Muster", 2, "1990-01-01")
        blatt = bild(aufstellung(TINO, OLE, bank=(dritter,)), {})

        assert [(s.nummer, s.startelf) for s in blatt.spieler] == [
            (9, True),
            (18, True),
            (2, False),
        ]

    def test_u23_am_ersten_juli(self) -> None:
        genau = person("p-a", "Am Stichtag", 1, "2003-07-01")
        danach = person("p-b", "Tag Danach", 2, "2003-07-02")
        blatt = bild(aufstellung(genau, danach), {})

        assert [s.u23 for s in blatt.spieler] == [False, True]

    def test_im_fruehjahr_gilt_der_erste_juli_des_vorjahres(self) -> None:
        danach = person("p-b", "Tag Danach", 2, "2003-07-02")
        blatt = bild(
            aufstellung(danach), {}, spiel=dataclasses.replace(SPIEL, datum=dt.date(2027, 4, 4))
        )

        assert blatt.spieler[0].u23 is True
        assert blatt.u23_ab == dt.date(2003, 7, 2)


class TestParagraf68:
    def _viele(self, team: str, gespielt: int, gesamt: int) -> list[dict[str, Any]]:
        return [
            einsatz(team, f"{8 + i // 25:02d}-{1 + i % 25:02d}", 90 if i < gespielt else 0)
            for i in range(gesamt)
        ]

    def test_ab_der_haelfte_ist_er_stammspieler(self) -> None:
        blatt = bild(aufstellung(TINO), {"p-tino": [dieses(90), *self._viele(W2, 7, 14)]})

        zeile = blatt.pruefung()[0]
        assert (zeile.mannschaft, zeile.einsaetze, zeile.spiele) == ("SG Weixdorf 2", 7, 14)
        assert zeile.stammspieler == "ja"

    def test_darunter_nicht(self) -> None:
        blatt = bild(aufstellung(TINO), {"p-tino": [dieses(90), *self._viele(W2, 6, 14)]})

        assert blatt.pruefung()[0].stammspieler == "nein"

    def test_vor_dem_fuenften_spiel_gibt_es_keine(self) -> None:
        blatt = bild(aufstellung(TINO), {"p-tino": [dieses(90), *self._viele(W2, 4, 4)]})

        assert blatt.pruefung()[0].stammspieler == "nein"

    def test_u23_wird_als_ausnahme_genannt(self) -> None:
        blatt = bild(aufstellung(OLE), {"p-ole": [dieses(90), *self._viele(W2, 13, 14)]})

        assert blatt.pruefung()[0].stammspieler == "ja – U23, Ausnahme nach § 68 (2) c"
        assert blatt.stammspieler_ohne_ausnahme == 0

    def test_an_den_letzten_vier_spieltagen_nicht_mehr(self) -> None:
        blatt = bild(
            aufstellung(OLE),
            {"p-ole": [dieses(90), *self._viele(W2, 13, 14)]},
            spiel=dataclasses.replace(SPIEL, spieltag="23"),
        )

        assert blatt.pruefung()[0].stammspieler == "ja"
        assert blatt.stammspieler_ohne_ausnahme == 1

    def test_die_wartefrist(self) -> None:
        blatt = bild(
            aufstellung(TINO),
            {"p-tino": [dieses(90), einsatz(W2, "11-24", 90)]},
        )
        assert blatt.pruefung()[0].wartefrist == "nicht eingehalten"

        blatt = bild(aufstellung(TINO), {"p-tino": [dieses(90), einsatz(W2, "11-23", 90)]})
        assert blatt.pruefung()[0].wartefrist == "eingehalten"
        assert blatt.pruefung()[0].tage == 6

    def test_wer_nicht_spielte_steht_nicht_drin(self) -> None:
        blatt = bild(aufstellung(bank=(TINO,)), {"p-tino": [dieses(0), einsatz(W2, "11-24", 90)]})

        assert blatt.pruefung() == ()

    def test_ohne_pokal_gerechnet_aendert_sich_nichts(self) -> None:
        blatt = bild(aufstellung(TINO), {"p-tino": [dieses(90), *self._viele(W2, 6, 14)]})

        assert blatt.ohne_pokal_gleich is True

    def test_ohne_pokal_gerechnet_aendert_sich_etwas(self) -> None:
        pokal = [einsatz(W2, f"10-0{i}", 0, art="Pokal") for i in range(1, 5)]
        blatt = bild(aufstellung(TINO), {"p-tino": [dieses(90), *self._viele(W2, 6, 10), *pokal]})

        assert blatt.pruefung()[0].stammspieler == "nein"
        assert blatt.ohne_pokal_gleich is False


class TestDieWochen:
    def test_davor_und_die_des_spiels(self) -> None:
        blatt = bild(
            aufstellung(OLE),
            {"p-ole": [dieses(90), einsatz(W2, "11-22", 90), einsatz(W1, "11-29", 0)]},
        )

        assert [w.ueberschrift for w in blatt.wochen] == ["16.–22.11.", "23.–29.11."]
        assert blatt.wochen[0].spiele_je_mannschaft[1] == ("So. 22.11., 14:00 Uhr",)
        assert blatt.wochen[1].spiele_je_mannschaft[0] == ("So. 29.11., 14:00 Uhr",)

    def test_die_danach_nur_wenn_dort_etwas_steht(self) -> None:
        blatt = bild(aufstellung(OLE), {"p-ole": [dieses(90), einsatz(W2, "12-05", 90)]})

        assert [w.ueberschrift for w in blatt.wochen][-1] == "30.11.–06.12."

    def test_einsaetze_in_der_woche_danach(self) -> None:
        blatt = bild(
            aufstellung(OLE),
            {"p-ole": [dieses(90), einsatz(W2, "12-05", 90), einsatz(W2, "12-12", 90)]},
        )

        assert blatt.spieler[0].danach(blatt.spiel.datum) == ("SG Weixdorf 2 05.12. 90'",)
        assert blatt.hat_danach is True


def test_die_mannschaft_wird_auch_ohne_eintrag_zum_spiel_gefunden() -> None:
    """Der Bericht ist frisch, und DFBnet führt ihn noch nicht in der Statistik."""
    blatt = bild(aufstellung(OLE), {"p-ole": [einsatz(W3, "11-22", 90), einsatz(W2, "11-15", 9)]})

    assert blatt.spieler[0].vorher(2) == (1, 90)
    assert blatt.spieler[0].vorher(1) == (1, 9)


def test_wochenzahl_fuer_die_saisongrafik() -> None:
    blatt = bild(
        aufstellung(OLE), {"p-ole": [dieses(90), einsatz(W2, "08-23", 9), einsatz(W1, "08-16", 9)]}
    )

    montage = einsatzbild.kalenderwochen(blatt)
    assert montage[0] == dt.date(2026, 8, 10)
    assert montage[-1] == dt.date(2026, 11, 23)
