"""Fragen aus einer Tabelle - CSV, wie Excel und LibreOffice sie speichern."""

from __future__ import annotations

import pytest

from homepi_quiz import austausch
from homepi_quiz.schemas import (
    AuswahlDaten,
    BuzzerDaten,
    FreitextDaten,
    SchaetzDaten,
    SortierDaten,
    ZahlDaten,
    ZuordnenDaten,
)

KOPF = "typ;frage;loesung;optionen;punkte;kategorie;zeit"


def _csv(*zeilen: str, kopf: str = KOPF, kodierung: str = "utf-8") -> bytes:
    return "\n".join([kopf, *zeilen]).encode(kodierung)


def test_die_vorlage_laesst_sich_selbst_wieder_lesen() -> None:
    paket = austausch.lies_paket(austausch.CSV_VORLAGE.encode("utf-8-sig"), titel="Vorlage")
    assert paket.hinweise == []
    assert [f.eingabe.daten.typ for f in paket.fragen] == [
        "freitext",
        "zahl",
        "auswahl",
        "auswahl",
        "schaetzung",
        "sortieren",
        "zuordnen",
        "buzzer",
    ]
    assert paket.titel == "Vorlage"


def test_jeder_typ_mit_seinen_feldern() -> None:
    paket = austausch.lies_paket(
        _csv(
            "freitext;Hauptstadt?;Paris|Paris, Frankreich;;2;Erdkunde;30",
            "zahl;Beine einer Spinne?;8;0,5|Stück;1;;",
            "auswahl;Farbe?;Blau;Rot|Blau|Grün;1;;20",
            "auswahl;Primzahlen?;2|3;2|3|4;2;;",
            "schaetzung;Eiffelturm?;330;100|500|m;3;;",
            "sortieren;Nach Größe;;Maus|Hund|Elefant;2;;",
            "zuordnen;Hauptstädte;;Frankreich=Paris|Italien=Rom;2;;",
            "buzzer;Mona Lisa?;Leonardo;;3;Kunst;",
        )
    )
    assert paket.hinweise == []
    frei, zahl, farbe, prim, schaetz, sortier, zuordnen, buzzer = (f.eingabe for f in paket.fragen)
    assert (frei.text, frei.punkte, frei.kategorie, frei.zeitlimit) == (
        "Hauptstadt?",
        2,
        "Erdkunde",
        30,
    )
    assert frei.daten == FreitextDaten(loesungen=["Paris", "Paris, Frankreich"])
    assert zahl.daten == ZahlDaten(loesung=8, toleranz=0.5, einheit="Stück")
    assert isinstance(farbe.daten, AuswahlDaten)
    assert [(o.text, o.richtig) for o in farbe.daten.optionen] == [
        ("Rot", False),
        ("Blau", True),
        ("Grün", False),
    ]
    assert isinstance(prim.daten, AuswahlDaten)
    assert [o.richtig for o in prim.daten.optionen] == [True, True, False]
    assert schaetz.daten == SchaetzDaten(minimum=100, maximum=500, loesung=330, einheit="m")
    assert sortier.daten == SortierDaten(elemente=["Maus", "Hund", "Elefant"])
    assert isinstance(zuordnen.daten, ZuordnenDaten)
    assert [(p.links, p.rechts) for p in zuordnen.daten.paare] == [
        ("Frankreich", "Paris"),
        ("Italien", "Rom"),
    ]
    assert buzzer.daten == BuzzerDaten(loesung="Leonardo")


def test_excel_unter_windows_speichert_ohne_utf8() -> None:
    # "CSV (Trennzeichen-getrennt)" in einem deutschen Excel ist cp1252.
    paket = austausch.lies_paket(_csv("freitext;Größe?;Groß;;;;", kodierung="cp1252"))
    assert paket.fragen[0].eingabe.text == "Größe?"


def test_komma_als_trenner_und_bom_und_grossgeschriebener_kopf() -> None:
    roh = "﻿Typ,Frage,Loesung\nfreitext,Hauptstadt?,Paris\n".encode()
    assert austausch.lies_paket(roh).fragen[0].eingabe.text == "Hauptstadt?"


def test_felder_mit_trenner_in_anfuehrungszeichen() -> None:
    paket = austausch.lies_paket(_csv('freitext;"Was ist 1;2?";"A;B";;;;'))
    assert paket.fragen[0].eingabe.text == "Was ist 1;2?"
    assert paket.fragen[0].eingabe.daten == FreitextDaten(loesungen=["A;B"])


def test_leere_zeilen_zaehlen_nicht() -> None:
    paket = austausch.lies_paket(_csv("", "freitext;Q?;A;;;;", ";;;;;;"))
    assert len(paket.fragen) == 1
    assert paket.hinweise == []


def test_fehlerhafte_zeilen_werden_benannt_und_uebersprungen() -> None:
    paket = austausch.lies_paket(
        _csv(
            "freitext;Gut?;Ja;;;;",
            "tanzen;Was?;;;;;",
            "auswahl;Keine richtig?;Lila;Rot|Blau;;;",
            "zahl;Keine Zahl?;viele;;;;",
            "schaetzung;Ohne Bereich?;5;;;;",
            "zuordnen;Kaputt?;;ohne Gleichheitszeichen;;;",
            "bild;Mit Bild?;Hund;;;;",
            "freitext;;Leer;;;;",
            "freitext;Punkte?;A;viele;abc;;",
        )
    )
    assert [f.eingabe.text for f in paket.fragen] == ["Gut?", "Punkte?"]
    assert paket.fragen[1].eingabe.punkte == 1
    zeilen = [h.split(":")[0] for h in paket.hinweise]
    assert zeilen == ["Zeile 3", "Zeile 4", "Zeile 5", "Zeile 6", "Zeile 7", "Zeile 8", "Zeile 9"]
    assert "Bild" in paket.hinweise[5]


def test_ohne_spalten_typ_und_frage_ist_es_keine_vorlage() -> None:
    with pytest.raises(austausch.ImportUngueltig, match="typ"):
        austausch.lies_paket(b"name;alter\nAnna;3\n")


def test_ohne_eine_einzige_frage() -> None:
    with pytest.raises(austausch.ImportUngueltig, match="keine Frage"):
        austausch.lies_paket(_csv())


def test_zu_viele_zeilen() -> None:
    zeilen = ["freitext;Q?;A;;;;"] * (austausch.MAX_FRAGEN + 1)
    with pytest.raises(austausch.ImportUngueltig, match="Mehr als"):
        austausch.lies_paket(_csv(*zeilen))


def test_titel_ohne_angabe() -> None:
    assert austausch.lies_paket(_csv("freitext;Q?;A;;;;")).titel == "Aus CSV übernommen"
    assert austausch.lies_paket(_csv("freitext;Q?;A;;;;"), titel="  Mein   Quiz ").titel == (
        "Mein Quiz"
    )
