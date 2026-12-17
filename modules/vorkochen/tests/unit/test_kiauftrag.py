"""Der Auftrag an Gemini und was aus seiner Antwort wird."""

from __future__ import annotations

from homepi_vorkochen import kiauftrag
from homepi_vorkochen.dienst import Person
from homepi_vorkochen.kiauftrag import KiIdeen, KiRezept, KiSchritt, KiZutat, Wunsch

PERSONEN = [
    Person(name="Aaron", art="baukasten", portionen=10, kcal=1200, eiweiss=60),
    Person(name="Mia", art="gerichte", portionen=5),
]


def test_auftrag_nennt_ziele_aber_keine_namen() -> None:
    text = kiauftrag.auftrag(
        [Wunsch("sosse", 3), Wunsch("gericht", 1)],
        PERSONEN,
        geraete=["ofen", "herd", "schnellkochtopf"],
        vorhandene_zutaten=["Hähnchenschenkel", "Reis"],
        bekannte_rezepte=["Erdnuss-Limetten-Soße"],
        gemocht=["Teriyaki-Hähnchen"],
        nicht_gemocht=["Linsen-Dal"],
        kuechen=["mexikanisch"],
        freitext="gern mal Lachs",
    )
    assert "Aaron" not in text and "Mia" not in text
    assert "1200 kcal" in text and "60 g Eiweiß" in text
    assert "3 x sosse" in text and "1 x gericht" in text
    assert "Hähnchenschenkel" in text and "Erdnuss-Limetten-Soße" in text
    assert "Linsen-Dal" in text and "gern mal Lachs" in text
    assert "schnellkochtopf" in text


def rezept(**anders: object) -> KiRezept:
    werte: dict[str, object] = {
        "name": "Chipotle-Soße",
        "art": "sosse",
        "kueche": "Mexikanisch",
        "beschreibung": "Rauchig",
        "portionen": 5,
        "ertrag_faktor": 0.9,
        "zutaten": [KiZutat(name="Tomaten passiert", gramm=200, lebensmittel="Tomaten passiert")],
        "schritte": [
            KiSchritt(text="Alles köcheln", geraet="Herdplatte", aktiv_min=3, passiv_min=10),
            KiSchritt(text="Pürieren", geraet="mixer", aktiv_min=2, passiv_min=0, temperatur_c=90),
        ],
    }
    werte.update(anders)
    return KiRezept.model_validate(werte)


def test_antwort_wird_zum_rezept() -> None:
    [neu] = kiauftrag.verstehe(
        KiIdeen(rezepte=[rezept()]), erlaubt=["sosse"], geraete=["herd", "mixer"]
    )
    assert neu.art == "sosse" and neu.kueche == "mexikanisch"
    assert [s.geraet for s in neu.schritte] == ["herd", "mixer"]
    # Temperatur nur bei Ofen und Airfryer
    assert neu.schritte[1].temperatur is None
    assert neu.zutaten == [("Tomaten passiert", 200.0, "Tomaten passiert")]


def test_unbrauchbares_faellt_heraus() -> None:
    antwort = KiIdeen(
        rezepte=[
            rezept(art="dessert"),
            rezept(zutaten=[]),
            rezept(name="  "),
            rezept(name="Gut"),
        ]
    )
    neu = kiauftrag.verstehe(antwort, erlaubt=["sosse"], geraete=["herd"])
    assert [r.name for r in neu] == ["Gut"]


def test_unbekanntes_geraet_wird_zur_hand() -> None:
    [neu] = kiauftrag.verstehe(
        KiIdeen(
            rezepte=[
                rezept(
                    schritte=[
                        KiSchritt(text="Schälen", geraet="Messer", aktiv_min=5, passiv_min=0),
                        KiSchritt(text="Braten", geraet="Pfanne", aktiv_min=5, passiv_min=0),
                    ]
                )
            ]
        ),
        erlaubt=["sosse"],
        geraete=["herd"],
    )
    assert [s.geraet for s in neu.schritte] == ["hand", "herd"]


def test_zahlen_bleiben_in_grenzen() -> None:
    [neu] = kiauftrag.verstehe(
        KiIdeen(
            rezepte=[
                rezept(
                    ertrag_faktor=12,
                    portionen=0,
                    schritte=[KiSchritt(text="Ewig", geraet="herd", aktiv_min=500, passiv_min=-3)],
                )
            ]
        ),
        erlaubt=["sosse"],
        geraete=["herd"],
    )
    assert neu.ertrag_faktor == 4.0 and neu.portionen == 1
    assert neu.schritte[0].aktiv_min == 120 and neu.schritte[0].passiv_min == 0


def test_nachschub_haelt_ideen_vorraetig() -> None:
    wuensche = kiauftrag.nachschub(
        bewaehrt={"eiweiss": 3, "sosse": 1},
        ideen={"eiweiss": 2, "sosse": 0},
        arten=["eiweiss", "sosse"],
    )
    assert wuensche == [Wunsch("sosse", 3)]


def test_kuechen_die_lange_nicht_dran_waren() -> None:
    assert "asiatisch" not in kiauftrag.fehlende_kuechen(["asiatisch", "indisch"])
    assert len(kiauftrag.fehlende_kuechen([])) == 3
