"""Randfaelle - Grenzwerte, kaputte Eingaben, Gleichstaende.

Die Haupttests in ``test_dienst.py`` und ``test_austausch.py`` beschreiben,
wie das Quiz gedacht ist. Hier steht, was an den Raendern passiert: genau auf
der Grenze, knapp darueber, mit Zahlen, die keine sind, und mit Dateien, die
jemand absichtlich krumm gebaut hat. Die Seite ist oeffentlich - jede dieser
Eingaben kann ankommen.
"""

from __future__ import annotations

import datetime as dt
import io
import json
import math
import uuid
import zipfile
from typing import Any

import pytest
from homepi_core.auth.passwoerter import hashe_token
from pydantic import ValidationError

from homepi_quiz import austausch, dienst
from homepi_quiz.schemas import (
    AntwortEingabe,
    AuswahlDaten,
    FreitextDaten,
    HotspotDaten,
    Option,
    Paar,
    SchaetzDaten,
    SortierDaten,
    ZahlDaten,
    Ziel,
    ZuordnenDaten,
)

JETZT = dt.datetime(2026, 11, 29, 20, 0, tzinfo=dt.UTC)
FRAGE_ID = uuid.UUID("00000000-0000-0000-0000-000000000002")


# ======================================================= Namen


class TestNamenGrenzen:
    def test_genau_die_hoechstlaenge_geht(self) -> None:
        name = "A" * dienst.MAX_NAMENSLAENGE
        assert dienst.pruefe_spielername(name)[0] == name

    def test_ein_zeichen_mehr_nicht(self) -> None:
        with pytest.raises(dienst.NameUngueltig, match="höchstens"):
            dienst.pruefe_spielername("A" * (dienst.MAX_NAMENSLAENGE + 1))

    def test_die_laenge_zaehlt_nach_dem_zusammenziehen(self) -> None:
        # Viele Leerzeichen dazwischen machen einen Namen nicht zu lang.
        anzeige, _ = dienst.pruefe_spielername("Anna" + " " * 40 + "Lena")
        assert anzeige == "Anna Lena"

    def test_nur_leerraum_ist_kein_name(self) -> None:
        with pytest.raises(dienst.NameUngueltig):
            dienst.pruefe_spielername(" \t\n ")

    def test_zeilenumbruch_und_tab_werden_zu_leerzeichen(self) -> None:
        assert dienst.pruefe_spielername("Anna\tLena\n")[0] == "Anna Lena"

    def test_zusammengesetzte_akzente_sind_derselbe_name(self) -> None:
        # "é" als ein Zeichen und als "e" plus Akzent sehen gleich aus.
        assert dienst.pruefe_spielername("René")[1] == dienst.pruefe_spielername("René")[1]

    def test_emoji_sind_erlaubt(self) -> None:
        assert dienst.pruefe_spielername("Anna 🎉")[0] == "Anna 🎉"

    @pytest.mark.parametrize("zeichen", ["​", "‍", "‮", "﻿", "\x00"])
    def test_unsichtbare_und_richtungszeichen_nicht(self, zeichen: str) -> None:
        # ‮ dreht die Schrift um - "Anna" sähe auf der Tafel anders aus,
        # als es dasteht.
        with pytest.raises(dienst.NameUngueltig, match="unsichtbare"):
            dienst.pruefe_spielername(f"An{zeichen}na")


# ======================================================= Codes


class TestCodeGrenzen:
    def test_rundencode_mit_leerraum_aller_art(self) -> None:
        assert dienst.normalisiere_code("\tab c-2 3\n4 ") == "ABC234"

    @pytest.mark.parametrize("code", ["", "ABC23", "ABC2345", "ABC_23", "ÄBC234"])
    def test_falsche_laenge_oder_zeichen_ist_unbekannt(self, code: str) -> None:
        with pytest.raises(dienst.RundeUnbekannt):
            dienst.normalisiere_code(code)

    def test_wiederkehrcode_genau_bis_zum_ablauf_gueltig(self) -> None:
        bis = dienst.wiederkehr_gueltig_bis(JETZT)
        assert dienst.wiederkehr_gilt(bis, bis)
        assert not dienst.wiederkehr_gilt(bis, bis + dt.timedelta(microseconds=1))
        assert not dienst.wiederkehr_gilt(None, JETZT)

    def test_wiederkehrcode_anderer_laenge_bleibt_wie_er_ist(self) -> None:
        assert dienst.normalisiere_wiederkehrcode("abc") == "ABC"
        assert dienst.normalisiere_wiederkehrcode("abcd efgh") == "ABCD-EFGH"

    def test_wiederkehr_ohne_gespeicherten_code(self) -> None:
        assert not dienst.wiederkehr_erlaubt(None, JETZT, "ABCD-EFGH", JETZT)

    def test_moderatorcode_schreibweise(self) -> None:
        assert dienst.normalisiere_moderatorcode(" abcd efgh\tjkmn-pqrs ") == "ABCD-EFGH-JKMN-PQRS"

    @pytest.mark.parametrize("token", [None, "", "   ", "----"])
    def test_leerer_moderatorcode_leitet_nicht(self, token: str | None) -> None:
        gespeichert = hashe_token(dienst.neuer_moderatorcode())
        assert not dienst.leitung_erlaubt(
            mit_recht=False, gespeicherter_hash=gespeichert, token=token
        )

    def test_mit_recht_auch_ohne_moderation(self) -> None:
        assert dienst.leitung_erlaubt(mit_recht=True, gespeicherter_hash=None, token=None)

    def test_moderatorcodes_sind_verschieden(self) -> None:
        assert len({dienst.neuer_moderatorcode() for _ in range(200)}) == 200


# ======================================================= Ablauf


class TestAblaufRaender:
    @pytest.mark.parametrize(
        ("phase", "aktion", "meldung"),
        [
            ("offen", "zeigen", "schon gezeigt"),
            ("gesperrt", "sperren", "nicht offen"),
            ("offen", "oeffnen", "nicht gesperrt"),
            ("aufgeloest", "aufloesen", "schon aufgelöst"),
            ("aufgeloest", "zeigen", "schon gezeigt"),
        ],
    )
    def test_doppelte_handgriffe_werden_erklaert(
        self, phase: dienst.Phase, aktion: str, meldung: str
    ) -> None:
        with pytest.raises(dienst.AktionNichtMoeglich, match=meldung):
            dienst.naechste_phase("laeuft", phase, aktion)

    def test_unbekannte_aktion(self) -> None:
        with pytest.raises(dienst.AktionNichtMoeglich, match="Unbekannte Aktion"):
            dienst.naechste_phase("laeuft", "offen", "tanzen")

    def test_beenden_laesst_eine_verdeckte_frage_verdeckt(self) -> None:
        assert dienst.naechste_phase("laeuft", "bereit", "beenden") == "bereit"
        assert dienst.naechste_phase("laeuft", "keine", "beenden") == "keine"

    def test_auch_in_der_lobby_laesst_sich_waehlen(self) -> None:
        assert dienst.naechste_phase("lobby", "keine", "waehlen") == "bereit"

    def test_frist_genau_mit_kulanz_zaehlt_noch(self) -> None:
        frist = JETZT
        dienst.pruefe_antwort_erlaubt("laeuft", "offen", "freitext", frist, frist + dienst.KULANZ)
        with pytest.raises(dienst.AntwortNichtMoeglich, match="abgelaufen"):
            dienst.pruefe_antwort_erlaubt(
                "laeuft",
                "offen",
                "freitext",
                frist,
                frist + dienst.KULANZ + dt.timedelta(microseconds=1),
            )

    @pytest.mark.parametrize(
        ("status", "phase", "meldung"),
        [
            ("lobby", "keine", "läuft gerade nicht"),
            ("beendet", "aufgeloest", "läuft gerade nicht"),
            ("laeuft", "bereit", "keine Frage offen"),
            ("laeuft", "aufgeloest", "keine Frage offen"),
        ],
    )
    def test_antwort_ausserhalb_der_offenen_frage(
        self, status: dienst.Rundenstatus, phase: dienst.Phase, meldung: str
    ) -> None:
        with pytest.raises(dienst.AntwortNichtMoeglich, match=meldung):
            dienst.pruefe_antwort_erlaubt(status, phase, "freitext", None, JETZT)

    def test_kein_timer_ohne_zeitlimit_auch_wenn_gewuenscht(self) -> None:
        assert dienst.frist_fuer(None, True, JETZT) is None
        assert dienst.frist_fuer(30, False, JETZT) is None

    def test_verbunden_genau_an_der_grenze(self) -> None:
        assert dienst.verbunden(JETZT - dienst.VERBUNDEN_FENSTER, JETZT)
        assert not dienst.verbunden(
            JETZT - dienst.VERBUNDEN_FENSTER - dt.timedelta(seconds=1), JETZT
        )


# ======================================================= Antworten


class TestAntwortRaender:
    @pytest.mark.parametrize("zahl", [math.nan, math.inf, -math.inf])
    def test_keine_zahl_ist_keine_antwort(self, zahl: float) -> None:
        with pytest.raises(dienst.AntwortUngueltig):
            dienst.pruefe_antwort(ZahlDaten(loesung=3), AntwortEingabe(zahl=zahl))

    @pytest.mark.parametrize("zahl", [math.nan, math.inf])
    def test_schaetzung_ohne_echte_zahl(self, zahl: float) -> None:
        daten = SchaetzDaten(minimum=0, maximum=10, loesung=5)
        with pytest.raises(dienst.AntwortUngueltig):
            dienst.pruefe_antwort(daten, AntwortEingabe(zahl=zahl))

    def test_schaetzung_genau_auf_den_grenzen(self) -> None:
        daten = SchaetzDaten(minimum=0, maximum=10, loesung=5)
        assert dienst.pruefe_antwort(daten, AntwortEingabe(zahl=0)) == {"zahl": 0}
        assert dienst.pruefe_antwort(daten, AntwortEingabe(zahl=10)) == {"zahl": 10}
        with pytest.raises(dienst.AntwortUngueltig, match="zwischen 0 und 10"):
            dienst.pruefe_antwort(daten, AntwortEingabe(zahl=10.000001))

    @pytest.mark.parametrize("auswahl", [[-1], [2], [0, 5]])
    def test_auswahl_ausserhalb(self, auswahl: list[int]) -> None:
        daten = AuswahlDaten(optionen=[Option(text="A", richtig=True), Option(text="B")])
        with pytest.raises(dienst.AntwortUngueltig, match="gibt es nicht"):
            dienst.pruefe_antwort(daten, AntwortEingabe(auswahl=auswahl))

    def test_dieselbe_option_doppelt_ist_eine(self) -> None:
        daten = AuswahlDaten(optionen=[Option(text="A", richtig=True), Option(text="B")])
        assert dienst.pruefe_antwort(daten, AntwortEingabe(auswahl=[1, 1])) == {"auswahl": [1]}

    def test_hotspot_braucht_beide_koordinaten(self) -> None:
        daten = HotspotDaten(ziele=[Ziel(x=50, y=50)])
        with pytest.raises(dienst.AntwortUngueltig):
            dienst.pruefe_antwort(daten, AntwortEingabe(x=10))

    def test_sortieren_ein_element_doppelt(self) -> None:
        daten = SortierDaten(elemente=["a", "b"])
        erstes = dienst.elementkennung(FRAGE_ID, 0)
        with pytest.raises(dienst.AntwortUngueltig):
            dienst.pruefe_antwort(daten, AntwortEingabe(reihenfolge=[erstes, erstes]), FRAGE_ID)

    def test_sortieren_mit_kennung_einer_anderen_frage(self) -> None:
        daten = SortierDaten(elemente=["a", "b"])
        fremd = [dienst.elementkennung(uuid.uuid4(), i) for i in range(2)]
        with pytest.raises(dienst.AntwortUngueltig):
            dienst.pruefe_antwort(daten, AntwortEingabe(reihenfolge=fremd), FRAGE_ID)

    def test_zuordnen_mit_fuehrender_null_im_index(self) -> None:
        daten = ZuordnenDaten(paare=[Paar(links="A", rechts="1"), Paar(links="B", rechts="2")])
        rechts = [dienst.rechtskennung(FRAGE_ID, i) for i in range(2)]
        with pytest.raises(dienst.AntwortUngueltig):
            dienst.pruefe_antwort(
                daten, AntwortEingabe(zuordnung={"00": rechts[0], "1": rechts[1]}), FRAGE_ID
            )

    def test_anzeige_uebersteht_kaputte_gespeicherte_werte(self) -> None:
        # Nach einer Typaenderung der Frage passen alte Antworten nicht mehr.
        zuordnen = ZuordnenDaten(paare=[Paar(links="A", rechts="1"), Paar(links="B", rechts="2")])
        assert dienst.anzeige(zuordnen, {"zuordnung": {"x": "y", "9": "z"}}, FRAGE_ID) == ""
        assert dienst.anzeige(HotspotDaten(ziele=[Ziel(x=1, y=1)]), {"x": "a"}, FRAGE_ID) == ""
        assert dienst.anzeige(ZahlDaten(loesung=1), {"text": "drei"}, FRAGE_ID) == ""


# ======================================================= Bewertung


class TestBewertungRaender:
    def test_toleranz_genau_auf_der_grenze_mit_kommazahlen(self) -> None:
        # 1,3 - 1,2 ist im Rechner 0,10000000000000009. Wer genau an der
        # Grenze liegt, liegt richtig - so steht es auf der Tafel.
        daten = ZahlDaten(loesung=1.2, toleranz=0.1)
        ergebnis = dienst.bewerte(daten, 2, {"a": {"zahl": 1.3}, "b": {"zahl": 1.1}}, FRAGE_ID)
        assert ergebnis["a"].richtig
        assert ergebnis["b"].richtig

    def test_toleranz_null_verlangt_genau_die_zahl(self) -> None:
        daten = ZahlDaten(loesung=3)
        ergebnis = dienst.bewerte(daten, 1, {"a": {"zahl": 3.0}, "b": {"zahl": 3.01}}, FRAGE_ID)
        assert ergebnis["a"].richtig and not ergebnis["b"].richtig

    def test_schaetzung_gleich_weit_darueber_und_darunter(self) -> None:
        daten = SchaetzDaten(minimum=0, maximum=100, loesung=50)
        ergebnis = dienst.bewerte(
            daten, 3, {"a": {"zahl": 40}, "b": {"zahl": 60}, "c": {"zahl": 70}}, FRAGE_ID
        )
        assert ergebnis["a"].punkte == ergebnis["b"].punkte == 3
        assert ergebnis["c"].punkte == 0

    def test_schaetzung_ohne_gueltige_zahl_gewinnt_niemand(self) -> None:
        # Etwa nach einer Typaenderung: gespeichert ist Text, keine Zahl.
        daten = SchaetzDaten(minimum=0, maximum=100, loesung=50)
        ergebnis = dienst.bewerte(daten, 3, {"a": {"text": "fuenfzig"}}, FRAGE_ID)
        assert ergebnis["a"].punkte == 0
        assert ergebnis["a"].richtig is False

    def test_freitext_trotz_leerraum_und_sonderformen(self) -> None:
        daten = FreitextDaten(loesungen=["Straße"])
        ergebnis = dienst.bewerte(
            daten, 1, {"a": {"text": "  STRASSE "}, "b": {"text": "Strase"}}, FRAGE_ID
        )
        assert ergebnis["a"].richtig and not ergebnis["b"].richtig

    def test_hotspot_genau_auf_dem_rand(self) -> None:
        daten = HotspotDaten(ziele=[Ziel(x=50, y=50, radius=10)])
        ergebnis = dienst.bewerte(
            daten, 1, {"rand": {"x": 60, "y": 50}, "aussen": {"x": 60.01, "y": 50}}, FRAGE_ID
        )
        assert ergebnis["rand"].richtig and not ergebnis["aussen"].richtig

    def test_hotspot_eines_von_mehreren_zielen_genuegt(self) -> None:
        daten = HotspotDaten(ziele=[Ziel(x=10, y=10, radius=5), Ziel(x=90, y=90, radius=5)])
        assert dienst.bewerte(daten, 1, {"a": {"x": 88, "y": 91}}, FRAGE_ID)["a"].richtig

    def test_mehrfachauswahl_alles_angekreuzt_bringt_nichts(self) -> None:
        daten = AuswahlDaten(
            optionen=[
                Option(text="A", richtig=True),
                Option(text="B", richtig=True),
                Option(text="C"),
                Option(text="D"),
            ]
        )
        ergebnis = dienst.bewerte(daten, 4, {"a": {"auswahl": [0, 1, 2, 3]}}, FRAGE_ID)
        assert ergebnis["a"].punkte == 0
        assert ergebnis["a"].richtig is False

    def test_mehrfachauswahl_halb_richtig_rundet_kaufmaennisch(self) -> None:
        daten = AuswahlDaten(
            optionen=[Option(text="A", richtig=True), Option(text="B", richtig=True)]
        )
        # 1 von 2 bei 3 Punkten: 1,5 -> 2.
        assert dienst.bewerte(daten, 3, {"a": {"auswahl": [0]}}, FRAGE_ID)["a"].punkte == 2

    def test_sortieren_mit_zu_kurzer_liste_zaehlt_anteilig(self) -> None:
        daten = SortierDaten(elemente=["a", "b", "c", "d"])
        richtig = [dienst.elementkennung(FRAGE_ID, i) for i in range(4)]
        ergebnis = dienst.bewerte(daten, 4, {"a": {"reihenfolge": richtig[:2]}}, FRAGE_ID)
        assert ergebnis["a"].punkte == 2
        assert ergebnis["a"].richtig is False

    def test_zuordnen_ohne_gespeicherte_zuordnung(self) -> None:
        daten = ZuordnenDaten(paare=[Paar(links="A", rechts="1"), Paar(links="B", rechts="2")])
        assert dienst.bewerte(daten, 2, {"a": {}}, FRAGE_ID)["a"].punkte == 0

    def test_ohne_antworten_kein_ergebnis(self) -> None:
        assert dienst.bewerte(FreitextDaten(loesungen=["x"]), 1, {}, FRAGE_ID) == {}


# ======================================================= Ranglisten


class TestRanglisteRaender:
    def test_leer(self) -> None:
        assert dienst.rangliste([]) == []

    def test_negative_punkte_stehen_hinten(self) -> None:
        plaetze = dienst.rangliste([("a", "Anna", -2), ("b", "Ben", 0), ("c", "Cem", 3)])
        assert [(p.name, p.rang) for p in plaetze] == [("Cem", 1), ("Ben", 2), ("Anna", 3)]

    def test_alle_gleich_alle_erster(self) -> None:
        assert {p.rang for p in dienst.rangliste([(i, f"S{i}", 0) for i in range(5)])} == {1}

    def test_gleichstand_alphabetisch_ohne_ruecksicht_auf_gross_klein(self) -> None:
        plaetze = dienst.rangliste([("1", "ben", 1), ("2", "Anna", 1), ("3", "cem", 1)])
        assert [p.name for p in plaetze] == ["Anna", "ben", "cem"]

    def test_team_ohne_mitglieder_und_fremde_mitglieder(self) -> None:
        rot, blau = uuid.uuid4(), uuid.uuid4()
        plaetze = dienst.teamrangliste(
            [(rot, "Rot"), (blau, "Blau")], [(rot, 3), (None, 9), (uuid.uuid4(), 9)]
        )
        assert [(t.name, t.punkte, t.mitglieder, t.rang) for t in plaetze] == [
            ("Rot", 3, 1, 1),
            ("Blau", 0, 0, 2),
        ]


# ======================================================= Ergebnisdatei


class TestCsvRaender:
    @pytest.mark.parametrize("wert", ["-", "-Infinity", "-inf", "-nan", "-1+1", "-A1"])
    def test_minus_vor_etwas_anderem_als_einer_zahl(self, wert: str) -> None:
        assert dienst.csv_zelle(wert) == "'" + wert

    @pytest.mark.parametrize("wert", ["-1", "-2,5", "-0.75", "0", "12"])
    def test_zahlen_bleiben_zahlen(self, wert: str) -> None:
        assert dienst.csv_zelle(wert) == wert

    @pytest.mark.parametrize("wert", ["", "Anna", " =1+1", "A=B"])
    def test_harmloses_bleibt(self, wert: str) -> None:
        assert dienst.csv_zelle(wert) == wert

    def test_semikolon_und_anfuehrungszeichen_im_namen(self) -> None:
        csv = dienst.als_csv([["Name"], ['Anna "die Große"; Ben']])
        assert csv.splitlines()[1] == '"Anna ""die Große""; Ben"'

    def test_ohne_spieler_nur_der_kopf(self) -> None:
        assert dienst.ergebnistabelle([], []) == [["Platz", "Name", "Team", "Gesamt"]]


# ======================================================= Medien


class TestMedienRaender:
    def test_mime_mit_zusatz_und_grossbuchstaben(self) -> None:
        assert dienst.pruefe_bild("Image/PNG; charset=binary", 10) == "image/png"

    def test_bild_genau_an_der_grenze(self) -> None:
        assert dienst.pruefe_bild("image/png", dienst.MAX_BILD_BYTES) == "image/png"
        with pytest.raises(dienst.BildUngueltig):
            dienst.pruefe_bild("image/png", dienst.MAX_BILD_BYTES + 1)

    @pytest.mark.parametrize("schluessel", ["option-1\n", "option-01", "option-a", "Option-1"])
    def test_krumme_medienschluessel(self, schluessel: str) -> None:
        daten = _bildauswahl()
        with pytest.raises(dienst.MediumUngueltig):
            dienst.pruefe_medium(schluessel, daten, "image/png", 10)

    def test_leerer_ton(self) -> None:
        with pytest.raises(dienst.BildUngueltig, match="leer"):
            dienst.pruefe_medium("ton", FreitextDaten(), "audio/mpeg", 0)


def _bildauswahl() -> Any:
    from homepi_quiz.schemas import BildauswahlDaten, BildOption

    return BildauswahlDaten(optionen=[BildOption(richtig=True), BildOption()])


# ======================================================= Starten und Aufraeumen


class TestGrenzenOhneKonto:
    def test_runden_bis_zur_grenze(self) -> None:
        dienst.pruefe_neue_runde(dienst.MAX_RUNDEN_OHNE_KONTO - 1)
        with pytest.raises(dienst.ZuVieleRunden):
            dienst.pruefe_neue_runde(dienst.MAX_RUNDEN_OHNE_KONTO)

    def test_paket_genau_an_der_grenze(self) -> None:
        dienst.pruefe_eigenes_paket(dienst.MAX_EIGENES_PAKET)
        with pytest.raises(dienst.PaketZuGross):
            dienst.pruefe_eigenes_paket(dienst.MAX_EIGENES_PAKET + 1)

    def test_genau_achtundvierzig_stunden_sind_noch_nicht_vorbei(self) -> None:
        assert not dienst.runde_abgelaufen(JETZT - dienst.RUHEZEIT, JETZT)
        assert dienst.runde_abgelaufen(JETZT - dienst.RUHEZEIT - dt.timedelta(seconds=1), JETZT)

    def test_aktivitaet_genau_im_takt(self) -> None:
        assert dienst.aktivitaet_merken(JETZT - dienst.AKTIVITAET_TAKT, JETZT)
        assert not dienst.aktivitaet_merken(
            JETZT - dienst.AKTIVITAET_TAKT + dt.timedelta(seconds=1), JETZT
        )

    def test_spielerzahl_genau_an_der_grenze(self) -> None:
        dienst.pruefe_spielerzahl(dienst.MAX_SPIELER - 1)
        with pytest.raises(dienst.RundeVoll):
            dienst.pruefe_spielerzahl(dienst.MAX_SPIELER)


# ======================================================= Mischen


class TestMischen:
    @pytest.mark.parametrize("anzahl", range(2, 9))
    def test_nie_in_der_richtigen_reihenfolge(self, anzahl: int) -> None:
        texte = [str(i) for i in range(anzahl)]
        for _ in range(50):
            frage = uuid.uuid4()
            gemischt = [e.text for e in dienst.gemischt(frage, texte)]
            assert gemischt != texte
            assert sorted(gemischt) == sorted(texte)

    def test_immer_dieselbe_mischung_je_frage(self) -> None:
        texte = ["a", "b", "c", "d"]
        assert dienst.gemischt(FRAGE_ID, texte) == dienst.gemischt(FRAGE_ID, texte)

    def test_gleiche_texte_bleiben_unterscheidbar(self) -> None:
        kennungen = {e.kennung for e in dienst.gemischt(FRAGE_ID, ["x", "x", "x"])}
        assert len(kennungen) == 3


# ======================================================= Fragedaten


class TestFragedatenRaender:
    @pytest.mark.parametrize(
        "felder",
        [
            {"minimum": 0, "maximum": math.inf, "loesung": 5},
            {"minimum": -math.inf, "maximum": 10, "loesung": 5},
            {"minimum": 0, "maximum": 10, "loesung": math.nan},
            {"minimum": 0, "maximum": 10, "loesung": 5, "schritt": math.inf},
        ],
    )
    def test_schaetzung_nur_mit_endlichen_zahlen(self, felder: dict[str, float]) -> None:
        with pytest.raises(ValidationError):
            SchaetzDaten(**felder)

    @pytest.mark.parametrize(
        "felder",
        [{"loesung": math.inf}, {"loesung": math.nan}, {"loesung": 1, "toleranz": math.inf}],
    )
    def test_zahlfrage_nur_mit_endlichen_zahlen(self, felder: dict[str, float]) -> None:
        with pytest.raises(ValidationError):
            ZahlDaten(**felder)

    def test_ziel_ausserhalb_des_bildes(self) -> None:
        for felder in ({"x": -1, "y": 0}, {"x": 0, "y": 101}, {"x": math.nan, "y": 1}):
            with pytest.raises(ValidationError):
                Ziel(**felder)

    def test_minimum_gleich_maximum(self) -> None:
        with pytest.raises(ValidationError, match="Minimum"):
            SchaetzDaten(minimum=5, maximum=5, loesung=5)


# ======================================================= Import


def _zip(dateien: dict[str, bytes | str]) -> bytes:
    puffer = io.BytesIO()
    with zipfile.ZipFile(puffer, "w") as archiv:
        for name, inhalt in dateien.items():
            archiv.writestr(name, inhalt)
    return puffer.getvalue()


def _battlenet(*fragen: dict[str, Any]) -> bytes:
    return json.dumps({"title": "T", "questions": list(fragen)}).encode()


def _eigenes(frage: dict[str, Any], dateien: dict[str, bytes] | None = None) -> bytes:
    katalog = {"format": "homepi-quiz", "version": 1, "titel": "Eigen", "fragen": [frage]}
    return _zip({"katalog.json": json.dumps(katalog), **(dateien or {})})


FREITEXT: dict[str, Any] = {
    "text": "Hauptstadt?",
    "punkte": 1,
    "daten": {"typ": "freitext", "loesungen": ["Paris"]},
}


class TestImportRaender:
    @pytest.mark.parametrize("roh", [b"", b"   ", b"[1, 2]", b"nur Text"])
    def test_kein_quiz(self, roh: bytes) -> None:
        with pytest.raises(austausch.ImportUngueltig):
            austausch.lies_paket(roh)

    def test_json_mit_bom_und_leerraum(self) -> None:
        roh = "﻿  ".encode() + _battlenet(
            {"type": "text", "question": "Q", "correctAnswerText": "A"}
        )
        assert len(austausch.lies_paket(roh).fragen) == 1

    def test_kaputtes_zip(self) -> None:
        with pytest.raises(austausch.ImportUngueltig, match="beschädigt"):
            austausch.lies_paket(b"PK\x03\x04kaputt")

    def test_zip_ohne_quiz(self) -> None:
        with pytest.raises(austausch.ImportUngueltig, match="fehlt"):
            austausch.lies_paket(_zip({"liesmich.txt": "hallo"}))

    def test_fragen_sind_keine_liste(self) -> None:
        with pytest.raises(austausch.ImportUngueltig, match="keine Liste"):
            austausch.lies_paket(json.dumps({"questions": {"a": 1}}).encode())

    def test_titel_fehlt_oder_ist_zu_lang(self) -> None:
        assert austausch.lies_paket(json.dumps({"questions": []}).encode()).titel == (
            "Battle.Net-Quiz"
        )
        lang = json.dumps({"title": "x" * 300, "questions": []}).encode()
        assert len(austausch.lies_paket(lang).titel) == 120

    @pytest.mark.parametrize("punkte", ["Infinity", "-Infinity", "NaN", 1e400, "abc", None, -3])
    def test_unsinnige_punkte_werden_zu_einem_gueltigen_wert(self, punkte: object) -> None:
        roh = _battlenet(
            {"type": "text", "question": "Q", "correctAnswerText": "A", "points": punkte}
        )
        paket = austausch.lies_paket(roh)
        assert len(paket.fragen) == 1
        assert 1 <= paket.fragen[0].eingabe.punkte <= 100

    def test_punkte_als_rohes_infinity_im_json(self) -> None:
        # Pythons json liest auch das nackte Infinity - ein Battle.Net-Export
        # schreibt so etwas nicht, eine gebastelte Datei schon.
        roh = b'{"questions": [{"type": "text", "question": "Q", "points": Infinity}]}'
        assert austausch.lies_paket(roh).fragen[0].eingabe.punkte >= 1

    def test_schieberegler_ohne_endliche_grenzen_wird_nicht_uebernommen(self) -> None:
        roh = b'{"questions": [{"type": "slider", "question": "Q", "sliderMin": 0, "sliderMax": Infinity, "sliderCorrectValue": 5}]}'
        paket = austausch.lies_paket(roh)
        assert paket.fragen == []
        assert paket.hinweise and "Frage 1" in paket.hinweise[0]

    def test_hotspot_mit_nan_wird_nicht_uebernommen(self) -> None:
        paket = austausch.lies_paket(
            _battlenet({"type": "hotspot", "question": "Q", "hotspotX": "NaN", "hotspotY": 5})
        )
        assert paket.fragen == []

    def test_auswahl_ohne_richtige_antwort(self) -> None:
        paket = austausch.lies_paket(
            _battlenet(
                {
                    "type": "multiple-choice",
                    "question": "Q",
                    "answers": [{"text": "A"}, {"text": "B"}],
                }
            )
        )
        assert paket.fragen == []
        assert "richtig" in paket.hinweise[0]

    def test_fremdes_bild_mit_kaputter_adresse_bricht_nichts(self) -> None:
        paket = austausch.lies_paket(
            _battlenet(
                {
                    "type": "text",
                    "question": "Q",
                    "correctAnswerText": "A",
                    "imageUrl": "https://[kaputt",
                }
            )
        )
        assert len(paket.fragen) == 1

    def test_eigenes_paket_unbekannter_version(self) -> None:
        roh = _zip({"katalog.json": json.dumps({"format": "homepi-quiz", "version": 9})})
        with pytest.raises(austausch.ImportUngueltig, match="Version"):
            austausch.lies_paket(roh)

    def test_eigenes_paket_medien_als_liste(self) -> None:
        paket = austausch.lies_paket(_eigenes({**FREITEXT, "medien": ["medien/1-bild.png"]}))
        assert len(paket.fragen) == 1
        assert paket.fragen[0].medien == {}
        assert paket.hinweise

    def test_eigenes_paket_mit_unbekanntem_medienschluessel(self) -> None:
        roh = _eigenes(
            {**FREITEXT, "medien": {"unsinn": "medien/1-x.png"}},
            {"medien/1-x.png": b"\x89PNG"},
        )
        paket = austausch.lies_paket(roh)
        assert paket.fragen[0].medien == {}
        assert paket.hinweise

    def test_eigenes_paket_mit_zu_grossem_bild(self) -> None:
        roh = _eigenes(
            {**FREITEXT, "medien": {"bild": "medien/1-bild.png"}},
            {"medien/1-bild.png": b"\x00" * (dienst.MAX_BILD_BYTES + 1)},
        )
        paket = austausch.lies_paket(roh)
        assert paket.fragen[0].medien == {}
        assert any("MB" in h for h in paket.hinweise)

    def test_eigenes_paket_ton_als_bild(self) -> None:
        roh = _eigenes(
            {**FREITEXT, "medien": {"bild": "medien/1-bild.mp3"}},
            {"medien/1-bild.mp3": b"ID3"},
        )
        assert austausch.lies_paket(roh).fragen[0].medien == {}

    def test_eigenes_paket_gueltige_medien_bleiben(self) -> None:
        roh = _eigenes(
            {**FREITEXT, "medien": {"bild": "medien/1-bild.png", "ton": "medien/1-ton.mp3"}},
            {"medien/1-bild.png": b"\x89PNG", "medien/1-ton.mp3": b"ID3"},
        )
        medien = austausch.lies_paket(roh).fragen[0].medien
        assert set(medien) == {"bild", "ton"}
