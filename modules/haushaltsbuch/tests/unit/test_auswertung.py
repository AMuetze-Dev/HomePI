"""Vorschläge, Jahr und Statistik aus Buchungen - ohne Datenbank."""

from __future__ import annotations

import datetime as dt
import uuid
from decimal import Decimal

import pytest

from homepi_haushaltsbuch import auswertung
from homepi_haushaltsbuch.abgleich import Art, BuchungSicht
from homepi_haushaltsbuch.dienst import KategorieSicht, PostenSicht
from homepi_haushaltsbuch.schemas import PostenAendern, PostenAnlegen

KONTO = uuid.uuid4()
BANK = uuid.uuid4()
ESSEN = KategorieSicht(uuid.uuid4(), "Essen", False)
WOHNEN = KategorieSicht(uuid.uuid4(), "Wohnen", False)
ENERGIE = KategorieSicht(uuid.uuid4(), "Energie", False)
SPAREN = KategorieSicht(uuid.uuid4(), "Sparen", True)
KATEGORIEN = (ESSEN, WOHNEN, ENERGIE, SPAREN)


def posten(
    name: str,
    betrag: str,
    *,
    art: str = "ausgabe",
    intervall: int = 1,
    kategorie: KategorieSicht = WOHNEN,
    aktiv: bool = True,
) -> PostenSicht:
    return PostenSicht(
        id=uuid.uuid4(),
        name=name,
        art=art,
        betrag=Decimal(betrag),
        intervall_monate=intervall,
        faelligkeitsmonat=1,
        abbuchungstag=None,
        konto_id=KONTO,
        kategorie_id=kategorie.id,
        variabel=False,
        aktiv=aktiv,
    )


def b(
    tag: dt.date,
    betrag: str,
    name: str = "",
    *,
    kategorie: KategorieSicht | None = None,
    posten_id: uuid.UUID | None = None,
    art: Art = Art.REGEL,
    glaeubiger: str = "",
    iban: str = "",
) -> BuchungSicht:
    return BuchungSicht(
        id=uuid.uuid4(),
        bankkonto_id=BANK,
        tag=tag,
        betrag=Decimal(betrag),
        name=name,
        zuordnung=art,
        kategorie_id=kategorie.id if kategorie else None,
        posten_id=posten_id,
        iban=iban,
        glaeubiger_id=glaeubiger,
    )


def monatlich(
    betraege: list[str],
    name: str,
    *,
    start: tuple[int, int] = (2026, 8),
    tag: int = 3,
    **weiter: object,
) -> list[BuchungSicht]:
    jahr, monat = start
    ergebnis = []
    for betrag in betraege:
        ergebnis.append(b(dt.date(jahr, monat, tag), betrag, name, **weiter))  # type: ignore[arg-type]
        jahr, monat = (jahr + 1, 1) if monat == 12 else (jahr, monat + 1)
    return ergebnis


def vorschlaege(
    buchungen: list[BuchungSicht],
    bestehende: tuple[PostenSicht, ...] = (),
    ignoriert: frozenset[str] = frozenset(),
) -> list[auswertung.Vorschlag]:
    return auswertung.vorschlaege(buchungen, bestehende, KATEGORIEN, ignoriert)


# ------------------------------------------------------------ Vorschläge


def test_monatliche_lastschrift_wird_als_neuer_posten_vorgeschlagen() -> None:
    buchungen = monatlich(["-12.99"] * 4, "Streamingdienst", glaeubiger="DE12ZZZ9")

    (v,) = vorschlaege(buchungen)

    assert (v.art, v.name, v.richtung, v.intervall_monate) == (
        "neu",
        "Streamingdienst",
        "ausgabe",
        1,
    )
    assert v.betrag == Decimal("12.99")
    assert v.abbuchungstag == 3
    assert v.abstand_tage == 31 or v.abstand_tage == 30
    assert v.streuung == 0
    assert (v.merkmal_feld, v.merkmal) == ("glaeubiger", "DE12ZZZ9")
    assert v.bankkonto_id == BANK
    assert len(v.belege) == 4
    assert "4 Buchungen" in v.begruendung
    assert "€" not in v.begruendung


def test_unregelmaessige_einkaeufe_ergeben_keinen_vorschlag() -> None:
    tage = [dt.date(2026, 11, t) for t in (2, 5, 6, 13, 21, 30)]
    buchungen = [b(t, "-43.10", "REWE Markt") for t in tage]

    assert vorschlaege(buchungen) == []


def test_zwei_buchungen_reichen_nur_bei_jaehrlichem_rhythmus() -> None:
    jaehrlich = [
        b(dt.date(2025, 1, 15), "-486.20", "HUK-COBURG", iban="DE11"),
        b(dt.date(2026, 1, 14), "-486.20", "HUK-COBURG", iban="DE11"),
    ]
    monatlich_zwei = monatlich(["-9.99"] * 2, "Musik", start=(2026, 10))

    (v,) = vorschlaege(jaehrlich + monatlich_zwei + [b(dt.date(2026, 12, 1), "-5", "x")])

    assert (v.name, v.intervall_monate, v.faelligkeitsmonat) == ("HUK-COBURG", 12, 1)
    assert v.monatsrate == Decimal("40.52")
    assert (v.merkmal_feld, v.merkmal) == ("iban", "DE11")


def test_schwankender_betrag_ist_kein_fester_posten() -> None:
    buchungen = monatlich(["-50.00", "-58.00", "-50.00"], "Handyvertrag")

    assert vorschlaege(buchungen) == []


def test_energie_darf_staerker_schwanken() -> None:
    buchungen = monatlich(["-110.00", "-122.00", "-115.00"], "Stadtwerke", kategorie=ENERGIE)

    (v,) = vorschlaege(buchungen)

    assert v.betrag == Decimal("115.00")
    assert v.streuung == 6


def test_einnahmen_werden_als_einnahme_vorgeschlagen() -> None:
    buchungen = monatlich(["2400.00"] * 3, "Arbeitgeber GmbH", tag=28)

    (v,) = vorschlaege(buchungen)

    assert v.richtung == "einnahme"


def test_vorschlag_nur_wenn_die_letzte_buchung_noch_aktuell_ist() -> None:
    alt = monatlich(["-7.99"] * 3, "Altes Abo", start=(2026, 1))
    aktuell = [b(dt.date(2026, 12, 10), "-1.00", "Bäcker")]

    assert vorschlaege(alt + aktuell) == []


def test_kein_neuer_vorschlag_wenn_ein_passender_posten_schon_da_ist() -> None:
    vorhanden = posten("Streaming", "12.99")
    buchungen = monatlich(["-12.99"] * 4, "Streamingdienst")

    assert vorschlaege(buchungen, (vorhanden,)) == []


def test_geaenderter_betrag_eines_zugeordneten_postens() -> None:
    miete = posten("Miete", "1200.00")
    buchungen = monatlich(
        ["-1200.00", "-1200.00", "-1260.00"], "Hausverwaltung", posten_id=miete.id, kategorie=WOHNEN
    )

    (v,) = vorschlaege(buchungen, (miete,))

    assert (v.art, v.posten_id, v.betrag, v.bisher, v.abweichung) == (
        "geaendert",
        miete.id,
        Decimal("1260.00"),
        Decimal("1200.00"),
        5,
    )


def test_entfallener_posten_wenn_zwei_rhythmen_fehlen() -> None:
    abo = posten("Zeitschrift", "8.50")
    alt = monatlich(["-8.50"] * 3, "Verlag", start=(2026, 6), posten_id=abo.id)
    spaeter = [b(dt.date(2026, 12, 10), "-1.00", "Bäcker")]

    (v,) = vorschlaege(alt + spaeter, (abo,))

    assert (v.art, v.posten_id, v.bisher) == ("entfallen", abo.id, Decimal("8.50"))
    assert v.belege[-1].tag == dt.date(2026, 8, 3)


def test_ein_posten_ohne_je_eine_buchung_entfaellt_nicht() -> None:
    nie_gebucht = posten("Bar bezahlt", "30.00")

    assert vorschlaege([b(dt.date(2026, 12, 10), "-1.00", "Bäcker")], (nie_gebucht,)) == []


def test_ignorierter_vorschlag_bleibt_weg_und_sein_schluessel_ist_stabil() -> None:
    buchungen = monatlich(["-12.99"] * 4, "Streamingdienst", glaeubiger="DE12ZZZ9")
    (erst,) = vorschlaege(buchungen)
    (noch_einmal,) = vorschlaege(list(reversed(buchungen)))

    assert erst.schluessel == noch_einmal.schluessel
    assert len(erst.schluessel) <= 40
    assert vorschlaege(buchungen, ignoriert=frozenset({erst.schluessel})) == []


def test_umbuchungen_ergeben_keine_vorschlaege() -> None:
    buchungen = monatlich(["-500.00"] * 4, "Eigenes Depot", art=Art.UMBUCHUNG)

    assert vorschlaege(buchungen) == []


def test_annehmen_eines_neuen_postens_braucht_ein_konto() -> None:
    (v,) = vorschlaege(monatlich(["-12.99"] * 4, "Streamingdienst"))

    with pytest.raises(auswertung.KontoFehlt):
        auswertung.annahme(v, None, None, None)

    daten = auswertung.annahme(v, KONTO, ESSEN.id, "Film")
    assert isinstance(daten, PostenAnlegen)
    assert (daten.name, daten.art, daten.betrag, daten.konto_id, daten.kategorie_id) == (
        "Film",
        "ausgabe",
        Decimal("12.99"),
        KONTO,
        ESSEN.id,
    )
    assert (daten.intervall_monate, daten.abbuchungstag) == (1, 3)


def test_annehmen_aendert_betrag_oder_legt_still() -> None:
    miete = posten("Miete", "1200.00")
    abo = posten("Zeitschrift", "8.50")
    buchungen = monatlich(["-1200.00", "-1200.00", "-1260.00"], "HV", posten_id=miete.id)
    buchungen += monatlich(["-8.50"] * 3, "Verlag", start=(2026, 4), posten_id=abo.id)
    geaendert, entfallen = sorted(vorschlaege(buchungen, (miete, abo)), key=lambda v: v.art)[::-1]

    assert auswertung.annahme(geaendert, None, None, None) == PostenAendern(
        betrag=Decimal("1260.00")
    )
    assert auswertung.annahme(entfallen, None, None, None) == PostenAendern(aktiv=False)


def test_regel_fuer_einen_angenommenen_vorschlag() -> None:
    (v,) = vorschlaege(monatlich(["-12.99"] * 4, "Streamingdienst", glaeubiger="DE12ZZZ9"))
    neu = uuid.uuid4()

    regel = auswertung.regel_fuer(v, neu, ESSEN.id)

    assert (regel.feld, regel.muster, regel.posten_id, regel.kategorie_id) == (
        "glaeubiger",
        "DE12ZZZ9",
        neu,
        ESSEN.id,
    )


def test_vorschlaege_ohne_zahlen() -> None:
    (v,) = auswertung.vorschlaege_ohne_zahlen(vorschlaege(monatlich(["-12.99"] * 4, "Abo")))

    assert (v.betrag, v.bisher, v.monatsrate) == (None, None, None)
    assert all(beleg.betrag is None for beleg in v.belege)


# ------------------------------------------------------------------ Jahr


def test_jahr_summiert_je_monat_ohne_umbuchungen() -> None:
    miete = posten("Miete", "1200")
    buchungen = [
        b(dt.date(2026, 3, 1), "3000.00", "Gehalt"),
        b(dt.date(2026, 3, 2), "-1200.00", "HV", posten_id=miete.id, kategorie=WOHNEN),
        b(dt.date(2026, 3, 5), "-80.00", "REWE", kategorie=ESSEN),
        b(dt.date(2026, 3, 6), "-300.00", "Sparplan", kategorie=SPAREN),
        b(dt.date(2026, 3, 7), "-999.00", "Eigenes Konto", art=Art.UMBUCHUNG),
    ]

    stand = auswertung.jahresstand(2026, buchungen, {}, KATEGORIEN)

    maerz = stand.monate[2]
    assert (maerz.einnahmen, maerz.ausgaben, maerz.feste, maerz.alltag, maerz.sparen) == (
        Decimal("3000.00"),
        Decimal("1580.00"),
        Decimal("1200.00"),
        Decimal("380.00"),
        Decimal("300.00"),
    )
    assert maerz.ausgabenquote == 53
    assert stand.monate[0].hat_buchungen is False
    assert stand.monate_mit_buchungen == 1
    assert (stand.sparquote, stand.fixkostenquote) == (10, 40)


def test_heatmap_zeigt_die_ausschoepfung_des_budgets() -> None:
    buchungen = [
        b(dt.date(2026, 1, 5), "-300.00", kategorie=ESSEN),
        b(dt.date(2026, 2, 5), "-480.00", kategorie=ESSEN),
        b(dt.date(2026, 2, 6), "-20.00", kategorie=WOHNEN),
    ]

    stand = auswertung.jahresstand(2026, buchungen, {ESSEN.id: Decimal("400")}, KATEGORIEN)

    essen = next(z for z in stand.heatmap if z.name == "Essen")
    wohnen = next(z for z in stand.heatmap if z.name == "Wohnen")
    assert essen.anteil[:3] == [75, 120, None]
    assert essen.ist[1] == Decimal("480.00")
    assert wohnen.anteil[1] is None
    assert wohnen.ist[1] == Decimal("20.00")


def test_vorjahr_wird_nur_ueber_gemeinsame_monate_verglichen() -> None:
    buchungen = [
        b(dt.date(2025, 1, 5), "-100.00", kategorie=ESSEN),
        b(dt.date(2025, 2, 5), "-100.00", kategorie=ESSEN),
        b(dt.date(2025, 9, 5), "-900.00", kategorie=ESSEN),
        b(dt.date(2026, 1, 5), "-110.00", kategorie=ESSEN),
        b(dt.date(2026, 2, 5), "-110.00", kategorie=ESSEN),
    ]

    stand = auswertung.jahresstand(2026, buchungen, {}, KATEGORIEN)

    assert stand.vorjahr_ausgaben == Decimal("200.00")
    assert stand.veraenderung_ausgaben == 10
    assert stand.monate[0].vorjahr_ausgaben == Decimal("100.00")


def test_jahr_ohne_zahlen_behaelt_die_quoten() -> None:
    buchungen = [
        b(dt.date(2026, 3, 1), "1000.00"),
        b(dt.date(2026, 3, 6), "-100.00", kategorie=ESSEN),
    ]
    stand = auswertung.jahr_ohne_zahlen(
        auswertung.jahresstand(2026, buchungen, {ESSEN.id: Decimal("200")}, KATEGORIEN)
    )

    assert stand.zahlen is False
    assert (stand.einnahmen, stand.ausgaben, stand.monate[2].alltag) == (None, None, None)
    essen = next(z for z in stand.heatmap if z.name == "Essen")
    assert essen.anteil[2] == 50
    assert essen.ist[2] is None and essen.budget is None


# ------------------------------------------------------------- Statistik

HEUTE = dt.date(2026, 12, 17)


def test_statistik_je_kategorie_ueber_volle_monate() -> None:
    werte = ["100", "120", "80", "100", "300"]
    buchungen = monatlich([f"-{w}" for w in werte], "", start=(2026, 7), kategorie=ESSEN)
    buchungen.append(b(dt.date(2026, 12, 2), "-999.00", kategorie=ESSEN))  # laufender Monat

    stat = auswertung.statistik(HEUTE, buchungen, {}, KATEGORIEN, ())

    essen = next(k for k in stat.kategorien if k.name == "Essen")
    assert (essen.monate, essen.median, essen.p90, essen.maximum) == (
        5,
        Decimal("100.00"),
        Decimal("300.00"),
        Decimal("300.00"),
    )
    assert essen.schwankung == 58
    assert (stat.von, stat.bis) == (dt.date(2026, 7, 1), dt.date(2026, 11, 30))


def test_wochentage_verteilen_den_alltag() -> None:
    buchungen = [
        b(dt.date(2026, 11, 2), "-30.00", kategorie=ESSEN),  # Montag
        b(dt.date(2026, 11, 7), "-70.00", kategorie=ESSEN),  # Samstag
    ]

    stat = auswertung.statistik(HEUTE, buchungen, {}, KATEGORIEN, ())

    assert [w.name for w in stat.wochentage][:2] == ["Montag", "Dienstag"]
    assert (stat.wochentage[0].anteil, stat.wochentage[5].anteil, stat.wochentage[5].anzahl) == (
        30,
        70,
        1,
    )


def test_fixkostenquote_je_monat() -> None:
    miete = posten("Miete", "1000")
    buchungen = [
        b(dt.date(2026, 10, 1), "4000.00"),
        b(dt.date(2026, 10, 2), "-1000.00", posten_id=miete.id),
        b(dt.date(2026, 11, 2), "-1000.00", posten_id=miete.id),
    ]

    stat = auswertung.statistik(HEUTE, buchungen, {}, KATEGORIEN, ())

    assert [(q.monat, q.fixkostenquote) for q in stat.fixkosten] == [(10, 25), (11, None)]


def test_auffaellig_ueber_dem_budget() -> None:
    buchungen = [b(dt.date(2026, 12, 3), "-450.00", kategorie=ESSEN)]

    stat = auswertung.statistik(HEUTE, buchungen, {ESSEN.id: Decimal("400")}, KATEGORIEN, ())

    (a,) = stat.auffaellig
    assert (a.art, a.kategorie_id, a.wert) == ("budget", ESSEN.id, 113)
    assert "110 %" in a.regel


def test_auffaellig_drei_monate_ueber_dem_halbjahresmittel() -> None:
    werte = ["100"] * 6 + ["115", "112", "120"]
    buchungen = monatlich([f"-{w}" for w in werte], "", start=(2026, 3), kategorie=ESSEN)

    stat = auswertung.statistik(HEUTE, buchungen, {}, KATEGORIEN, ())

    (a,) = [x for x in stat.auffaellig if x.art == "trend"]
    assert a.kategorie_id == ESSEN.id
    assert "8 %" in a.regel


def test_kein_trend_wenn_ein_monat_im_rahmen_bleibt() -> None:
    werte = ["100"] * 6 + ["115", "105", "120"]
    buchungen = monatlich([f"-{w}" for w in werte], "", start=(2026, 3), kategorie=ESSEN)

    stat = auswertung.statistik(HEUTE, buchungen, {}, KATEGORIEN, ())

    assert [x for x in stat.auffaellig if x.art == "trend"] == []


def test_auffaellig_einzelbuchung_ueber_dem_dreifachen_median() -> None:
    gewoehnlich = monatlich(["-40"] * 5, "REWE", start=(2026, 6), kategorie=ESSEN)
    ausreisser = b(dt.date(2026, 12, 4), "-150.00", "Feinkost", kategorie=ESSEN)

    stat = auswertung.statistik(HEUTE, [*gewoehnlich, ausreisser], {}, KATEGORIEN, ())

    (a,) = [x for x in stat.auffaellig if x.art == "einzel"]
    assert (a.buchung_id, a.betrag) == (ausreisser.id, Decimal("150.00"))
    assert "Feinkost" in a.titel


def test_auffaellig_posten_weicht_vom_plan_ab() -> None:
    strom = posten("Strom", "100", kategorie=ENERGIE)
    buchungen = [b(dt.date(2026, 12, 5), "-112.00", "Stadtwerke", posten_id=strom.id)]

    stat = auswertung.statistik(HEUTE, buchungen, {}, KATEGORIEN, (strom,))

    (a,) = [x for x in stat.auffaellig if x.art == "posten"]
    assert (a.posten_id, a.wert) == (strom.id, 12)


def test_statistik_ohne_zahlen() -> None:
    buchungen = [
        b(dt.date(2026, 11, 3), "-450.00", kategorie=ESSEN),
        b(dt.date(2026, 12, 3), "-450.00", kategorie=ESSEN),
    ]
    stat = auswertung.statistik_ohne_zahlen(
        auswertung.statistik(HEUTE, buchungen, {ESSEN.id: Decimal("400")}, KATEGORIEN, ())
    )

    assert stat.zahlen is False
    assert all(k.median is None and k.maximum is None for k in stat.kategorien)
    assert all(w.summe is None for w in stat.wochentage)
    assert all(a.betrag is None for a in stat.auffaellig)
    assert stat.auffaellig[0].wert == 113


def test_leere_statistik() -> None:
    stat = auswertung.statistik(HEUTE, [], {}, KATEGORIEN, ())

    assert (stat.monate, stat.von, stat.kategorien, stat.auffaellig) == (0, None, [], [])
