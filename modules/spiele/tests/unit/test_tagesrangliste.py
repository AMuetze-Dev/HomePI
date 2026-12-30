"""Die Rangliste des Tages: alle, die heute gespielt haben - an jedem Tisch.

Aaron spielt mittags im Zug, Lisa nachmittags auf dem Sofa, keiner sitzt
am Tisch des anderen. Trotzdem steht abends da, wer besser war. Gezählt
werden zuerst die Züge; die Zeit entscheidet erst, wenn die gleich sind.
"""

from __future__ import annotations

import datetime as dt
import random
from typing import Any

from homepi_spiele import dienst
from homepi_spiele.rangliste import tagesrangliste
from homepi_spiele.regeln.tagesquiz import QUIZTAG

HEUTE = dt.date(2026, 12, 28)
T0 = dt.datetime(2026, 12, 28, 12, 0, tzinfo=dt.UTC)


def zufall() -> random.Random:
    return random.Random(7)


def neu(kennung: str) -> dienst.Partie:
    return dienst.neue_partie(kennung, None, besetzt={1}, zufall=zufall(), heute=HEUTE)


def ziehe(partie: dienst.Partie, sekunde: float, **zug: Any) -> dienst.Partie:
    return dienst.ziehen(partie, 1, zug, zufall(), T0 + dt.timedelta(seconds=sekunde))


def memory(sekunden: float, fehlgriffe: int = 0) -> dict[str, Any]:
    """Memory des Tages, gelöst in ``sekunden`` - mit ein paar Fehlgriffen."""
    partie = ziehe(neu("memorytag"), 0, art="los")
    karten = partie.zustand["innen"][0]["karten"]
    paare: dict[int, list[int]] = {}
    for feld, bild in enumerate(karten):
        paare.setdefault(bild, []).append(feld)
    liste = list(paare.values())
    for i in range(fehlgriffe):
        # Zwei Karten, die nicht zusammenpassen.
        partie = ziehe(partie, 1, art="aufdecken", feld=liste[i][0])
        partie = ziehe(partie, 1, art="aufdecken", feld=liste[i + 1][0])
    for a, b in liste:
        partie = ziehe(partie, 1, art="aufdecken", feld=a)
        partie = ziehe(partie, sekunden, art="aufdecken", feld=b)
    teil = dienst.tagesteil(partie, 1)
    assert teil is not None
    return teil


def sudoku_notizen_und_loesung(sekunden: float, notizen: int) -> dict[str, Any]:
    partie = ziehe(neu("sudokutag"), 0, art="los")
    innen = partie.zustand["innen"][0]["innen"]
    leer = [i for i, v in enumerate(innen["vorgabe"]) if v == 0]
    for feld in leer[:notizen]:
        partie = ziehe(partie, 1, art="notiz", feld=feld, zahl=1)
    for feld in leer:
        partie = ziehe(partie, sekunden, art="eintragen", feld=feld, zahl=innen["loesung"][feld])
    teil = dienst.tagesteil(partie, 1)
    assert teil is not None
    return teil


def eintrag(liste: Any, kennung: str) -> dict[str, dict[str, Any]]:
    spiel = next(s for s in liste.spiele if s.kennung == kennung)
    return {e.name: e.model_dump() for e in spiel.eintraege}


# ------------------------------------------------------------------ Wertung


def test_weniger_zuege_schlagen_die_schnellere_zeit() -> None:
    liste = tagesrangliste(
        HEUTE,
        {"memorytag": {"aaron": memory(300), "lisa": memory(60, fehlgriffe=2)}},
    )
    zeilen = eintrag(liste, "memorytag")
    assert zeilen["Aaron"]["platz"] == 1 and zeilen["Lisa"]["platz"] == 2
    assert zeilen["Aaron"]["text"] == "12 Züge · 5:00"
    assert zeilen["Lisa"]["text"] == "14 Züge · 1:00"


def test_bei_gleich_vielen_zuegen_entscheidet_die_zeit() -> None:
    liste = tagesrangliste(HEUTE, {"memorytag": {"aaron": memory(100), "lisa": memory(60)}})
    zeilen = eintrag(liste, "memorytag")
    assert zeilen["Lisa"]["platz"] == 1 and zeilen["Aaron"]["platz"] == 2


def test_gleich_ist_gleicher_platz() -> None:
    liste = tagesrangliste(HEUTE, {"memorytag": {"aaron": memory(60), "lisa": memory(60)}})
    assert {e["platz"] for e in eintrag(liste, "memorytag").values()} == {1}
    assert all(g.punkte == 0 for g in liste.gesamt)


def test_notizen_sind_keine_zuege() -> None:
    teil = sudoku_notizen_und_loesung(200, notizen=5)
    liste = tagesrangliste(HEUTE, {"sudokutag": {"aaron": teil}})
    leer = sum(1 for v in neu("sudokutag").zustand["innen"][0]["innen"]["vorgabe"] if v == 0)
    assert eintrag(liste, "sudokutag")["Aaron"]["text"] == f"{leer} Züge · 3:20"


def test_wer_noch_spielt_steht_ohne_platz_unten() -> None:
    laeuft = dienst.tagesteil(ziehe(neu("memorytag"), 0, art="los"), 1)
    assert laeuft is not None
    liste = tagesrangliste(HEUTE, {"memorytag": {"aaron": laeuft, "lisa": memory(90)}})
    spiel = liste.spiele[0]
    assert [e.name for e in spiel.eintraege] == ["Lisa", "Aaron"]
    assert spiel.eintraege[1].platz is None and spiel.eintraege[1].text == "spielt noch"
    # Wer noch spielt, ist noch nicht geschlagen.
    assert {g.name: g.punkte for g in liste.gesamt} == {"Lisa": 0, "Aaron": 0}


def test_wer_es_nicht_schafft_steht_hinter_allen_die_es_schaffen() -> None:
    partie = ziehe(neu("codetag"), 0, art="los")
    innen = partie.zustand["innen"][0]["innen"]
    code = innen["codes"][1]
    falsch = [(code[0] + 1) % innen["farben"], *code[1:]]
    for i in range(10):
        if dienst.ergebnis(partie) is None and partie.zustand["ende"][0] is None:
            partie = ziehe(partie, i + 1, art="raten", code=falsch)
    gescheitert = dienst.tagesteil(partie, 1)
    geschafft = dienst.tagesteil(
        ziehe(ziehe(neu("codetag"), 0, art="los"), 50, art="raten", code=code), 1
    )
    assert gescheitert is not None and geschafft is not None
    liste = tagesrangliste(HEUTE, {"codetag": {"aaron": gescheitert, "lisa": geschafft}})
    zeilen = eintrag(liste, "codetag")
    assert zeilen["Lisa"]["platz"] == 1 and zeilen["Aaron"]["platz"] == 2
    assert zeilen["Aaron"]["text"] == "nicht geschafft"
    assert zeilen["Lisa"]["text"] == "1 Zug · 0:50"


# ------------------------------------------------------------------- Punkte


def test_punkte_ueber_alle_spiele_einer_je_geschlagenem() -> None:
    liste = tagesrangliste(
        HEUTE,
        {
            "memorytag": {
                "aaron": memory(60),
                "lisa": memory(90),
                "mia": memory(120, fehlgriffe=1),
            },
            "sudokutag": {"lisa": sudoku_notizen_und_loesung(100, notizen=0)},
        },
    )
    gesamt = [(g.name, g.punkte, g.gespielt) for g in liste.gesamt]
    # Aaron schlägt zwei, Lisa einen; allein im Sudoku schlägt man niemanden.
    assert gesamt == [("Aaron", 2, 1), ("Lisa", 1, 2), ("Mia", 0, 1)]
    assert [s.kennung for s in liste.spiele] == ["memorytag", "sudokutag"]
    assert liste.datum == HEUTE


def test_ohne_teile_ist_die_liste_leer() -> None:
    liste = tagesrangliste(HEUTE, {})
    assert liste.spiele == [] and liste.gesamt == []


def test_was_kein_spiel_des_tages_ist_faellt_heraus() -> None:
    liste = tagesrangliste(HEUTE, {"gibtsnicht": {"aaron": {}}, "schiffe": {"aaron": {}}})
    assert liste.spiele == []


# ------------------------------------------------------ Quiz und Tageswort


def test_tageswort_zaehlt_versuche() -> None:
    partie = neu("tageswort")
    wort = partie.zustand["wort"]
    partie = dienst.ziehen(partie, 1, {"art": "raten", "wort": "XXXXX"}, zufall(), T0)
    partie = dienst.ziehen(partie, 1, {"art": "raten", "wort": wort}, zufall(), T0)
    teil = dienst.tagesteil(partie, 1)
    assert teil is not None
    zeilen = eintrag(tagesrangliste(HEUTE, {"tageswort": {"aaron": teil}}), "tageswort")
    assert zeilen["Aaron"]["text"] == "2 Versuche"


def test_quiz_zaehlt_richtige_und_die_schaetzung_gegen_alle() -> None:
    fragen = [
        {
            "typ": "auswahl",
            "kategorie": "Erdkunde",
            "frage": "Welcher Fluss fließt durch Dresden?",
            "optionen": ["Elbe", "Rhein", "Donau", "Oder"],
            "richtig": 0,
        },
        {
            "typ": "schaetzung",
            "kategorie": "Bauwerke",
            "frage": "Wie hoch ist der Eiffelturm?",
            "loesung": 330,
            "minimum": 100,
            "maximum": 600,
            "einheit": "m",
        },
        {
            "typ": "sortieren",
            "kategorie": "Geschichte",
            "frage": "Sortiere von früh nach spät.",
            "elemente": ["Mondlandung", "Mauerfall", "Euro-Bargeld"],
        },
    ]
    vorgabe = {"fragen": fragen, "quelle": "ki"}

    def spielt(schaetzung: int, sekunden: int) -> dict[str, Any]:
        partie = dienst.neue_partie(
            "quiztag", None, besetzt={1}, zufall=zufall(), heute=HEUTE, vorgabe=vorgabe
        )
        partie = ziehe(partie, 0, art="los")
        z = QUIZTAG.laden(partie.zustand)
        partie = ziehe(
            partie, 5, art="antwort", nummer=1, antwort={"auswahl": z.fragen[0].loesung.optionen}
        )
        partie = ziehe(partie, 10, art="antwort", nummer=2, antwort={"zahl": schaetzung})
        partie = ziehe(
            partie,
            sekunden,
            art="antwort",
            nummer=3,
            antwort={"reihenfolge": z.fragen[2].loesung.reihenfolge},
        )
        teil = dienst.tagesteil(partie, 1)
        assert teil is not None
        return teil

    liste = tagesrangliste(
        HEUTE,
        {"quiztag": {"aaron": spielt(300, 40), "lisa": spielt(340, 90), "mia": spielt(500, 20)}},
        vorgaben={"quiztag": vorgabe},
    )
    zeilen = eintrag(liste, "quiztag")
    # Lisa ist am nächsten dran - nur sie bekommt den Punkt für die Schätzung.
    assert zeilen["Lisa"]["text"] == "3 von 3 richtig · 1:30"
    assert zeilen["Aaron"]["text"] == "2 von 3 richtig · 0:40"
    assert zeilen["Mia"]["text"] == "2 von 3 richtig · 0:20"
    assert [zeilen[n]["platz"] for n in ("Lisa", "Mia", "Aaron")] == [1, 2, 3]
