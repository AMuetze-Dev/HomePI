"""Quiz des Tages: dieselben drei Fragen für beide, wann jeder will."""

from __future__ import annotations

import datetime as dt
import random
from typing import Any

import pytest

from homepi_spiele.regeln import Regelverstoss
from homepi_spiele.regeln.tagesquiz import QUIZTAG, Frage, QuizZustand, lies_fragen

FRAGEN: list[dict[str, Any]] = [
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

T0 = dt.datetime(2026, 12, 28, 18, 0, tzinfo=dt.UTC)


def zug(z: QuizZustand, sitz: int, sekunden: int, **daten: Any) -> QuizZustand:
    jetzt = (T0 + dt.timedelta(seconds=sekunden)).isoformat()
    return QUIZTAG.ziehen(z, sitz, {**daten, "jetzt": jetzt}, random.Random(1))


def neu() -> QuizZustand:
    return QUIZTAG.neu_mit(1, random.Random(5), {"fragen": FRAGEN, "quelle": "ki"})


def richtig(z: QuizZustand, i: int) -> dict[str, Any]:
    gestellt = z.fragen[i]
    if gestellt.typ == "auswahl":
        return {"auswahl": gestellt.loesung.optionen}
    if gestellt.typ == "sortieren":
        return {"reihenfolge": gestellt.loesung.reihenfolge}
    if gestellt.typ == "zuordnen":
        return {"zuordnung": gestellt.loesung.zuordnung}
    return {"zahl": gestellt.loesung.zahl}


def test_fragen_werden_geprueft() -> None:
    assert len(lies_fragen(FRAGEN)) == 3
    kaputt = [{**FRAGEN[0], "richtig": 7}, {**FRAGEN[1], "loesung": 900}, {"typ": "foo"}]
    assert lies_fragen(kaputt) == []
    assert isinstance(lies_fragen(FRAGEN)[0], Frage)


def test_ohne_vorgabe_kommen_fragen_aus_dem_vorrat() -> None:
    z = QUIZTAG.neu(1, random.Random("quiztag-2026-12-28"))
    assert len(z.fragen) == 3 and z.quelle == "vorrat"
    # Derselbe Tag, dieselben Fragen.
    z2 = QUIZTAG.neu(1, random.Random("quiztag-2026-12-28"))
    assert [f.text for f in z.fragen] == [f.text for f in z2.fragen]


def test_nichts_zu_sehen_vor_dem_los_und_reihenfolge_verraet_nichts() -> None:
    z = neu()
    assert QUIZTAG.sicht(z, 1).frage is None
    sortier = z.fragen[2]
    # Die Kennungen sagen nichts über die richtige Reihenfolge.
    assert [e.kennung for e in sortier.elemente] == ["a", "b", "c"]
    assert z.fragen[0].optionen[z.fragen[0].loesung.optionen[0]] == "Elbe"
    with pytest.raises(Regelverstoss, match="Los"):
        zug(z, 1, 0, art="antwort", nummer=1, antwort={"auswahl": [0]})


def test_ein_ganzer_tag() -> None:
    z = zug(neu(), 1, 0, art="los")
    sicht = QUIZTAG.sicht(z, 1)
    assert sicht.frage is not None and sicht.frage.nummer == 1 and sicht.frage.loesung is None
    assert QUIZTAG.sicht(z, 2).frage is None
    z = zug(z, 1, 10, art="antwort", nummer=1, antwort=richtig(z, 0))
    with pytest.raises(Regelverstoss, match="schon beantwortet"):
        zug(z, 1, 11, art="antwort", nummer=1, antwort=richtig(z, 0))
    z = zug(z, 1, 20, art="antwort", nummer=2, antwort={"zahl": 300})
    z = zug(z, 1, 40, art="antwort", nummer=3, antwort=richtig(z, 2))
    eigen = QUIZTAG.sicht(z, 1)
    assert eigen.stand == ["fertig", "offen"] and eigen.dauer == [40, None]
    assert [r.richtig for r in eigen.auswertung] == [True, None, True]
    # Lisas Antworten gibt es noch nicht zu sehen.
    assert eigen.auswertung[0].andere is None

    z = zug(z, 2, 100, art="los")
    z = zug(
        z,
        2,
        110,
        art="antwort",
        nummer=1,
        antwort={"auswahl": [(richtig(z, 0)["auswahl"][0] + 1) % 4]},
    )
    z = zug(z, 2, 120, art="antwort", nummer=2, antwort={"zahl": 340})
    z = zug(z, 2, 130, art="antwort", nummer=3, antwort=richtig(z, 2))
    ergebnis = QUIZTAG.ergebnis(z)
    # Aaron: Auswahl + Sortieren; Lisa: Schätzung (näher dran) + Sortieren. Gleich - die Zeit entscheidet.
    assert ergebnis is not None and ergebnis.gewinner == 2
    assert "2 gegen 2" in ergebnis.grund
    beide = QUIZTAG.sicht(z, 1)
    assert beide.punkte == [2, 2]
    assert beide.auswertung[1].richtig is False and beide.auswertung[1].andere == "340 m"


def test_mehr_richtige_gewinnen() -> None:
    z = neu()
    for sitz, versatz in ((1, 0), (2, 0)):
        z = zug(z, sitz, versatz, art="los")
        z = zug(
            z,
            sitz,
            5,
            art="antwort",
            nummer=1,
            antwort=richtig(z, 0)
            if sitz == 1
            else {"auswahl": [(richtig(z, 0)["auswahl"][0] + 1) % 4]},
        )
        z = zug(z, sitz, 6, art="antwort", nummer=2, antwort={"zahl": 330})
        z = zug(z, sitz, 7, art="antwort", nummer=3, antwort=richtig(z, 2))
    ergebnis = QUIZTAG.ergebnis(z)
    assert ergebnis is not None and ergebnis.gewinner == 1 and "3 gegen 2" in ergebnis.grund


def test_antwort_passt_nicht_zur_frage() -> None:
    z = zug(neu(), 1, 0, art="los")
    with pytest.raises(Regelverstoss, match="Antwort"):
        zug(z, 1, 1, art="antwort", nummer=1, antwort={"zahl": 3})
    with pytest.raises(Regelverstoss, match="Antwort"):
        zug(z, 1, 1, art="antwort", nummer=1, antwort={"auswahl": [9]})
