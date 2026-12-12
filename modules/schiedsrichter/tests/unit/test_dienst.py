"""Reine Fachlogik - keine Datenbank, keine Fixtures, Millisekunden.

Die Rechnung einer Quittung steht hier vollstaendig: Fahrt, Mitfahrer,
Spesen, OePNV-Tarif und die Zuordnung zur Spielklasse.
"""

from __future__ import annotations

import datetime as dt
from decimal import Decimal as D
from typing import Any

import pytest

from homepi_schiedsrichter import dienst
from homepi_schiedsrichter.dienst import (
    Fahrt,
    Saetze,
    UngueltigeQuittung,
    abrechnen,
    euro,
    fahrzeit_ohne_fusswege,
    km_abrechnung,
    oepnv_vorschlag,
    spesen_fuer,
)

SAETZE = Saetze(fahrer_km=D("0.30"), mitfahrer_km=D("0.03"))


def _person(abrechnung: dienst.Abrechnung, rolle: str) -> dienst.Posten:
    return next(p for p in abrechnung.personen if p.rolle == rolle)


# ── Geld ──────────────────────────────────────────────────────────────────


def test_euro_rundet_kaufmaennisch_auf_cent() -> None:
    assert euro(D("1.005")) == D("1.01")
    assert euro(D("1.004")) == D("1.00")


def test_euro_als_text_mit_komma() -> None:
    assert dienst.euro_text(D("1234.5")) == "1.234,50"
    assert dienst.euro_text(D("0")) == "0,00"


# ── Fahrt mit dem Kfz und Mitfahrer ───────────────────────────────────────


def test_beispiel_des_benutzers() -> None:
    """SR faehrt 200 km, SRA1 faehrt 150 km mit, SRA2 faehrt 100 km mit und
    50 km selbst. Die Mitfahrer-km bekommt der Fahrer, das Selbstfahren der,
    der faehrt."""
    ergebnis = abrechnen(
        [
            Fahrt("SR", "kfz", km_selbst=D(200)),
            Fahrt("SRA1", "mitfahrer", mitfahrt_bei="SR", km_mit=D(150)),
            Fahrt("SRA2", "mitfahrer", mitfahrt_bei="SR", km_mit=D(100), km_selbst=D(50)),
        ],
        SAETZE,
    )
    sr = _person(ergebnis, "SR")
    # 200 * 0,30 = 60,00 und (150 + 100) * 0,03 = 7,50
    assert sr.fahrtkosten == D("67.50")
    assert sr.mitfahrer_km == D(250)
    assert sr.mitfahrer_betrag == D("7.50")
    assert _person(ergebnis, "SRA1").fahrtkosten == D("0.00")
    assert _person(ergebnis, "SRA2").fahrtkosten == D("15.00")
    assert ergebnis.gesamt == D("82.50")


def test_kfz_ohne_mitfahrer() -> None:
    ergebnis = abrechnen([Fahrt("SR", "kfz", km_selbst=D("23.4"))], SAETZE)
    assert _person(ergebnis, "SR").fahrtkosten == D("7.02")


def test_oepnv_nimmt_den_fahrpreis() -> None:
    ergebnis = abrechnen([Fahrt("SR", "oepnv", oepnv_betrag=D("7.20"))], SAETZE)
    assert _person(ergebnis, "SR").fahrtkosten == D("7.20")


def test_andere_saetze_gelten() -> None:
    saetze = Saetze(fahrer_km=D("0.35"), mitfahrer_km=D("0.05"))
    ergebnis = abrechnen(
        [
            Fahrt("SR", "kfz", km_selbst=D(10)),
            Fahrt("SRA1", "mitfahrer", mitfahrt_bei="SR", km_mit=D(10)),
        ],
        saetze,
    )
    assert _person(ergebnis, "SR").fahrtkosten == D("4.00")


def test_spesen_kommen_dazu_und_ergeben_die_summen() -> None:
    ergebnis = abrechnen(
        [
            Fahrt("SR", "oepnv", oepnv_betrag=D("7.20"), spesen=D(25)),
            Fahrt("SRA1", "oepnv", oepnv_betrag=D("7.20"), spesen=D(20)),
        ],
        SAETZE,
    )
    assert _person(ergebnis, "SR").gesamt == D("32.20")
    assert _person(ergebnis, "SRA1").gesamt == D("27.20")
    assert ergebnis.gesamt == D("59.40")


def test_fahrtkosten_von_hand_ueberschreiben_die_rechnung() -> None:
    ergebnis = abrechnen(
        [Fahrt("SR", "kfz", km_selbst=D(100), fahrtkosten_von_hand=D("12.34"), spesen=D(25))],
        SAETZE,
    )
    sr = _person(ergebnis, "SR")
    assert sr.fahrtkosten == D("12.34")
    assert sr.von_hand is True
    assert sr.gesamt == D("37.34")


def test_reihenfolge_im_ergebnis_ist_sr_sra1_sra2() -> None:
    ergebnis = abrechnen(
        [Fahrt("SRA2", "oepnv"), Fahrt("SR", "oepnv"), Fahrt("SRA1", "oepnv")], SAETZE
    )
    assert [p.rolle for p in ergebnis.personen] == ["SR", "SRA1", "SRA2"]


def test_ein_mitfahrer_kann_bei_einem_assistenten_mitfahren() -> None:
    ergebnis = abrechnen(
        [
            Fahrt("SR", "oepnv", oepnv_betrag=D("7.20")),
            Fahrt("SRA1", "kfz", km_selbst=D(40)),
            Fahrt("SRA2", "mitfahrer", mitfahrt_bei="SRA1", km_mit=D(40)),
        ],
        SAETZE,
    )
    assert _person(ergebnis, "SRA1").fahrtkosten == D("13.20")


@pytest.mark.parametrize(
    ("fahrten", "grund"),
    [
        ([Fahrt("SR", "mitfahrer", mitfahrt_bei="SR", km_mit=D(1))], "sich selbst"),
        ([Fahrt("SR", "mitfahrer", km_mit=D(1))], "bei wem"),
        (
            [Fahrt("SR", "oepnv"), Fahrt("SRA1", "mitfahrer", mitfahrt_bei="SRA2")],
            "nicht im Gespann",
        ),
        (
            [Fahrt("SR", "oepnv"), Fahrt("SRA1", "mitfahrer", mitfahrt_bei="SR")],
            "fährt nicht selbst",
        ),
        ([Fahrt("SR", "kfz", km_selbst=D(-1))], "negativ"),
        ([Fahrt("SR", "oepnv", spesen=D(-1))], "negativ"),
        ([Fahrt("SR", "oepnv"), Fahrt("SR", "oepnv")], "doppelt"),
        ([Fahrt("XY", "oepnv")], "Rolle"),
        ([Fahrt("SR", "rad")], "Verkehrsmittel"),
    ],
)
def test_ungueltige_quittungen_sagen_warum(fahrten: list[Fahrt], grund: str) -> None:
    with pytest.raises(UngueltigeQuittung, match=grund):
        abrechnen(fahrten, SAETZE)


def test_ein_mitfahrer_bei_einem_mitfahrer_mit_eigener_strecke_ist_erlaubt() -> None:
    """Wer selbst ein Stueck faehrt, kann dort jemanden mitnehmen."""
    ergebnis = abrechnen(
        [
            Fahrt("SR", "kfz", km_selbst=D(100)),
            Fahrt("SRA1", "mitfahrer", mitfahrt_bei="SR", km_mit=D(80), km_selbst=D(20)),
            Fahrt("SRA2", "mitfahrer", mitfahrt_bei="SRA1", km_mit=D(20)),
        ],
        SAETZE,
    )
    assert _person(ergebnis, "SRA1").fahrtkosten == D("6.60")
    assert _person(ergebnis, "SR").fahrtkosten == D("32.40")


# ── Was auf dem Vordruck in der Zeile "Fahrtkosten mit" steht ─────────────


def test_zeile_fuer_kfz_mit_mitfahrern() -> None:
    ergebnis = abrechnen(
        [
            Fahrt("SR", "kfz", km_selbst=D(200)),
            Fahrt("SRA1", "mitfahrer", mitfahrt_bei="SR", km_mit=D(150)),
        ],
        SAETZE,
    )
    sr = _person(ergebnis, "SR")
    assert sr.zeile == ("Pkw", "200 km", "× 0,30 €", "+ 150 km Mitf. × 0,03 €")


def test_zeile_fuer_einen_mitfahrer() -> None:
    ergebnis = abrechnen(
        [
            Fahrt("SR", "kfz", km_selbst=D(200)),
            Fahrt("SRA1", "mitfahrer", mitfahrt_bei="SR", km_mit=D(150)),
        ],
        SAETZE,
    )
    assert _person(ergebnis, "SRA1").zeile == ("Mitfahrer", "bei SR", "150 km", "")


def test_zeile_fuer_einen_mitfahrer_der_auch_faehrt() -> None:
    ergebnis = abrechnen(
        [
            Fahrt("SR", "kfz", km_selbst=D(200)),
            Fahrt("SRA2", "mitfahrer", mitfahrt_bei="SR", km_mit=D(100), km_selbst=D(50)),
        ],
        SAETZE,
    )
    assert _person(ergebnis, "SRA2").zeile == ("Pkw", "50 km", "× 0,30 €", "100 km Mitf. bei SR")


def test_zeile_fuer_oepnv() -> None:
    """Auf dem Vordruck: "Fahrtkosten mit: ÖPNV  2x 3,60 €  7,20 €"."""
    ergebnis = abrechnen(
        [Fahrt("SR", "oepnv", oepnv_betrag=D("7.20"), oepnv_text="2 × Einzelfahrt TZ Dresden")],
        SAETZE,
    )
    assert _person(ergebnis, "SR").zeile == ("ÖPNV", "2x 3,60 €", "7,20 €", "")


def test_zeile_fuer_oepnv_mit_hoeherem_tarif() -> None:
    ergebnis = abrechnen([Fahrt("SR", "oepnv", oepnv_betrag=D("12.60"))], SAETZE)
    assert _person(ergebnis, "SR").zeile == ("ÖPNV", "2x 6,30 €", "12,60 €", "")


def test_km_ohne_nachkommastellen_wenn_ganz() -> None:
    assert dienst.km_text(D("12.0")) == "12 km"
    assert dienst.km_text(D("12.5")) == "12,5 km"


# ── OePNV ─────────────────────────────────────────────────────────────────


def test_fahrzeit_ohne_fusswege_am_anfang_und_ende() -> None:
    abschnitte = [("Footpath", 8), ("Tram", 20), ("Footpath", 3), ("Bus", 15), ("Footpath", 6)]
    # Der Fussweg in der Mitte (Umstieg) zaehlt mit.
    assert fahrzeit_ohne_fusswege(52, abschnitte) == 38


def test_fahrzeit_ohne_abschnitte_ist_die_ganze_dauer() -> None:
    assert fahrzeit_ohne_fusswege(25, []) == 25


def test_fahrzeit_nur_fussweg_ist_null() -> None:
    assert fahrzeit_ohne_fusswege(12, [("Footpath", 12)]) == 0


def test_innerhalb_dresden_unter_einer_stunde() -> None:
    vorschlag = oepnv_vorschlag(zonen=1, minuten=35)
    assert vorschlag.stufe.name == "Einzelfahrt TZ Dresden"
    assert vorschlag.einfach == D("3.60")
    assert vorschlag.betrag == D("7.20")
    assert vorschlag.text == "2 × Einzelfahrt TZ Dresden à 3,60 €"
    assert vorschlag.grund == ""


def test_ueber_eine_stunde_gilt_der_hoehere_tarif() -> None:
    vorschlag = oepnv_vorschlag(zonen=1, minuten=61)
    assert vorschlag.stufe.name == "Einzelfahrt 2 TZ"
    assert vorschlag.betrag == D("12.60")
    assert "60 Minuten" in vorschlag.grund


def test_genau_eine_stunde_bleibt_beim_einfachen_tarif() -> None:
    assert oepnv_vorschlag(zonen=1, minuten=60).stufe.name == "Einzelfahrt TZ Dresden"


def test_ueber_die_zonengrenze_gilt_der_hoehere_tarif() -> None:
    vorschlag = oepnv_vorschlag(zonen=2, minuten=30)
    assert vorschlag.stufe.name == "Einzelfahrt 2 TZ"
    assert "Tarifzone" in vorschlag.grund


def test_lange_fahrt_ueber_zwei_zonen() -> None:
    assert oepnv_vorschlag(zonen=2, minuten=100).stufe.name == "Einzelfahrt 3 TZ"


def test_sehr_weit_ist_verbundraum() -> None:
    assert oepnv_vorschlag(zonen=7, minuten=150).stufe.name == "Einzelfahrt Verbundraum"


def test_jenseits_des_verbundraums_gibt_es_keinen_vorschlag() -> None:
    assert oepnv_vorschlag(zonen=2, minuten=300) is None


# ── Spielklasse: Spesen und Abrechnungsart ────────────────────────────────


@pytest.mark.parametrize(
    ("klasse", "sr", "sra"),
    [
        ("Sparkassenoberliga", 40, 30),
        ("Stadtoberliga Herren", 40, 30),
        ("Stadtliga A", 30, 25),
        ("Stadtliga B", 25, 20),
        ("Stadtliga C", 25, 20),
        ("Stadtklasse", 25, 20),
        ("Stadtliga Frauen", 25, 20),
        ("Stadtliga Senioren Ü35", 25, 20),
        ("Stadtoberliga A-Junioren", 25, 20),
        ("Stadtoberliga B-Junioren", 22, 20),
        ("Stadtliga C-Junioren", 22, 20),
        ("Stadtklasse D-Junioren", 17, 0),
        ("Freizeitliga", 25, 20),
    ],
)
def test_spesen_nach_svfd_tabelle(klasse: str, sr: int, sra: int) -> None:
    satz = spesen_fuer(klasse)
    assert satz is not None
    assert (satz.sr, satz.sra) == (D(sr), D(sra))


def test_unbekannte_spielklasse_hat_keine_spesen() -> None:
    assert spesen_fuer("Landesklasse Mitte") is None
    assert spesen_fuer("") is None


def test_spesen_je_rolle() -> None:
    satz = spesen_fuer("Stadtliga A")
    assert satz is not None
    assert satz.fuer("SR") == D(30)
    assert satz.fuer("SRA1") == D(25)
    assert satz.fuer("SRA2") == D(25)


@pytest.mark.parametrize(
    "text",
    ["Landesklasse Mitte", "Landesfreundschaftsspiele", "Freundschaftsspiel Landesebene"],
)
def test_landesebene_wird_nach_km_abgerechnet(text: str) -> None:
    assert km_abrechnung(text) is True


@pytest.mark.parametrize("text", ["Stadtliga A", "Stadtklasse", "Freundschaftsspiele", ""])
def test_stadtebene_wird_mit_oepnv_abgerechnet(text: str) -> None:
    assert km_abrechnung(text) is False


# ── Verweise zum Nachpruefen ──────────────────────────────────────────────


def test_verweis_auf_google_maps() -> None:
    url = dienst.google_maps_url(
        "Hauptstr. 1, 01067 Dresden", "Wittgensdorfer Str. 5, 01189 Dresden"
    )
    assert url.startswith("https://www.google.com/maps/dir/?api=1&")
    assert "origin=Hauptstr.+1%2C+01067+Dresden" in url
    assert "travelmode=driving" in url


def test_verweis_auf_google_maps_mit_oepnv() -> None:
    assert "travelmode=transit" in dienst.google_maps_url("a", "b", oepnv=True)


def test_adresse_aus_teilen() -> None:
    assert dienst.adresse("Hauptstr. 1", "01067", "Dresden") == "Hauptstr. 1, 01067 Dresden"
    assert dienst.adresse("", "01067", "Dresden") == "01067 Dresden"
    assert dienst.adresse("", "", "") == ""


# ── Antworten der Routendienste lesen ─────────────────────────────────────


def test_km_hin_und_zurueck_auf_ganze_km_aufgerundet() -> None:
    assert dienst.km_hin_und_zurueck(10270) == D(21)
    assert dienst.km_hin_und_zurueck(10000) == D(20)
    assert dienst.km_hin_und_zurueck(0) == D(0)


@pytest.mark.parametrize(
    ("text", "zonen"),
    [("1 Tarifzone", 1), ("2 Tarifzonen", 2), ("Verbundraum", 99), ("", 1)],
)
def test_zonen_aus_dem_vvo_text(text: str, zonen: int) -> None:
    assert dienst.zonen_aus(text) == zonen


def test_vvo_route_wird_zum_vorschlag() -> None:
    route = {
        "Duration": 38,
        "NumberOfFareZones": "1 Tarifzone",
        "Interchanges": 1,
        "PartialRoutes": [
            {"Mot": {"Type": "Tram"}, "Duration": 7},
            {"Mot": {"Type": "Bus"}, "Duration": 20},
            {"Mot": {"Type": "Footpath"}, "Duration": 9},
        ],
    }
    ergebnis = dienst.oepnv_aus_route(route)
    assert ergebnis is not None
    assert ergebnis.minuten == 29
    assert ergebnis.zonen == 1
    assert ergebnis.betrag == D("7.20")


def _halt(ms: int) -> dict[str, str]:
    return {"DepartureTime": f"/Date({ms}-0000)/", "ArrivalTime": f"/Date({ms}-0000)/"}


def _abschnitt(art: str, dauer: int, ab_min: int | None, an_min: int | None) -> dict[str, Any]:
    null = 1_797_139_920_000
    halte = (
        [_halt(null + ab_min * 60_000), _halt(null + an_min * 60_000)]
        if ab_min is not None and an_min is not None
        else []
    )
    return {"Mot": {"Type": art}, "Duration": dauer, "RegularStops": halte}


def test_vvo_fahrzeit_von_der_ersten_abfahrt_bis_zur_letzten_ankunft() -> None:
    """Wie die echte Route Steirische Str. -> Wittgensdorfer Str.: 88 Minuten
    insgesamt, 17 und 10 davon zu Fuss, dazwischen Warten beim Umsteigen und
    vor dem letzten Fussweg. Gefahren wird von 0:17 bis 1:15 - 58 Minuten,
    also der einfache Fahrschein."""
    route = {
        "Duration": 88,
        "NumberOfFareZones": "1 Tarifzone",
        "PartialRoutes": [
            _abschnitt("Footpath", 17, 0, 17),
            _abschnitt("Tram", 6, 17, 23),
            _abschnitt("Tram", 14, 37, 51),
            _abschnitt("Bus", 17, 58, 75),
            _abschnitt("Footpath", 10, 78, 88),
        ],
    }
    ergebnis = dienst.oepnv_aus_route(route)
    assert ergebnis is not None
    assert ergebnis.minuten == 58
    assert ergebnis.betrag == D("7.20")


def test_vvo_fahrzeit_umsteigefussweg_ohne_zeiten_zaehlt_mit() -> None:
    route = {
        "Duration": 60,
        "NumberOfFareZones": "1 Tarifzone",
        "PartialRoutes": [
            _abschnitt("Footpath", 5, 0, 5),
            _abschnitt("Tram", 20, 5, 25),
            _abschnitt("Footpath", 2, None, None),
            _abschnitt("Bus", 20, 30, 50),
            _abschnitt("Footpath", 10, None, None),
        ],
    }
    ergebnis = dienst.oepnv_aus_route(route)
    assert ergebnis is not None
    assert ergebnis.minuten == 45


def test_vvo_route_ohne_dauer_bei_abschnitten() -> None:
    route = {"Duration": 30, "NumberOfFareZones": "2 Tarifzonen", "PartialRoutes": [{"Mot": {}}]}
    ergebnis = dienst.oepnv_aus_route(route)
    assert ergebnis is not None
    assert ergebnis.minuten == 30
    assert ergebnis.stufe.name == "Einzelfahrt 2 TZ"


def test_vvo_kennung_aus_dem_pointfinder() -> None:
    punkte = ["streetID:1500:1:x|a||Wittgensdorfer Straße 1|5652074|4626245|0||"]
    assert dienst.vvo_kennung(punkte) == "streetID:1500:1:x"
    assert dienst.vvo_kennung([]) is None


def test_ankunft_vor_dem_anstoss() -> None:
    """Eine Stunde vor Anstoss steht das Gespann am Platz."""
    assert dienst.ankunft_spaetestens("2026-12-06", "11:00") == "2026-12-06T10:00:00"


def test_ankunft_auch_ohne_fuehrende_null() -> None:
    """DFBnet-Uhrzeiten kommen als "8:45" - das darf die Strecke nicht kippen."""
    assert dienst.ankunft_spaetestens("2026-12-13", "8:45") == "2026-12-13T07:45:00"


# ── Kleinigkeiten fuer Vorgaben und Datei ─────────────────────────────────


def test_fahrplantag_fuer_vergangene_spiele_ist_der_naechste_gleiche_wochentag() -> None:
    heute = dt.date(2026, 12, 9)  # Mittwoch
    assert dienst.fahrplan_tag(dt.date(2026, 12, 6), heute) == dt.date(2026, 12, 13)
    assert dienst.fahrplan_tag(dt.date(2026, 12, 13), heute) == dt.date(2026, 12, 13)
    assert dienst.fahrplan_tag(dt.date(2026, 12, 2), heute) == dt.date(2026, 12, 9)


def test_ort_und_datum() -> None:
    assert dienst.ort_und_datum("Dresden", dt.date(2026, 12, 6)) == "Dresden, 06.12.2026"
    assert dienst.ort_und_datum("", dt.date(2026, 12, 6)) == "06.12.2026"


def test_dateiname_ohne_verbotene_zeichen() -> None:
    name = dienst.dateiname(dt.date(2026, 12, 6), "SG Gebergrund/Goppeln", 'Dresdner SC "2"')
    assert name == "SR-Quittung 2026-12-06 SG Gebergrund Goppeln - Dresdner SC 2.pdf"


def test_wohnort_aus_plz_und_ort() -> None:
    assert dienst.wohnort("01067", "Dresden") == "01067 Dresden"
