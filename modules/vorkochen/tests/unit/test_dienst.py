"""Die Fachlogik: Portionen, Wochenplan, Einkauf und Kosten."""

from __future__ import annotations

import datetime as dt

import pytest

from homepi_vorkochen import dienst
from homepi_vorkochen.dienst import (
    Naehrwerte,
    Person,
    Rezept,
    RezeptZutat,
    Schritt,
    Zutat,
)

# --- Hilfen ------------------------------------------------------------------------


def zutat(
    zid: str,
    kcal: float,
    eiweiss: float,
    fett: float = 0,
    kh: float = 0,
    *,
    packung_g: int | None = None,
    preis: float | None = None,
    netto: bool = False,
    vorrat: bool = False,
) -> Zutat:
    return Zutat(
        id=zid,
        name=zid.capitalize(),
        naehrwerte=Naehrwerte(kcal=kcal, eiweiss=eiweiss, fett=fett, kh=kh),
        packung_g=packung_g,
        packung_preis=preis,
        preis_netto=netto,
        vorrat=vorrat,
    )


HUHN = zutat("huhn", 120, 22, 3, 0, packung_g=2000, preis=9.99, netto=True)
REIS = zutat("reis", 350, 7, 1, 78, packung_g=5000, preis=8.0)
BROKKOLI = zutat("brokkoli", 35, 3, 0.5, 3, packung_g=1000, preis=2.5)
SOSSE_BASIS = zutat("erdnussmus", 600, 25, 50, 10, packung_g=500, preis=3.0)
OEL = zutat("oel", 880, 0, 100, 0, vorrat=True)
LINSEN = zutat("linsen", 330, 24, 2, 50, packung_g=1000, preis=2.2)
KARTOFFEL = zutat("kartoffel", 75, 2, 0, 15, packung_g=2500, preis=2.0)

ZUTATEN = {z.id: z for z in (HUHN, REIS, BROKKOLI, SOSSE_BASIS, OEL, LINSEN, KARTOFFEL)}


def rezept(
    rid: str,
    art: dienst.Art,
    zutaten: list[tuple[str, float]],
    *,
    status: dienst.Status = "bewaehrt",
    ertrag: float = 1.0,
    kueche: str = "asiatisch",
    portionen: int = 5,
    schritte: list[Schritt] | None = None,
) -> Rezept:
    return Rezept(
        id=rid,
        name=rid.capitalize(),
        art=art,
        kueche=kueche,
        status=status,
        portionen=portionen,
        ertrag_faktor=ertrag,
        zutaten=[RezeptZutat(z, g) for z, g in zutaten],
        schritte=schritte or [Schritt("Kochen", "herd", 5, 10)],
    )


ICH = Person(name="Ich", art="baukasten", portionen=10, kcal=1200, eiweiss=60)
SIE = Person(name="Sie", art="gerichte", portionen=5)


# --- Naehrwerte --------------------------------------------------------------------


def test_naehrwerte_eines_rezepts_je_gramm_gekocht() -> None:
    # 1000 g Reis roh werden 2500 g gekocht
    reis = rezept("reis", "beilage", [("reis", 1000)], ertrag=2.5)
    je_g = dienst.naehrwerte_je_g(reis, ZUTATEN)
    assert je_g is not None
    assert je_g.kcal == pytest.approx(3500 / 2500)
    assert je_g.eiweiss == pytest.approx(70 / 2500)


def test_ohne_naehrwerte_einer_zutat_gibt_es_keine_fuer_das_rezept() -> None:
    unbekannt = Zutat(id="x", name="X", naehrwerte=None)
    r = rezept("r", "sosse", [("x", 100)])
    assert dienst.naehrwerte_je_g(r, {"x": unbekannt}) is None


def test_gewuerz_aus_dem_vorrat_ohne_naehrwerte_zaehlt_als_null() -> None:
    """Im BLS stehen keine reinen Gewuerze. Ein Teeloeffel Garam Masala darf
    nicht das ganze Rezept ohne Naehrwerte lassen."""
    gewuerz = Zutat(id="g", name="Garam Masala", naehrwerte=None, vorrat=True)
    r = rezept("r", "beilage", [("reis", 1000), ("g", 15)], ertrag=2.5)
    je_g = dienst.naehrwerte_je_g(r, {**ZUTATEN, "g": gewuerz})
    assert je_g is not None
    assert je_g.kcal == pytest.approx(3500 / (1015 * 2.5))


# --- Portionen ---------------------------------------------------------------------


def test_box_trifft_kalorien_und_eiweiss() -> None:
    teile = {
        "eiweiss": rezept("huhn", "eiweiss", [("huhn", 1000)], ertrag=0.75),
        "beilage": rezept("reis", "beilage", [("reis", 1000)], ertrag=2.5),
        "gemuese": rezept("brokkoli", "gemuese", [("brokkoli", 1000)]),
        "sosse": rezept("erdnuss", "sosse", [("erdnussmus", 300), ("oel", 20)]),
    }
    box = dienst.portioniere(teile, ICH, ZUTATEN)
    assert box.naehrwerte.kcal == pytest.approx(1200, abs=25)
    assert box.naehrwerte.eiweiss == pytest.approx(60, abs=3)
    # Gramm sind auf 5 g gerundet
    assert all(g % 5 == 0 for g in box.gramm.values())
    assert box.gramm["gemuese"] == dienst.GEMUESE_G
    assert box.gramm["sosse"] == dienst.SOSSE_G


def test_unerreichbares_ziel_bleibt_in_sinnvollen_grenzen() -> None:
    mager = Person(name="Ich", art="baukasten", portionen=10, kcal=3000, eiweiss=300)
    teile = {
        "eiweiss": rezept("huhn", "eiweiss", [("huhn", 1000)]),
        "beilage": rezept("reis", "beilage", [("reis", 1000)], ertrag=2.5),
        "gemuese": rezept("brokkoli", "gemuese", [("brokkoli", 1000)]),
        "sosse": rezept("erdnuss", "sosse", [("erdnussmus", 300)]),
    }
    box = dienst.portioniere(teile, mager, ZUTATEN)
    assert dienst.EIWEISS_G[0] <= box.gramm["eiweiss"] <= dienst.EIWEISS_G[1]
    assert dienst.BEILAGE_G[0] <= box.gramm["beilage"] <= dienst.BEILAGE_G[1]


# --- Wochenplan --------------------------------------------------------------------


def bibliothek(**extra: Rezept) -> list[Rezept]:
    basis = [
        rezept("huhn", "eiweiss", [("huhn", 1000)], ertrag=0.75),
        rezept("linsen", "eiweiss", [("linsen", 500)], ertrag=2.2, kueche="indisch"),
        rezept("reis", "beilage", [("reis", 1000)], ertrag=2.5),
        rezept("kartoffeln", "beilage", [("kartoffel", 1500)], ertrag=0.9),
        rezept("brokkoli", "gemuese", [("brokkoli", 1000)]),
        rezept("ofengemuese", "gemuese", [("brokkoli", 800), ("oel", 30)]),
        rezept("erdnuss", "sosse", [("erdnussmus", 300)]),
        rezept("tomate", "sosse", [("erdnussmus", 100)], kueche="mediterran"),
        rezept("joghurt", "sosse", [("erdnussmus", 50)], kueche="indisch"),
        rezept("curry", "gericht", [("huhn", 600), ("reis", 300)], portionen=3),
        rezept("lasagne", "gericht", [("linsen", 300), ("kartoffel", 500)], portionen=3),
    ]
    return basis + list(extra.values())


def test_plan_fuer_beide_personen() -> None:
    plan = dienst.plane(bibliothek(), ZUTATEN, [ICH, SIE], verlauf=[], zufall=1)
    assert plan.luecken == []
    boxen_ich = [b for b in plan.boxen if b.person == "Ich"]
    assert len(boxen_ich) == 10
    # Keine zwei Boxen gleich
    kombis = {tuple(sorted(b.teile.items())) for b in boxen_ich}
    assert len(kombis) == 10
    # Gerichte fuer sie, zusammen 5 Portionen
    gerichte = [g for g in plan.gerichte if g.person == "Sie"]
    assert sum(g.portionen for g in gerichte) == 5
    assert len(gerichte) == 2


def test_zwei_boxen_am_selben_tag_haben_verschiedenes_eiweiss_wenn_moeglich() -> None:
    plan = dienst.plane(bibliothek(), ZUTATEN, [ICH], verlauf=[], zufall=3)
    boxen = [b for b in plan.boxen if b.person == "Ich"]
    for tag in range(5):
        a, b = boxen[2 * tag], boxen[2 * tag + 1]
        assert a.teile["eiweiss"] != b.teile["eiweiss"]


def test_nur_bewaehrtes_fuellt_die_woche() -> None:
    neu = rezept("chili", "sosse", [("erdnussmus", 100)], status="neu")
    plan = dienst.plane(bibliothek(chili=neu), ZUTATEN, [ICH], verlauf=[], zufall=1)
    assert all(b.teile["sosse"] != "chili" for b in plan.boxen)


def test_probe_landet_in_zwei_boxen() -> None:
    probe = rezept("chili", "sosse", [("erdnussmus", 100)], status="probe")
    plan = dienst.plane(bibliothek(chili=probe), ZUTATEN, [ICH], verlauf=[], zufall=1)
    mit = [b for b in plan.boxen if b.teile["sosse"] == "chili"]
    assert len(mit) == dienst.PROBE_BOXEN
    assert all(b.probe for b in mit)
    assert sum(not b.probe for b in plan.boxen) == 8


def test_probegericht_fuer_sie_mit_kleiner_menge() -> None:
    probe = rezept("ramen", "gericht", [("huhn", 400)], status="probe", portionen=4)
    plan = dienst.plane(bibliothek(ramen=probe), ZUTATEN, [SIE], verlauf=[], zufall=1)
    ramen = [g for g in plan.gerichte if g.rezept == "ramen"]
    assert len(ramen) == 1 and ramen[0].probe
    assert ramen[0].portionen == dienst.PROBE_PORTIONEN
    assert sum(g.portionen for g in plan.gerichte) == 5


def test_zuletzt_gekochtes_kommt_spaeter_wieder() -> None:
    viele = bibliothek(
        senf=rezept("senf", "sosse", [("erdnussmus", 50)], kueche="deutsch"),
        teriyaki=rezept("teriyaki", "sosse", [("erdnussmus", 50)], kueche="japanisch"),
        salsa=rezept("salsa", "sosse", [("erdnussmus", 50)], kueche="mexikanisch"),
        pesto=rezept("pesto", "sosse", [("erdnussmus", 50)], kueche="italienisch"),
    )
    verlauf = [{"erdnuss", "tomate", "joghurt"}]
    plan = dienst.plane(viele, ZUTATEN, [ICH], verlauf=verlauf, zufall=1)
    sossen = {b.teile["sosse"] for b in plan.boxen}
    assert sossen.isdisjoint({"erdnuss", "tomate", "joghurt"})


def test_luecke_wenn_eine_art_fehlt() -> None:
    ohne_sosse = [r for r in bibliothek() if r.art != "sosse"]
    plan = dienst.plane(ohne_sosse, ZUTATEN, [ICH, SIE], verlauf=[], zufall=1)
    assert plan.luecken == [dienst.Luecke(person="Ich", art="sosse")]
    assert [b for b in plan.boxen if b.person == "Ich"] == []
    assert plan.gerichte  # die andere Person bekommt trotzdem ihre


def test_tausch_ersetzt_einen_baustein() -> None:
    plan = dienst.plane(bibliothek(), ZUTATEN, [ICH], verlauf=[], zufall=1)
    alt = plan.auswahl["Ich"]["eiweiss"][0]
    neu = dienst.plane(bibliothek(), ZUTATEN, [ICH], verlauf=[], zufall=1, ohne={alt})
    assert alt not in neu.auswahl["Ich"]["eiweiss"]


def test_gleiche_eingabe_gleicher_plan() -> None:
    a = dienst.plane(bibliothek(), ZUTATEN, [ICH, SIE], verlauf=[], zufall=7)
    b = dienst.plane(bibliothek(), ZUTATEN, [ICH, SIE], verlauf=[], zufall=7)
    assert a == b


# --- Mengen, Einkauf, Kosten -------------------------------------------------------


def test_mengen_roh_aus_den_boxen() -> None:
    plan = dienst.plane(bibliothek(), ZUTATEN, [ICH, SIE], verlauf=[], zufall=1)
    mengen = dienst.mengen(plan, {r.id: r for r in bibliothek()})
    # Jede Box hat Gemuese; 150 g gekocht bei Ertrag 1 sind 150 g roh
    gemuese_g = sum(m.gramm_gekocht for m in mengen if m.art == "gemuese")
    assert gemuese_g == pytest.approx(10 * dienst.GEMUESE_G)
    huhn = next(m for m in mengen if m.rezept == "huhn")
    assert huhn.faktor > 0


def test_einkauf_in_ganzen_packungen_und_vorrat_getrennt() -> None:
    bedarf = {"huhn": 2600.0, "reis": 900.0, "oel": 30.0}
    liste = dienst.einkauf(bedarf, ZUTATEN)
    huhn = next(p for p in liste if p.zutat == "huhn")
    assert huhn.packungen == 2
    assert huhn.text == "Huhn 2 kg"
    oel = next(p for p in liste if p.zutat == "oel")
    assert oel.vorrat
    reis = next(p for p in liste if p.zutat == "reis")
    assert reis.packungen == 1


def test_einkauf_ohne_packung_nennt_die_menge() -> None:
    lose = Zutat(id="ingwer", name="Ingwer", naehrwerte=None)
    liste = dienst.einkauf({"ingwer": 45.0}, {"ingwer": lose})
    assert liste[0].text == "Ingwer 50 g"
    assert liste[0].packungen == 1
    assert liste[0].kosten is None


def test_preis_netto_bekommt_mehrwertsteuer() -> None:
    # 9,99 netto + 7 % = 10,69 fuer 2 kg
    assert dienst.preis_je_g(HUHN) == pytest.approx(10.6893 / 2000)
    assert dienst.preis_je_g(REIS) == pytest.approx(8.0 / 5000)
    assert dienst.preis_je_g(Zutat(id="x", name="X", naehrwerte=None)) is None


def test_kosten_einer_box() -> None:
    teile = {
        "eiweiss": rezept("huhn", "eiweiss", [("huhn", 1000)], ertrag=0.75),
        "beilage": rezept("reis", "beilage", [("reis", 1000)], ertrag=2.5),
        "gemuese": rezept("brokkoli", "gemuese", [("brokkoli", 1000)]),
        "sosse": rezept("erdnuss", "sosse", [("erdnussmus", 300)]),
    }
    box = dienst.portioniere(teile, ICH, ZUTATEN)
    erwartet = (
        box.gramm["eiweiss"] / 0.75 * dienst.preis_je_g(HUHN)  # type: ignore[operator]
        + box.gramm["beilage"] / 2.5 * dienst.preis_je_g(REIS)  # type: ignore[operator]
        + box.gramm["gemuese"] * dienst.preis_je_g(BROKKOLI)  # type: ignore[operator]
        + box.gramm["sosse"] * dienst.preis_je_g(SOSSE_BASIS)  # type: ignore[operator]
    )
    assert box.kosten == pytest.approx(erwartet, rel=1e-6)


def test_wochenbudget_aus_monatsbudget() -> None:
    assert dienst.wochenbudget(600) == pytest.approx(600 * 12 / 52)


# --- Gewogen -----------------------------------------------------------------------


def test_gewogener_ertrag_ersetzt_die_schaetzung() -> None:
    reis = rezept("reis", "beilage", [("reis", 1000)], ertrag=2.5)
    assert dienst.ertrag(reis, roh_g=1000, gewogen_g=None) == 2.5
    assert dienst.ertrag(reis, roh_g=1000, gewogen_g=2200) == pytest.approx(2.2)


def test_lernender_ertrag_mittelt_mit_dem_alten() -> None:
    assert dienst.gelernter_ertrag(2.5, 2.2) == pytest.approx(2.35)


# --- Bewertung ---------------------------------------------------------------------


@pytest.mark.parametrize(
    ("status", "gut", "neu"),
    [
        ("probe", True, "bewaehrt"),
        ("probe", False, "verworfen"),
        ("neu", True, "bewaehrt"),
        ("bewaehrt", False, "bewaehrt"),
        ("bewaehrt", True, "bewaehrt"),
    ],
)
def test_bewertung_aendert_den_status(status: dienst.Status, gut: bool, neu: str) -> None:
    assert dienst.nach_bewertung(status, gut) == neu


def test_zweimal_schlecht_verwirft_auch_bewaehrtes() -> None:
    assert dienst.nach_bewertung("bewaehrt", False, schlechte_bisher=1) == "verworfen"


# --- Woche -------------------------------------------------------------------------


def test_naechster_kochtag() -> None:
    mittwoch = dt.date(2026, 12, 16)
    assert dienst.naechster_kochtag(mittwoch, kochtag=6) == dt.date(2026, 12, 20)
    sonntag = dt.date(2026, 12, 20)
    assert dienst.naechster_kochtag(sonntag, kochtag=6) == sonntag


def test_mengen_lesbar() -> None:
    assert dienst.menge_lesbar(2000) == "2 kg"
    assert dienst.menge_lesbar(2500) == "2,5 kg"
    assert dienst.menge_lesbar(45) == "50 g"
    assert dienst.menge_lesbar(450) == "450 g"
    assert dienst.menge_lesbar(1240) == "1,25 kg"


# --- Welche Woche vorn steht ------------------------------------------------------------


def test_eingekaufte_woche_bleibt_vorn_bis_sie_gekocht_ist() -> None:
    from homepi_vorkochen.dienst import PlanKopf, aktiver_plan

    sonntag = dt.date(2026, 12, 20)
    koepfe = [PlanKopf(dt.date(2026, 12, 13), "einkauf")]

    assert aktiver_plan(koepfe, naechster=sonntag) == dt.date(2026, 12, 13)
    assert aktiver_plan([], naechster=sonntag) == sonntag


def test_gegessen_wird_aus_der_zuletzt_gekochten_woche_auch_wenn_frueher_gekocht() -> None:
    from homepi_vorkochen.dienst import PlanKopf, gekochte_woche

    heute = dt.date(2026, 12, 17)  # Donnerstag
    frueh = PlanKopf(dt.date(2026, 12, 20), "gekocht")  # geplant Sonntag, schon gekocht
    alt = PlanKopf(dt.date(2026, 12, 6), "gekocht")

    assert gekochte_woche([frueh, alt], heute=heute) == dt.date(2026, 12, 20)
    assert gekochte_woche([alt], heute=heute) is None
