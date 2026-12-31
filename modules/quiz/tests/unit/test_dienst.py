"""Die Regeln des Quiz - ohne Datenbank, in Millisekunden."""

from __future__ import annotations

import datetime as dt
import uuid

import pytest

from homepi_quiz import dienst
from homepi_quiz.schemas import (
    AntwortEingabe,
    AuswahlDaten,
    BildauswahlDaten,
    BildDaten,
    BildOption,
    BuzzerDaten,
    FrageAusgabe,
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

JETZT = dt.datetime(2026, 11, 28, 20, 0, tzinfo=dt.UTC)
FRAGE_ID = uuid.UUID("00000000-0000-0000-0000-000000000001")


def _frage(daten, *, punkte: int = 2, hat_bild: bool = False) -> FrageAusgabe:
    return FrageAusgabe(
        id=FRAGE_ID,
        position=0,
        text="Wie heisst die Frage?",
        kategorie="Allgemein",
        punkte=punkte,
        zeitlimit=30,
        hat_bild=hat_bild,
        daten=daten,
    )


# ------------------------------------------------------------- Spielernamen


class TestSpielername:
    def test_wird_getrimmt_und_zusammengezogen(self) -> None:
        assert dienst.pruefe_spielername("  Anna   Lena ") == ("Anna Lena", "anna lena")

    def test_schluessel_ignoriert_gross_und_kleinschreibung(self) -> None:
        assert dienst.pruefe_spielername("ANNA")[1] == dienst.pruefe_spielername("anna")[1]

    def test_schluessel_faltet_auch_sonderformen(self) -> None:
        """ß und ss sind fuer das Auge derselbe Name - also auch hier."""
        assert dienst.pruefe_spielername("Strauß")[1] == dienst.pruefe_spielername("STRAUSS")[1]

    @pytest.mark.parametrize("name", ["", "   ", "a" * 25])
    def test_leer_oder_zu_lang_wird_abgelehnt(self, name: str) -> None:
        with pytest.raises(dienst.NameUngueltig):
            dienst.pruefe_spielername(name)

    def test_steuerzeichen_werden_abgelehnt(self) -> None:
        with pytest.raises(dienst.NameUngueltig):
            dienst.pruefe_spielername("Anna​")

    def test_unsichtbare_doppelgaenger_sind_kein_neuer_name(self) -> None:
        """Ein Name mit vorgesetztem Nullbreitenzeichen saehe auf der Tafel
        genauso aus wie das Original - das waere die Uebernahme durch die
        Hintertuer."""
        with pytest.raises(dienst.NameUngueltig):
            dienst.pruefe_spielername("​Anna")


class TestBeitritt:
    def test_nach_dem_ende_tritt_niemand_mehr_bei(self) -> None:
        dienst.pruefe_beitritt("lobby", offen=True)
        dienst.pruefe_beitritt("laeuft", offen=True)
        with pytest.raises(dienst.AktionNichtMoeglich, match="beendet"):
            dienst.pruefe_beitritt("beendet", offen=True)

    def test_wiederkehr_nur_mit_passendem_gueltigem_code(self) -> None:
        from homepi_core.auth.passwoerter import hashe_token

        code = "ABCD-EFGH"
        gespeichert = hashe_token(code)
        bis = JETZT + dt.timedelta(minutes=5)

        assert dienst.wiederkehr_erlaubt(gespeichert, bis, "abcd efgh", JETZT)
        assert not dienst.wiederkehr_erlaubt(gespeichert, bis, "ABCD-EFGX", JETZT)
        assert not dienst.wiederkehr_erlaubt(
            gespeichert, JETZT - dt.timedelta(seconds=1), code, JETZT
        )
        assert not dienst.wiederkehr_erlaubt(None, bis, code, JETZT)


class TestSpielerzahl:
    def test_bis_zur_grenze_erlaubt(self) -> None:
        dienst.pruefe_spielerzahl(dienst.MAX_SPIELER - 1)

    def test_volle_runde_nimmt_niemanden_mehr(self) -> None:
        with pytest.raises(dienst.RundeVoll):
            dienst.pruefe_spielerzahl(dienst.MAX_SPIELER)


# ------------------------------------------------------------- Codes


class TestCodes:
    def test_rundencode_hat_sechs_eindeutige_zeichen(self) -> None:
        code = dienst.neuer_rundencode()
        assert len(code) == 6
        assert set(code) <= set(dienst.CODEALPHABET)

    def test_alphabet_ohne_verwechsler(self) -> None:
        assert not set("0O1IL") & set(dienst.CODEALPHABET)

    def test_code_wird_beim_eintippen_vergeben(self) -> None:
        assert dienst.normalisiere_code(" ab c-12x ") == "ABC12X"

    def test_unmoeglicher_code_ist_unbekannt(self) -> None:
        with pytest.raises(dienst.RundeUnbekannt):
            dienst.normalisiere_code("zu-lang-fuer-einen-code")

    def test_wiederkehrcode_ist_lesbar_gruppiert(self) -> None:
        code = dienst.neuer_wiederkehrcode()
        assert len(code) == 9 and code[4] == "-"

    def test_wiederkehrcode_vergleich_ignoriert_schreibweise(self) -> None:
        assert dienst.normalisiere_wiederkehrcode("abcd efgh") == "ABCD-EFGH"
        assert dienst.normalisiere_wiederkehrcode("ABCD-EFGH") == "ABCD-EFGH"

    def test_wiederkehrcode_laeuft_ab(self) -> None:
        bis = dienst.wiederkehr_gueltig_bis(JETZT)
        assert dienst.wiederkehr_gilt(bis, JETZT + dt.timedelta(minutes=5))
        assert not dienst.wiederkehr_gilt(bis, JETZT + dt.timedelta(hours=1))
        assert not dienst.wiederkehr_gilt(None, JETZT)


# ------------------------------------------------------------- Ablauf


class TestAblauf:
    def test_erste_frage_startet_die_runde(self) -> None:
        assert dienst.naechste_phase("lobby", "keine", "waehlen") == "bereit"

    def test_zeigen_oeffnet_eine_bereite_frage(self) -> None:
        assert dienst.naechste_phase("laeuft", "bereit", "zeigen") == "offen"

    def test_sperren_und_wieder_oeffnen(self) -> None:
        assert dienst.naechste_phase("laeuft", "offen", "sperren") == "gesperrt"
        assert dienst.naechste_phase("laeuft", "gesperrt", "oeffnen") == "offen"

    @pytest.mark.parametrize("phase", ["offen", "gesperrt"])
    def test_aufloesen_aus_offen_oder_gesperrt(self, phase) -> None:
        assert dienst.naechste_phase("laeuft", phase, "aufloesen") == "aufgeloest"

    def test_aufloesen_vor_dem_zeigen_geht_nicht(self) -> None:
        with pytest.raises(dienst.AktionNichtMoeglich, match="noch nicht gezeigt"):
            dienst.naechste_phase("laeuft", "bereit", "aufloesen")

    def test_ohne_frage_gibt_es_nichts_zu_zeigen(self) -> None:
        with pytest.raises(dienst.AktionNichtMoeglich):
            dienst.naechste_phase("lobby", "keine", "zeigen")

    def test_naechste_frage_jederzeit(self) -> None:
        for phase in ("bereit", "offen", "gesperrt", "aufgeloest"):
            assert dienst.naechste_phase("laeuft", phase, "waehlen") == "bereit"

    def test_nach_dem_ende_geht_nichts_mehr(self) -> None:
        with pytest.raises(dienst.AktionNichtMoeglich, match="beendet"):
            dienst.naechste_phase("beendet", "aufgeloest", "waehlen")

    def test_beenden_aus_jeder_phase(self) -> None:
        assert dienst.naechste_phase("laeuft", "offen", "beenden") == "aufgeloest"
        assert dienst.naechste_phase("lobby", "keine", "beenden") == "keine"

    def test_eine_schon_aufgeloeste_frage_kommt_aufgeloest_zurueck(self) -> None:
        """Wer zur vorigen Frage zurueckblaettert, will die Loesung zeigen und
        nicht die Punkte des Abends neu verteilen."""
        assert dienst.phase_nach_wahl(erledigt=True) == "aufgeloest"
        assert dienst.phase_nach_wahl(erledigt=False) == "bereit"

    def test_gesehen_wird_nicht_bei_jedem_abruf_geschrieben(self) -> None:
        assert dienst.gesehen_aktualisieren(None, JETZT)
        assert not dienst.gesehen_aktualisieren(JETZT - dt.timedelta(seconds=3), JETZT)
        assert dienst.gesehen_aktualisieren(JETZT - dt.timedelta(seconds=30), JETZT)

    def test_verbunden_heisst_kuerzlich_gesehen(self) -> None:
        assert dienst.verbunden(JETZT - dt.timedelta(seconds=10), JETZT)
        assert not dienst.verbunden(JETZT - dt.timedelta(minutes=2), JETZT)

    def test_frage_mit_bildpflicht_braucht_ein_bild(self) -> None:
        with pytest.raises(dienst.AktionNichtMoeglich, match="Bild"):
            dienst.pruefe_zeigbar(_frage(HotspotDaten(ziele=[Ziel(x=1, y=1)])))
        dienst.pruefe_zeigbar(_frage(HotspotDaten(ziele=[Ziel(x=1, y=1)]), hat_bild=True))
        dienst.pruefe_zeigbar(_frage(ZahlDaten(loesung=1)))

    def test_frist_nur_mit_timer_und_zeitlimit(self) -> None:
        assert dienst.frist_fuer(30, True, JETZT) == JETZT + dt.timedelta(seconds=30)
        assert dienst.frist_fuer(30, False, JETZT) is None
        assert dienst.frist_fuer(None, True, JETZT) is None


class TestAntwortErlaubt:
    def test_offene_frage_nimmt_antworten(self) -> None:
        dienst.pruefe_antwort_erlaubt("laeuft", "offen", "zahl", None, JETZT)

    @pytest.mark.parametrize("phase", ["bereit", "gesperrt", "aufgeloest"])
    def test_sonst_nicht(self, phase) -> None:
        with pytest.raises(dienst.AntwortNichtMoeglich):
            dienst.pruefe_antwort_erlaubt("laeuft", phase, "zahl", None, JETZT)

    def test_nach_der_frist_nicht_mehr(self) -> None:
        frist = JETZT - dt.timedelta(seconds=5)
        with pytest.raises(dienst.AntwortNichtMoeglich, match="Zeit"):
            dienst.pruefe_antwort_erlaubt("laeuft", "offen", "zahl", frist, JETZT)

    def test_kulanz_fuer_die_letzte_sekunde(self) -> None:
        """Wer bei 0 abschickt, kommt eine halbe Sekunde spaeter an."""
        frist = JETZT - dt.timedelta(milliseconds=800)
        dienst.pruefe_antwort_erlaubt("laeuft", "offen", "zahl", frist, JETZT)

    def test_buzzerfragen_nehmen_keine_antwort(self) -> None:
        with pytest.raises(dienst.AntwortNichtMoeglich, match="Buzzer"):
            dienst.pruefe_antwort_erlaubt("laeuft", "offen", "buzzer", None, JETZT)


# ------------------------------------------------------------- Antworten


class TestAntwortPruefen:
    def test_freitext(self) -> None:
        wert = dienst.pruefe_antwort(
            FreitextDaten(loesungen=["x"]), AntwortEingabe(text="  Paris ")
        )
        assert wert == {"text": "Paris"}

    def test_freitext_ohne_text(self) -> None:
        with pytest.raises(dienst.AntwortUngueltig):
            dienst.pruefe_antwort(FreitextDaten(loesungen=["x"]), AntwortEingabe(zahl=3))

    def test_zahl(self) -> None:
        assert dienst.pruefe_antwort(ZahlDaten(loesung=1), AntwortEingabe(zahl=16)) == {"zahl": 16}

    def test_schaetzung_im_bereich(self) -> None:
        daten = SchaetzDaten(minimum=0, maximum=10, loesung=3.7)
        assert dienst.pruefe_antwort(daten, AntwortEingabe(zahl=4)) == {"zahl": 4}
        with pytest.raises(dienst.AntwortUngueltig, match="zwischen"):
            dienst.pruefe_antwort(daten, AntwortEingabe(zahl=11))

    def test_auswahl_einzeln_nur_eine(self) -> None:
        daten = AuswahlDaten(optionen=[Option(text="a", richtig=True), Option(text="b")])
        assert dienst.pruefe_antwort(daten, AntwortEingabe(auswahl=[1])) == {"auswahl": [1]}
        with pytest.raises(dienst.AntwortUngueltig, match="eine"):
            dienst.pruefe_antwort(daten, AntwortEingabe(auswahl=[0, 1]))

    def test_auswahl_mehrfach_sortiert_und_ohne_doppelte(self) -> None:
        daten = AuswahlDaten(
            optionen=[
                Option(text="a", richtig=True),
                Option(text="b", richtig=True),
                Option(text="c"),
            ]
        )
        assert dienst.pruefe_antwort(daten, AntwortEingabe(auswahl=[2, 0, 2])) == {
            "auswahl": [0, 2]
        }

    def test_auswahl_unbekannte_option(self) -> None:
        daten = AuswahlDaten(optionen=[Option(text="a", richtig=True), Option(text="b")])
        with pytest.raises(dienst.AntwortUngueltig):
            dienst.pruefe_antwort(daten, AntwortEingabe(auswahl=[5]))

    def test_hotspot(self) -> None:
        daten = HotspotDaten(ziele=[Ziel(x=50, y=50)])
        assert dienst.pruefe_antwort(daten, AntwortEingabe(x=10, y=20)) == {"x": 10, "y": 20}
        with pytest.raises(dienst.AntwortUngueltig):
            dienst.pruefe_antwort(daten, AntwortEingabe(x=10))

    def test_sortieren_verlangt_jedes_element_genau_einmal(self) -> None:
        daten = SortierDaten(elemente=["a", "b", "c"])
        kennungen = [dienst.elementkennung(FRAGE_ID, i) for i in (2, 0, 1)]
        wert = dienst.pruefe_antwort(daten, AntwortEingabe(reihenfolge=kennungen), FRAGE_ID)
        assert wert == {"reihenfolge": kennungen}
        with pytest.raises(dienst.AntwortUngueltig):
            dienst.pruefe_antwort(
                daten, AntwortEingabe(reihenfolge=kennungen[:2] + kennungen[:1]), FRAGE_ID
            )

    def test_buzzer_hat_keine_antwort(self) -> None:
        with pytest.raises(dienst.AntwortUngueltig):
            dienst.pruefe_antwort(BuzzerDaten(), AntwortEingabe(text="x"))


class TestAnzeige:
    def test_jede_antwort_als_text(self) -> None:
        auswahl = AuswahlDaten(optionen=[Option(text="Rot", richtig=True), Option(text="Blau")])
        sortier = SortierDaten(elemente=["eins", "zwei"])
        reihen = [dienst.elementkennung(FRAGE_ID, 1), dienst.elementkennung(FRAGE_ID, 0)]

        assert (
            dienst.anzeige(FreitextDaten(loesungen=["x"]), {"text": "Paris"}, FRAGE_ID) == "Paris"
        )
        assert dienst.anzeige(ZahlDaten(loesung=1, einheit="m"), {"zahl": 2.5}, FRAGE_ID) == "2,5 m"
        assert dienst.anzeige(auswahl, {"auswahl": [0, 1]}, FRAGE_ID) == "Rot, Blau"
        assert dienst.anzeige(sortier, {"reihenfolge": reihen}, FRAGE_ID) == "zwei → eins"

    def test_klick_als_abweichung_von_der_loesung(self) -> None:
        daten = HotspotDaten(ziele=[Ziel(x=50, y=50)])
        wert = {"x": 80, "y": 90}
        assert dienst.anzeige(daten, wert, FRAGE_ID, (1000, 1000)) == "Abweichung 500 px"

    def test_ohne_bildmass_verraet_der_klick_nichts(self) -> None:
        # So sieht der Spieler seine eigene Antwort, waehrend die Frage noch
        # offen ist - mit Abweichung koennte er sich herantasten.
        daten = HotspotDaten(ziele=[Ziel(x=50, y=50)])
        assert dienst.anzeige(daten, {"x": 80, "y": 90}, FRAGE_ID) == "Auf das Bild getippt"


class TestAbweichung:
    """Wie weit ein Klick von der Loesung weg war, in Pixeln des Originals."""

    ZIEL = HotspotDaten(ziele=[Ziel(x=50, y=50, radius=10)])

    def test_mitten_im_ziel(self) -> None:
        assert dienst.abweichung(self.ZIEL, {"x": 50, "y": 50}, (1600, 900)) == 0

    def test_beide_richtungen_zaehlen_gleich_viele_pixel(self) -> None:
        # Im Querformat sind 10 % der Hoehe weniger Pixel als 10 % der Breite.
        assert dienst.abweichung(self.ZIEL, {"x": 60, "y": 50}, (1600, 900)) == 160
        assert dienst.abweichung(self.ZIEL, {"x": 50, "y": 60}, (1600, 900)) == 90

    def test_das_naechste_ziel_zaehlt(self) -> None:
        daten = HotspotDaten(ziele=[Ziel(x=10, y=10), Ziel(x=90, y=90)])
        assert dienst.abweichung(daten, {"x": 80, "y": 90}, (100, 100)) == 10

    @pytest.mark.parametrize("wert", [{}, {"x": 5}, {"x": "a", "y": 1}, {"freilos": True}])
    def test_ohne_klick_keine_abweichung(self, wert: dict[str, object]) -> None:
        assert dienst.abweichung(self.ZIEL, wert, (100, 100)) is None

    def test_andere_fragen_haben_keine(self) -> None:
        assert dienst.abweichung(FreitextDaten(), {"text": "x"}, (100, 100)) is None

    def test_ohne_bildmass_keine(self) -> None:
        assert dienst.abweichung(self.ZIEL, {"x": 5, "y": 5}, None) is None


# ------------------------------------------------------------- Bewertung


class TestBewertung:
    def test_freitext_ohne_ruecksicht_auf_schreibweise(self) -> None:
        daten = FreitextDaten(loesungen=["Berlin"])
        ergebnis = dienst.bewerte(
            daten, 2, {"a": {"text": " berlin"}, "b": {"text": "Bonn"}}, FRAGE_ID
        )
        assert ergebnis == {"a": dienst.Bewertung(2, True), "b": dienst.Bewertung(0, False)}

    @pytest.mark.parametrize(
        ("loesung", "getippt"),
        [
            ("Blätter", "Blätter."),
            ("Blätter", "„Blätter“ !"),
            ("Blätter", "Blaetter"),
            ("Weihnachts-Oratorium", "Weihnachts Oratorium"),
            ("Weihnachtsoratorium", "weihnachtsoratorium,"),
            ("Straße", "STRASSE"),
        ],
    )
    def test_freitext_verzeiht_satzzeichen_und_umschrift(self, loesung: str, getippt: str) -> None:
        """Handytastaturen setzen den Punkt von selbst - daran scheitert keine Antwort."""
        daten = FreitextDaten(loesungen=[loesung])
        assert dienst.bewerte(daten, 2, {"a": {"text": getippt}}, FRAGE_ID)["a"].richtig is True

    @pytest.mark.parametrize(
        ("loesung", "getippt"),
        [("C++", "C"), ("!", "?"), ("Blätter", "Blatt"), ("3,5", "35"), ("AC/DC", "ACDC")],
    )
    def test_freitext_wirft_nichts_verschiedenes_zusammen(self, loesung: str, getippt: str) -> None:
        daten = FreitextDaten(loesungen=[loesung])
        assert dienst.bewerte(daten, 2, {"a": {"text": getippt}}, FRAGE_ID)["a"].richtig is False

    def test_grosse_zahlen_ohne_exponent(self) -> None:
        daten = SchaetzDaten(minimum=0, maximum=9_000_000, schritt=1, loesung=1_234_567)
        assert dienst.loesung(daten, FRAGE_ID).anzeige == "1234567"

    def test_zuordnung_als_entwurf_darf_luecken_haben(self) -> None:
        daten = ZuordnenDaten(
            paare=[{"links": "A", "rechts": "1"}, {"links": "B", "rechts": "2"}]  # type: ignore[list-item]
        )
        halb = {"0": dienst.rechtskennung(FRAGE_ID, 0)}
        entwurf = dienst.pruefe_antwort(daten, AntwortEingabe(zuordnung=halb), FRAGE_ID)
        assert entwurf == {"zuordnung": halb}
        assert dienst.bewerte(daten, 2, {"a": entwurf}, FRAGE_ID)["a"].punkte == 1
        with pytest.raises(dienst.AntwortUngueltig):
            dienst.pruefe_antwort(daten, AntwortEingabe(zuordnung=halb, eingeloggt=True), FRAGE_ID)
        with pytest.raises(dienst.AntwortUngueltig):
            dienst.pruefe_antwort(daten, AntwortEingabe(zuordnung={}), FRAGE_ID)

    def test_bildfrage_ohne_loesung_bewertet_die_leitung(self) -> None:
        ergebnis = dienst.bewerte(BildDaten(), 2, {"a": {"text": "Turm"}}, FRAGE_ID)
        assert ergebnis == {"a": dienst.Bewertung(None, None)}

    def test_bildfrage_mit_loesung_wie_freitext(self) -> None:
        ergebnis = dienst.bewerte(
            BildDaten(loesungen=["Turm"]), 2, {"a": {"text": "turm"}}, FRAGE_ID
        )
        assert ergebnis["a"] == dienst.Bewertung(2, True)

    def test_zahl_mit_toleranz(self) -> None:
        daten = ZahlDaten(loesung=100, toleranz=5)
        ergebnis = dienst.bewerte(daten, 1, {"a": {"zahl": 104}, "b": {"zahl": 106}}, FRAGE_ID)
        assert ergebnis["a"].richtig and not ergebnis["b"].richtig

    def test_schaetzung_wer_am_naechsten_liegt_gewinnt(self) -> None:
        daten = SchaetzDaten(minimum=0, maximum=10, loesung=3.7)
        ergebnis = dienst.bewerte(
            daten, 2, {"a": {"zahl": 3}, "b": {"zahl": 4.4}, "c": {"zahl": 8}}, FRAGE_ID
        )
        assert ergebnis["a"] == dienst.Bewertung(2, True)
        assert ergebnis["b"] == dienst.Bewertung(2, True), "Gleich nah heisst beide gewinnen"
        assert ergebnis["c"] == dienst.Bewertung(0, False)

    def test_schaetzung_ohne_antworten(self) -> None:
        assert dienst.bewerte(SchaetzDaten(minimum=0, maximum=1, loesung=0), 2, {}, FRAGE_ID) == {}

    def test_auswahl_einzeln(self) -> None:
        daten = AuswahlDaten(optionen=[Option(text="a", richtig=True), Option(text="b")])
        ergebnis = dienst.bewerte(
            daten, 3, {"a": {"auswahl": [0]}, "b": {"auswahl": [1]}}, FRAGE_ID
        )
        assert ergebnis == {"a": dienst.Bewertung(3, True), "b": dienst.Bewertung(0, False)}

    def test_auswahl_mehrfach_richtig_minus_falsch(self) -> None:
        """+1 je richtige, -1 je falsche, nie unter null - auf die Punkte der
        Frage umgerechnet."""
        daten = AuswahlDaten(
            optionen=[
                Option(text="a", richtig=True),
                Option(text="b", richtig=True),
                Option(text="c"),
                Option(text="d"),
            ]
        )
        ergebnis = dienst.bewerte(
            daten,
            4,
            {
                "alles": {"auswahl": [0, 1]},
                "halb": {"auswahl": [0]},
                "gemischt": {"auswahl": [0, 2]},
                "falsch": {"auswahl": [2, 3]},
            },
            FRAGE_ID,
        )
        assert ergebnis["alles"] == dienst.Bewertung(4, True)
        assert ergebnis["halb"] == dienst.Bewertung(2, False)
        assert ergebnis["gemischt"] == dienst.Bewertung(0, False)
        assert ergebnis["falsch"] == dienst.Bewertung(0, False)

    def test_hotspot_im_kreis(self) -> None:
        daten = HotspotDaten(ziele=[Ziel(x=50, y=50, radius=10)])
        ergebnis = dienst.bewerte(
            daten, 1, {"a": {"x": 55, "y": 55}, "b": {"x": 70, "y": 50}}, FRAGE_ID
        )
        assert ergebnis["a"].richtig and not ergebnis["b"].richtig

    def test_der_treffer_gilt_im_gezeichneten_kreis(self) -> None:
        # Der Radius ist in Prozent der Bildbreite, und so ist der Kreis auch
        # gezeichnet. Im Querformat reicht er deshalb hoeher als 10 % der Hoehe.
        daten = HotspotDaten(ziele=[Ziel(x=50, y=50, radius=10)])
        antworten = {
            "oben_drin": {"x": 50, "y": 65},
            "oben_raus": {"x": 50, "y": 71},
            "rechts_raus": {"x": 61, "y": 50},
        }
        ergebnis = dienst.bewerte(daten, 1, antworten, FRAGE_ID, (2000, 1000))
        assert {k: b.richtig for k, b in ergebnis.items()} == {
            "oben_drin": True,
            "oben_raus": False,
            "rechts_raus": False,
        }

    def test_sortieren_anteilig(self) -> None:
        daten = SortierDaten(elemente=["a", "b", "c", "d"])
        k = [dienst.elementkennung(FRAGE_ID, i) for i in range(4)]
        ergebnis = dienst.bewerte(
            daten,
            4,
            {"alles": {"reihenfolge": k}, "halb": {"reihenfolge": [k[0], k[1], k[3], k[2]]}},
            FRAGE_ID,
        )
        assert ergebnis["alles"] == dienst.Bewertung(4, True)
        assert ergebnis["halb"] == dienst.Bewertung(2, False)

    def test_buzzer_wird_nicht_automatisch_bewertet(self) -> None:
        assert dienst.bewerte(BuzzerDaten(), 3, {"a": {}}, FRAGE_ID) == {}


# ------------------------------------------------------------- Buzzer


class TestBuzzer:
    def test_wer_zuerst_drueckt_ist_dran(self) -> None:
        assert dienst.buzzer_dran([("a", "falsch"), ("b", "wartet"), ("c", "wartet")]) == "b"
        assert dienst.buzzer_dran([("a", "falsch")]) is None
        assert dienst.buzzer_dran([]) is None

    def test_falsch_gebuzzert_gibt_allen_anderen_einen_punkt(self) -> None:
        a, b, c = uuid.uuid4(), uuid.uuid4(), uuid.uuid4()
        assert dienst.buzzer_trost(b, [a, b, c], {}) == [a, c]
        assert dienst.buzzer_trost(a, [a], {}) == []

    def test_trostpunkt_je_team_nur_einmal(self) -> None:
        # Ein Team zaehlt die Summe - je Mitglied ein Punkt belohnte Groesse.
        a, b, c, d, solo = (uuid.uuid4() for _ in range(5))
        rot, blau = uuid.uuid4(), uuid.uuid4()
        team_von = {a: rot, b: rot, c: blau, d: blau}
        assert dienst.buzzer_trost(a, [a, b, c, d, solo], team_von) == [c, solo]

    def test_vor_der_freigabe_zaehlt_kein_druck(self) -> None:
        with pytest.raises(dienst.AntwortNichtMoeglich, match="noch nicht freigegeben"):
            dienst.pruefe_buzzer_erlaubt(
                "laeuft", "offen", "buzzer", frei=False, schon_gedrueckt=False
            )

    def test_freigeben_nur_bei_gezeigter_buzzerfrage(self) -> None:
        dienst.pruefe_buzzer_freigabe("buzzer", "offen", frei=False)
        with pytest.raises(dienst.AktionNichtMoeglich, match="keine Buzzerfrage"):
            dienst.pruefe_buzzer_freigabe("zahl", "offen", frei=False)
        for phase in ("bereit", "gesperrt", "aufgeloest"):
            with pytest.raises(dienst.AktionNichtMoeglich, match="nicht offen"):
                dienst.pruefe_buzzer_freigabe("buzzer", phase, frei=False)
        with pytest.raises(dienst.AktionNichtMoeglich, match="schon frei"):
            dienst.pruefe_buzzer_freigabe("buzzer", "offen", frei=True)

    def test_buzzern_nur_bei_offener_buzzerfrage(self) -> None:
        dienst.pruefe_buzzer_erlaubt("laeuft", "offen", "buzzer", frei=True, schon_gedrueckt=False)
        with pytest.raises(dienst.AntwortNichtMoeglich):
            dienst.pruefe_buzzer_erlaubt(
                "laeuft", "offen", "zahl", frei=True, schon_gedrueckt=False
            )
        with pytest.raises(dienst.AntwortNichtMoeglich):
            dienst.pruefe_buzzer_erlaubt(
                "laeuft", "gesperrt", "buzzer", frei=True, schon_gedrueckt=False
            )

    def test_jeder_nur_einmal(self) -> None:
        with pytest.raises(dienst.AntwortNichtMoeglich, match="schon"):
            dienst.pruefe_buzzer_erlaubt(
                "laeuft", "offen", "buzzer", frei=True, schon_gedrueckt=True
            )

    def test_urteil_braucht_jemanden_der_dran_ist(self) -> None:
        with pytest.raises(dienst.AktionNichtMoeglich):
            dienst.pruefe_buzzer_urteil("buzzer", "offen", None)
        with pytest.raises(dienst.AktionNichtMoeglich):
            dienst.pruefe_buzzer_urteil("zahl", "offen", "a")
        dienst.pruefe_buzzer_urteil("buzzer", "gesperrt", "a")


# ------------------------------------------------------------- Rangliste


class TestRangliste:
    def test_gleiche_punkte_teilen_sich_den_platz(self) -> None:
        plaetze = dienst.rangliste(
            [("a", "Zoe", 3), ("b", "anna", 5), ("c", "Ben", 3), ("d", "Dan", 1)]
        )
        assert [(p.name, p.rang) for p in plaetze] == [
            ("anna", 1),
            ("Ben", 2),
            ("Zoe", 2),
            ("Dan", 4),
        ]
        assert plaetze[0].schluessel == "b"


# ------------------------------------------------------------- Oeffentliche Sicht


class TestOeffentlicheFrage:
    def test_vor_dem_zeigen_nur_nummer_und_kategorie(self) -> None:
        sicht = dienst.oeffentliche_frage(_frage(ZahlDaten(loesung=16)), 2, 10, "bereit")
        assert sicht.nummer == 3 and sicht.anzahl == 10
        assert sicht.text is None
        assert sicht.loesung is None

    def test_offen_ohne_loesung(self) -> None:
        daten = AuswahlDaten(
            optionen=[
                Option(text="Rot", richtig=True),
                Option(text="Blau", richtig=True),
                Option(text="Grün"),
            ]
        )
        sicht = dienst.oeffentliche_frage(_frage(daten), 0, 1, "offen")
        assert sicht.text == "Wie heisst die Frage?"
        assert sicht.optionen == ["Rot", "Blau", "Grün"]
        assert sicht.mehrfach
        assert sicht.loesung is None
        assert "richtig" not in sicht.model_dump_json()

    def test_aufgeloest_mit_loesung(self) -> None:
        sicht = dienst.oeffentliche_frage(
            _frage(ZahlDaten(loesung=16, toleranz=1)), 0, 1, "aufgeloest"
        )
        assert sicht.loesung is not None
        assert sicht.loesung.zahl == 16
        assert sicht.loesung.anzeige == "16 (± 1)"

    def test_sortieren_gemischt_und_ohne_verraeterische_kennung(self) -> None:
        daten = SortierDaten(elemente=["a", "b", "c", "d", "e", "f"])
        sicht = dienst.oeffentliche_frage(_frage(daten), 0, 1, "offen")
        assert sorted(e.text for e in sicht.elemente) == ["a", "b", "c", "d", "e", "f"]
        assert [e.text for e in sicht.elemente] != ["a", "b", "c", "d", "e", "f"]
        assert all(not e.kennung.isdigit() for e in sicht.elemente)
        # Jedes Mal dieselbe Mischung, sonst springt die Liste beim Neuladen.
        assert dienst.oeffentliche_frage(_frage(daten), 0, 1, "offen").elemente == sicht.elemente

    def test_schaetzung_zeigt_den_bereich(self) -> None:
        daten = SchaetzDaten(minimum=0, maximum=10, schritt=0.5, loesung=3, einheit="Mio")
        sicht = dienst.oeffentliche_frage(_frage(daten), 0, 1, "offen")
        assert (sicht.minimum, sicht.maximum, sicht.schritt, sicht.einheit) == (0, 10, 0.5, "Mio")

    def test_loesung_jedes_typs_lesbar(self) -> None:
        assert dienst.loesung(FreitextDaten(loesungen=["Berlin", "berlin"]), FRAGE_ID).anzeige == (
            "Berlin / berlin"
        )
        assert dienst.loesung(BuzzerDaten(loesung="Zugspitze"), FRAGE_ID).anzeige == "Zugspitze"
        assert dienst.loesung(BildDaten(), FRAGE_ID).anzeige == "Bewertet die Spielleitung"
        assert dienst.loesung(
            AuswahlDaten(optionen=[Option(text="a"), Option(text="b", richtig=True)]), FRAGE_ID
        ).optionen == [1]
        assert dienst.loesung(SortierDaten(elemente=["x", "y"]), FRAGE_ID).anzeige == "x → y"
        assert dienst.loesung(HotspotDaten(ziele=[Ziel(x=1, y=2)]), FRAGE_ID).ziele
        assert dienst.loesung(
            SchaetzDaten(minimum=0, maximum=9, loesung=3.5, einheit="kg"), FRAGE_ID
        ).anzeige == ("3,5 kg")


# ------------------------------------------------------------- Bilder und Kataloge


class TestBild:
    def test_bild_umschalten_nur_wenn_eines_da_ist(self) -> None:
        dienst.pruefe_bild_vorhanden(True)
        with pytest.raises(dienst.AktionNichtMoeglich):
            dienst.pruefe_bild_vorhanden(False)

    def test_spieler_sehen_das_bild_erst_mit_der_frage(self) -> None:
        assert dienst.bild_oeffentlich("offen", True)
        assert dienst.bild_oeffentlich("aufgeloest", True)
        assert not dienst.bild_oeffentlich("offen", False)
        assert not dienst.bild_oeffentlich("bereit", True), (
            "Vor dem Zeigen verraet das Bild die Frage"
        )

    def test_gaengige_formate(self) -> None:
        assert dienst.pruefe_bild("image/png", 1000) == "image/png"
        assert dienst.pruefe_bild("image/jpeg; charset=binary", 1000) == "image/jpeg"

    def test_kein_svg(self) -> None:
        """SVG kann Skript enthalten - ein Bild aus einem Quizkatalog soll die
        Seite nicht uebernehmen koennen."""
        with pytest.raises(dienst.BildUngueltig):
            dienst.pruefe_bild("image/svg+xml", 1000)

    def test_zu_gross_oder_leer(self) -> None:
        with pytest.raises(dienst.BildUngueltig, match="MB"):
            dienst.pruefe_bild("image/png", dienst.MAX_BILD_BYTES + 1)
        with pytest.raises(dienst.BildUngueltig):
            dienst.pruefe_bild("image/png", 0)


class TestKatalog:
    def test_reihenfolge_muss_alle_fragen_nennen(self) -> None:
        a, b = uuid.uuid4(), uuid.uuid4()
        dienst.pruefe_reihenfolge([a, b], [b, a])
        with pytest.raises(dienst.ReihenfolgeUngueltig):
            dienst.pruefe_reihenfolge([a, b], [a])
        with pytest.raises(dienst.ReihenfolgeUngueltig):
            dienst.pruefe_reihenfolge([a, b], [a, a])

    def test_katalog_mit_laufender_runde_bleibt(self) -> None:
        dienst.pruefe_katalog_loeschbar(0)
        with pytest.raises(dienst.KatalogInBenutzung):
            dienst.pruefe_katalog_loeschbar(1)

    def test_runde_braucht_fragen(self) -> None:
        with pytest.raises(dienst.KatalogLeer):
            dienst.pruefe_katalog_spielbar(0)
        dienst.pruefe_katalog_spielbar(3)


# ===================================================================== Ausbau


ZUORDNEN = ZuordnenDaten(
    paare=[Paar(links="A", rechts="1"), Paar(links="B", rechts="2"), Paar(links="C", rechts="3")]
)
BILDAUSWAHL = BildauswahlDaten(
    optionen=[BildOption(text="Karte A", richtig=True), BildOption(text="Karte B")]
)


def _richtige_zuordnung() -> dict[str, str]:
    return {str(i): dienst.rechtskennung(FRAGE_ID, i) for i in range(3)}


class TestZuordnen:
    def test_rechte_kennung_verraet_nichts_und_unterscheidet_sich_von_sortieren(self) -> None:
        assert dienst.rechtskennung(FRAGE_ID, 0) != dienst.elementkennung(FRAGE_ID, 0)
        assert not dienst.rechtskennung(FRAGE_ID, 0).isdigit()

    def test_antwort_braucht_jede_zeile_mit_gueltiger_kennung(self) -> None:
        wert = dienst.pruefe_antwort(
            ZUORDNEN, AntwortEingabe(zuordnung=_richtige_zuordnung()), FRAGE_ID
        )
        assert wert == {"zuordnung": _richtige_zuordnung()}
        with pytest.raises(dienst.AntwortUngueltig):
            dienst.pruefe_antwort(ZUORDNEN, AntwortEingabe(zuordnung={"0": "x"}), FRAGE_ID)
        unvollstaendig = dict(list(_richtige_zuordnung().items())[:2])
        with pytest.raises(dienst.AntwortUngueltig):
            dienst.pruefe_antwort(
                ZUORDNEN, AntwortEingabe(zuordnung=unvollstaendig, eingeloggt=True), FRAGE_ID
            )

    def test_doppelt_vergebenes_gegenstueck_ist_ungueltig(self) -> None:
        k = dienst.rechtskennung(FRAGE_ID, 0)
        with pytest.raises(dienst.AntwortUngueltig, match="einmal"):
            dienst.pruefe_antwort(
                ZUORDNEN, AntwortEingabe(zuordnung={"0": k, "1": k, "2": k}), FRAGE_ID
            )

    def test_bewertung_anteilig(self) -> None:
        r = [dienst.rechtskennung(FRAGE_ID, i) for i in range(3)]
        ergebnis = dienst.bewerte(
            ZUORDNEN,
            3,
            {
                "alles": {"zuordnung": _richtige_zuordnung()},
                "eins": {"zuordnung": {"0": r[0], "1": r[2], "2": r[1]}},
            },
            FRAGE_ID,
        )
        assert ergebnis["alles"] == dienst.Bewertung(3, True)
        assert ergebnis["eins"] == dienst.Bewertung(1, False)

    def test_oeffentlich_links_geordnet_rechts_gemischt(self) -> None:
        sicht = dienst.oeffentliche_frage(_frage(ZUORDNEN), 0, 1, "offen")
        assert sicht.links == ["A", "B", "C"]
        assert sorted(e.text for e in sicht.rechts) == ["1", "2", "3"]
        assert [e.text for e in sicht.rechts] != ["1", "2", "3"]
        assert sicht.loesung is None

    def test_loesung_und_anzeige(self) -> None:
        assert dienst.loesung(ZUORDNEN, FRAGE_ID).anzeige == "A → 1, B → 2, C → 3"
        assert dienst.loesung(ZUORDNEN, FRAGE_ID).zuordnung == _richtige_zuordnung()
        r = dienst.rechtskennung(FRAGE_ID, 1)
        assert dienst.anzeige(ZUORDNEN, {"zuordnung": {"0": r}}, FRAGE_ID) == "A → 2"


class TestBildauswahl:
    def test_wie_auswahl(self) -> None:
        assert dienst.pruefe_antwort(BILDAUSWAHL, AntwortEingabe(auswahl=[0])) == {"auswahl": [0]}
        ergebnis = dienst.bewerte(
            BILDAUSWAHL, 2, {"a": {"auswahl": [0]}, "b": {"auswahl": [1]}}, FRAGE_ID
        )
        assert ergebnis == {"a": dienst.Bewertung(2, True), "b": dienst.Bewertung(0, False)}

    def test_oeffentlich_nur_die_alternativtexte_ohne_richtig(self) -> None:
        sicht = dienst.oeffentliche_frage(_frage(BILDAUSWAHL), 0, 1, "offen")
        assert sicht.bildoptionen == ["Karte A", "Karte B"]
        assert "richtig" not in sicht.model_dump_json()

    def test_loesung_und_anzeige(self) -> None:
        assert dienst.loesung(BILDAUSWAHL, FRAGE_ID).optionen == [0]
        assert dienst.loesung(BILDAUSWAHL, FRAGE_ID).anzeige == "Karte A"
        assert dienst.anzeige(BILDAUSWAHL, {"auswahl": [1]}, FRAGE_ID) == "Karte B"

    def test_braucht_ein_bild_je_option(self) -> None:
        frage = _frage(BILDAUSWAHL).model_copy(update={"medien": ["option-0"]})
        with pytest.raises(dienst.AktionNichtMoeglich, match="Bild"):
            dienst.pruefe_zeigbar(frage)
        dienst.pruefe_zeigbar(frage.model_copy(update={"medien": ["option-0", "option-1"]}))


class TestMedien:
    def test_ton_an_jeder_frage(self) -> None:
        assert dienst.pruefe_medium("ton", ZahlDaten(loesung=1), "audio/mpeg", 100) == "audio/mpeg"

    def test_optionsbild_nur_bei_bildauswahl_und_im_bereich(self) -> None:
        assert dienst.pruefe_medium("option-1", BILDAUSWAHL, "image/png", 10) == "image/png"
        with pytest.raises(dienst.MediumUngueltig):
            dienst.pruefe_medium("option-2", BILDAUSWAHL, "image/png", 10)
        with pytest.raises(dienst.MediumUngueltig):
            dienst.pruefe_medium("option-0", ZahlDaten(loesung=1), "image/png", 10)
        with pytest.raises(dienst.MediumUngueltig):
            dienst.pruefe_medium("irgendwas", ZahlDaten(loesung=1), "image/png", 10)

    def test_falsches_format(self) -> None:
        with pytest.raises(dienst.BildUngueltig):
            dienst.pruefe_medium("ton", ZahlDaten(loesung=1), "image/png", 10)
        with pytest.raises(dienst.BildUngueltig):
            dienst.pruefe_medium("option-0", BILDAUSWAHL, "audio/mpeg", 10)
        with pytest.raises(dienst.BildUngueltig, match="MB"):
            dienst.pruefe_medium(
                "ton", ZahlDaten(loesung=1), "audio/mpeg", dienst.MAX_TON_BYTES + 1
            )

    def test_oeffentlich_erst_mit_der_frage(self) -> None:
        assert dienst.medium_oeffentlich("option-0", "offen")
        assert dienst.medium_oeffentlich("ton", "aufgeloest")
        assert not dienst.medium_oeffentlich("option-0", "bereit")
        assert not dienst.medium_oeffentlich("ton", "keine")


class TestTeams:
    def test_mit_teams_muss_man_eines_waehlen(self) -> None:
        a, b = uuid.uuid4(), uuid.uuid4()
        dienst.pruefe_teamwahl({a, b}, a)
        dienst.pruefe_teamwahl(set(), None)
        with pytest.raises(dienst.TeamUngueltig, match="Team"):
            dienst.pruefe_teamwahl({a, b}, None)
        with pytest.raises(dienst.TeamUngueltig):
            dienst.pruefe_teamwahl({a}, b)
        with pytest.raises(dienst.TeamUngueltig):
            dienst.pruefe_teamwahl(set(), a)

    def test_wechsel_nur_vor_dem_start(self) -> None:
        dienst.pruefe_teamwechsel("lobby")
        with pytest.raises(dienst.AktionNichtMoeglich):
            dienst.pruefe_teamwechsel("laeuft")

    def test_team_rangliste_ist_die_summe_der_mitglieder(self) -> None:
        rot, blau, leer = uuid.uuid4(), uuid.uuid4(), uuid.uuid4()
        plaetze = dienst.teamrangliste(
            [(rot, "Rot"), (blau, "Blau"), (leer, "Leer")],
            [(rot, 3), (rot, 2), (blau, 4), (None, 9)],
        )
        assert [(p.name, p.punkte, p.rang, p.mitglieder) for p in plaetze] == [
            ("Rot", 5, 1, 2),
            ("Blau", 4, 2, 1),
            ("Leer", 0, 3, 0),
        ]
        assert plaetze[0].id == rot

    def test_ein_buzzer_je_team(self) -> None:
        with pytest.raises(dienst.AntwortNichtMoeglich, match="Team"):
            dienst.pruefe_buzzer_erlaubt(
                "laeuft",
                "offen",
                "buzzer",
                frei=True,
                schon_gedrueckt=False,
                team_schon_gedrueckt=True,
            )


class TestBeitrittSperre:
    def test_gesperrte_runde_nimmt_keine_neuen(self) -> None:
        with pytest.raises(dienst.AktionNichtMoeglich, match="geschlossen"):
            dienst.pruefe_beitritt("laeuft", offen=False)
        dienst.pruefe_beitritt("laeuft", offen=False, wiederkehr=True)
        dienst.pruefe_beitritt("lobby", offen=True)


class TestErgebnistabelle:
    def test_zeilen_je_spieler_mit_punkten_je_frage(self) -> None:
        zeilen = dienst.ergebnistabelle(
            fragen=["Hauptstadt?", "Berg?"],
            spieler=[("Anna", "Rot", 5, [2, 3]), ("Ben", None, 0, [0, None])],
        )
        assert zeilen[0] == ["Platz", "Name", "Team", "Gesamt", "1: Hauptstadt?", "2: Berg?"]
        assert zeilen[1] == ["1", "Anna", "Rot", "5", "2", "3"]
        assert zeilen[2] == ["2", "Ben", "", "0", "0", ""]

    def test_keine_formel_aus_einem_spielernamen(self) -> None:
        """Ein Name wie =HYPERLINK(...) waere in Excel eine Formel."""
        assert dienst.csv_zelle("=1+1") == "'=1+1"
        assert dienst.csv_zelle("@x") == "'@x"
        assert dienst.csv_zelle("+x") == "'+x"
        assert dienst.csv_zelle("-5") == "-5", "Zahlen bleiben Zahlen"
        assert dienst.csv_zelle("-x") == "'-x"
        assert dienst.csv_zelle("Anna") == "Anna"

    def test_csv_mit_semikolon_fuer_deutsches_excel(self) -> None:
        text = dienst.als_csv([["a", "b;c"], ["1", "2"]])
        assert text.lstrip("﻿").splitlines() == ['a;"b;c"', "1;2"]
        assert text.startswith("﻿"), "Ohne BOM liest Excel die Umlaute falsch"


# ===================================================================== Moderation ohne Konto


class TestModeratorcode:
    def test_sechzehn_zeichen_in_vierergruppen(self) -> None:
        code = dienst.neuer_moderatorcode()
        teile = code.split("-")
        assert [len(t) for t in teile] == [4, 4, 4, 4]
        assert set("".join(teile)) <= set(dienst.CODEALPHABET)

    def test_schreibweise_beim_eintippen_egal(self) -> None:
        assert dienst.normalisiere_moderatorcode(" abcd efgh-ijkl mnpq ") == "ABCD-EFGH-IJKL-MNPQ"

    def test_leiten_mit_recht_oder_passendem_code(self) -> None:
        from homepi_core.auth.passwoerter import hashe_token

        gespeichert = hashe_token("ABCD-EFGH-IJKL-MNPQ")
        assert dienst.leitung_erlaubt(mit_recht=True, gespeicherter_hash=None, token=None)
        assert dienst.leitung_erlaubt(
            mit_recht=False, gespeicherter_hash=gespeichert, token="ABCD-EFGH-IJKL-MNPQ"
        )
        assert not dienst.leitung_erlaubt(
            mit_recht=False, gespeicherter_hash=gespeichert, token="ABCD-EFGH-IJKL-MNPX"
        )
        assert not dienst.leitung_erlaubt(mit_recht=False, gespeicherter_hash=None, token="x")
        assert not dienst.leitung_erlaubt(
            mit_recht=False, gespeicherter_hash=gespeichert, token=None
        )


class TestStarten:
    def test_ohne_konto_nur_freigegebene_kataloge(self) -> None:
        dienst.pruefe_startkatalog(freigegeben=True, mit_recht=False)
        dienst.pruefe_startkatalog(freigegeben=False, mit_recht=True)
        with pytest.raises(dienst.KatalogNichtFrei):
            dienst.pruefe_startkatalog(freigegeben=False, mit_recht=False)

    def test_nicht_unbegrenzt_viele_offene_runden(self) -> None:
        dienst.pruefe_neue_runde(dienst.MAX_RUNDEN_OHNE_KONTO - 1)
        with pytest.raises(dienst.ZuVieleRunden):
            dienst.pruefe_neue_runde(dienst.MAX_RUNDEN_OHNE_KONTO)

    def test_eigenes_quiz_hat_ein_kleineres_limit(self) -> None:
        dienst.pruefe_eigenes_paket(dienst.MAX_EIGENES_PAKET)
        with pytest.raises(dienst.PaketZuGross, match="MB"):
            dienst.pruefe_eigenes_paket(dienst.MAX_EIGENES_PAKET + 1)


class TestAufraeumen:
    def test_nach_achtundvierzig_stunden_ohne_aktivitaet(self) -> None:
        assert not dienst.runde_abgelaufen(JETZT - dt.timedelta(hours=47), JETZT)
        assert dienst.runde_abgelaufen(JETZT - dt.timedelta(hours=49), JETZT)

    def test_aktivitaet_wird_nicht_bei_jedem_abruf_geschrieben(self) -> None:
        assert dienst.aktivitaet_merken(None, JETZT)
        assert not dienst.aktivitaet_merken(JETZT - dt.timedelta(minutes=2), JETZT)
        assert dienst.aktivitaet_merken(JETZT - dt.timedelta(minutes=10), JETZT)

    def test_aufraeumgrenze(self) -> None:
        assert dienst.aufraeumgrenze(JETZT) == JETZT - dt.timedelta(hours=48)


class TestZeitAnpassen:
    """Die Leitung gestaltet die Runde: eine eigene Zeit je Frage, auch dort,
    wo der Katalog keine kennt - etwa bei jedem importierten Quiz."""

    def test_eigene_zeit_ersetzt_die_des_katalogs(self) -> None:
        assert dienst.frist_fuer(30, True, JETZT, sekunden=15) == JETZT + dt.timedelta(seconds=15)

    def test_eigene_zeit_auch_ohne_zeitlimit_im_katalog(self) -> None:
        assert dienst.frist_fuer(None, True, JETZT, sekunden=20) == JETZT + dt.timedelta(seconds=20)

    def test_ohne_timer_hilft_auch_keine_eigene_zeit(self) -> None:
        assert dienst.frist_fuer(30, False, JETZT, sekunden=20) is None

    def test_ohne_eigene_zeit_gilt_der_katalog(self) -> None:
        assert dienst.frist_fuer(30, True, JETZT) == JETZT + dt.timedelta(seconds=30)


class TestVerteilung:
    def test_zaehlt_je_option(self) -> None:
        daten = AuswahlDaten(
            optionen=[Option(text="A", richtig=True), Option(text="B"), Option(text="C")]
        )
        werte = [{"auswahl": [0]}, {"auswahl": [2]}, {"auswahl": [0]}, {"auswahl": [0, 2]}]
        assert dienst.verteilung(daten, werte) == [3, 0, 2]

    def test_bildauswahl_ebenso(self) -> None:
        daten = BildauswahlDaten(optionen=[BildOption(richtig=True), BildOption()])
        assert dienst.verteilung(daten, [{"auswahl": [1]}]) == [0, 1]

    def test_ueberspringt_unsinn(self) -> None:
        daten = AuswahlDaten(optionen=[Option(text="A", richtig=True), Option(text="B")])
        werte = [{"auswahl": [5, -1, "0"]}, {"text": "x"}, {"auswahl": None}]
        assert dienst.verteilung(daten, werte) == [0, 0]

    def test_andere_typen_haben_keine(self) -> None:
        assert dienst.verteilung(FreitextDaten(loesungen=["a"]), [{"text": "a"}]) == []


class TestEigeneRunden:
    """Welche Runden dieses Geraet leitet - aus den Cookies, ohne Konto."""

    def test_liest_nur_leitungs_cookies_mit_gueltiger_kennung(self) -> None:
        eins, zwei = uuid.uuid4(), uuid.uuid4()
        cookies = {
            f"homepi_quiz_leitung_{eins.hex}": "CODE-1",
            f"homepi_quiz_leitung_{zwei.hex}": "CODE-2",
            "homepi_quiz_ABC234": "spieler",
            "homepi_quiz_leitung_kaputt": "x",
            f"homepi_quiz_leitung_{uuid.uuid4().hex}": "",
        }
        assert dienst.geleitete_runden(cookies, "homepi_quiz_leitung_") == [
            (eins, "CODE-1"),
            (zwei, "CODE-2"),
        ]

    def test_hoechstens_zwanzig(self) -> None:
        cookies = {f"homepi_quiz_leitung_{uuid.uuid4().hex}": "C" for _ in range(30)}
        assert len(dienst.geleitete_runden(cookies, "homepi_quiz_leitung_")) == 20


class TestKopie:
    def test_kopie_heisst_so(self) -> None:
        assert dienst.kopietext("Hauptstadt?") == "Hauptstadt? (Kopie)"

    def test_langer_text_bleibt_unter_der_grenze(self) -> None:
        lang = "x" * 500
        assert len(dienst.kopietext(lang)) <= 500
        assert dienst.kopietext(lang).endswith("(Kopie)")


class TestVerweise:
    """Fragen aus anderen Katalogen verlinken - geaendert wird an der Quelle."""

    def test_eigene_und_verlinkte_nach_position(self) -> None:
        eigene = [("a", 1), ("c", 3)]
        verlinkte = [("b", 2), ("d", 4)]
        assert dienst.ordne_eintraege(eigene, verlinkte) == ["a", "b", "c", "d"]

    def test_bei_gleicher_position_die_eigene_zuerst(self) -> None:
        assert dienst.ordne_eintraege([("a", 2)], [("b", 2)]) == ["a", "b"]

    def test_neue_verweise_ohne_doppelte(self) -> None:
        ziel = uuid.uuid4()
        fremd = uuid.uuid4()
        f1, f2, f3 = uuid.uuid4(), uuid.uuid4(), uuid.uuid4()
        neu = dienst.neue_verweise(
            ziel,
            [(f1, fremd, False), (f2, fremd, False), (f1, fremd, False), (f3, fremd, False)],
            vorhanden={f3},
            anzahl=5,
        )
        assert neu == [f1, f2]

    def test_keine_frage_aus_dem_eigenen_katalog(self) -> None:
        ziel = uuid.uuid4()
        with pytest.raises(dienst.VerweisUngueltig, match="schon in diesem Katalog"):
            dienst.neue_verweise(ziel, [(uuid.uuid4(), ziel, False)], vorhanden=set(), anzahl=0)

    def test_kein_quiz_einer_runde_ohne_konto(self) -> None:
        with pytest.raises(dienst.VerweisUngueltig, match="Runde ohne Konto"):
            dienst.neue_verweise(
                uuid.uuid4(), [(uuid.uuid4(), uuid.uuid4(), True)], vorhanden=set(), anzahl=0
            )

    def test_nicht_ueber_die_grenze_eines_katalogs(self) -> None:
        with pytest.raises(dienst.VerweisUngueltig, match="300"):
            dienst.neue_verweise(
                uuid.uuid4(),
                [(uuid.uuid4(), uuid.uuid4(), False)],
                vorhanden=set(),
                anzahl=dienst.MAX_FRAGEN_JE_KATALOG,
            )

    def test_erledigt_zeigt_nach_dem_loeschen_auf_die_kopie(self) -> None:
        alt, neu, andere = uuid.uuid4(), uuid.uuid4(), uuid.uuid4()
        assert dienst.ersetze_erledigt([str(andere), str(alt)], alt, neu) == [
            str(andere),
            str(neu),
        ]
        assert dienst.ersetze_erledigt([str(andere)], alt, neu) == [str(andere)]


@pytest.mark.buzzer_wartet
class TestFairerBuzzer:
    """Wer schlechtes Netz hat, soll nicht verlieren, nur weil sein Druck
    laenger unterwegs ist. Gemessen wird auf dem Handy - von dem Moment, in
    dem es den Buzzer zeigte, bis zum Druck. Der Server glaubt das nur in
    Grenzen: hoechstens ``BUZZER_AUSGLEICH_MS`` gutgeschrieben."""

    A = dienst.BUZZER_AUSGLEICH_MS

    def test_ohne_messung_zaehlt_was_der_server_sah(self) -> None:
        assert dienst.buzzer_wertung(None, verstrichen_ms=900) == 900

    def test_die_messung_des_handys_zaehlt(self) -> None:
        # Gezeigt, nach 400 ms gedrueckt, nach 1300 ms beim Server.
        assert dienst.buzzer_wertung(400, verstrichen_ms=1300) == 400

    def test_langsames_netz_schlaegt_schnelles_mit_spaeterem_druck(self) -> None:
        schnelles_netz = dienst.buzzer_wertung(700, verstrichen_ms=750)
        schlechtes_netz = dienst.buzzer_wertung(500, verstrichen_ms=1600)
        assert schlechtes_netz < schnelles_netz

    def test_nie_mehr_als_der_ausgleich(self) -> None:
        # Ein Handy, das "0 ms" behauptet, gewinnt nicht gegen jeden.
        assert dienst.buzzer_wertung(0, verstrichen_ms=self.A + 3000) == 3000

    def test_nie_langsamer_als_beim_server(self) -> None:
        # Eine Messung ueber dem, was der Server sah, ist falsch - die Uhr
        # des Handys sprang. Dann gilt die Zeit des Servers.
        assert dienst.buzzer_wertung(5000, verstrichen_ms=1200) == 1200

    def test_negative_zeiten_gibt_es_nicht(self) -> None:
        assert dienst.buzzer_wertung(-50, verstrichen_ms=300) == 0
        # Der Server hat die Freigabe nach dem Druck vermerkt (Uhr, Rennen).
        assert dienst.buzzer_wertung(None, verstrichen_ms=-20) == 0
        assert dienst.buzzer_wertung(100, verstrichen_ms=-20) == 0

    def test_genau_an_der_grenze(self) -> None:
        assert dienst.buzzer_wertung(0, verstrichen_ms=self.A) == 0
        assert dienst.buzzer_wertung(0, verstrichen_ms=self.A + 1) == 1

    def test_entschieden_erst_wenn_keiner_mehr_davor_kommen_kann(self) -> None:
        # Kopf mit 400 ms: Ein spaeterer Druck hat mindestens
        # verstrichen - A. Erst ab 400 + A kann keiner mehr davor.
        assert dienst.buzzer_wartezeit(400, verstrichen_ms=500) == 400 + self.A - 500
        assert dienst.buzzer_wartezeit(400, verstrichen_ms=400 + self.A) == 0
        assert dienst.buzzer_wartezeit(400, verstrichen_ms=400 + self.A + 999) == 0

    def test_ein_spaeterer_druck_kann_den_entschiedenen_nicht_mehr_ueberholen(self) -> None:
        kopf = dienst.buzzer_wertung(400, verstrichen_ms=450)
        entschieden_ab = kopf + dienst.buzzer_wartezeit(kopf, verstrichen_ms=kopf)
        for spaeter in range(entschieden_ab, entschieden_ab + 5000, 37):
            assert dienst.buzzer_wertung(0, verstrichen_ms=spaeter) >= kopf

    def test_reihenfolge_nach_wertung_dann_eingang(self) -> None:
        druecke = [("a", 900, 1), ("b", 400, 2), ("c", 400, 3), ("d", None, 0)]
        assert dienst.buzzer_reihe(druecke) == ["b", "c", "a", "d"]

    def test_kein_urteil_solange_ausgewertet_wird(self) -> None:
        with pytest.raises(dienst.AktionNichtMoeglich, match="ausgewertet"):
            dienst.pruefe_buzzer_urteil("buzzer", "offen", None, wertet=True)


# ------------------------------------------------------------- Ohne Moderator


class TestOhneLeitung:
    JETZT = dt.datetime(2026, 12, 31, 20, 0, tzinfo=dt.UTC)
    ANNA, BEN = uuid.UUID(int=1), uuid.UUID(int=2)

    def test_was_ein_mensch_werten_muss_faellt_weg(self) -> None:
        assert not dienst.ohne_leitung_spielbar(_frage(BuzzerDaten(loesung="Ich")))
        assert not dienst.ohne_leitung_spielbar(_frage(FreitextDaten()))
        assert dienst.ohne_leitung_spielbar(_frage(FreitextDaten(loesungen=["Paris"])))

    def test_eine_bildfrage_ohne_bild_faellt_weg(self) -> None:
        bild = BildDaten(loesungen=["Dom"])
        assert not dienst.ohne_leitung_spielbar(_frage(bild))
        assert dienst.ohne_leitung_spielbar(_frage(bild, hat_bild=True))

    def test_wartet_auf_anwesende_ohne_abgabe(self) -> None:
        eben = self.JETZT - dt.timedelta(seconds=30)
        lange = self.JETZT - dienst.WARTEN_AUF_ABWESENDE - dt.timedelta(seconds=1)
        leute = [(self.ANNA, eben), (self.BEN, eben)]
        assert dienst.wartet_auf(leute, {self.ANNA}, self.JETZT) == [self.BEN]
        assert dienst.wartet_auf([(self.BEN, lange)], set(), self.JETZT) == []

    def test_loest_auf_wenn_alle_fertig_oder_die_zeit_um_ist(self) -> None:
        def auf(wartende: int, abgegeben: int, frist: dt.datetime | None = None) -> bool:
            return dienst.loest_sich_auf(
                wartende=wartende, abgegeben=abgegeben, frist=frist, jetzt=self.JETZT
            )

        assert auf(0, 2)
        assert not auf(1, 1)
        # Alle Handys aus, niemand hat geantwortet: Die Frage bleibt stehen.
        assert not auf(0, 0)
        assert auf(2, 0, self.JETZT - dt.timedelta(seconds=5))
        assert not auf(2, 0, self.JETZT + dt.timedelta(seconds=5))
