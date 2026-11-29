"""Die Joker: welche es gibt, wann sie gehen, was sie bewirken - ohne Datenbank."""

from __future__ import annotations

import datetime as dt
import random
import uuid

import pytest

from homepi_quiz import dienst, joker
from homepi_quiz.joker import JokerLage
from homepi_quiz.schemas import (
    AuswahlDaten,
    BildauswahlDaten,
    BildOption,
    BuzzerDaten,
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

FRAGE = uuid.UUID("00000000-0000-0000-0000-00000000f00d")
JETZT = dt.datetime(2026, 11, 29, 20, 0, tzinfo=dt.UTC)
AUSWAHL = AuswahlDaten(
    optionen=[
        Option(text="A", richtig=True),
        Option(text="B"),
        Option(text="C"),
        Option(text="D"),
    ]
)


def _lage(**mehr: object) -> JokerLage:
    werte: dict[str, object] = {
        "status": "laeuft",
        "phase": "offen",
        "daten": FreitextDaten(loesungen=["Paris"]),
        "hat_frist": True,
        "frist_vorbei": False,
        "mein_urteil": None,
        "bin_fuehrender": False,
    }
    werte.update(mehr)
    return JokerLage(**werte)  # type: ignore[arg-type]


class TestKatalog:
    def test_vierundzwanzig_joker_mit_namen_und_erklaerung(self) -> None:
        assert len(joker.KATALOG) == 24
        for eintrag in joker.KATALOG.values():
            assert eintrag.name and eintrag.beschreibung and eintrag.gruppe

    def test_wahl_der_leitung_in_fester_reihenfolge_ohne_unbekannte(self) -> None:
        assert joker.pruefe_wahl(["spion", "fuenfzig", "spion"]) == ["fuenfzig", "spion"]
        with pytest.raises(joker.JokerUngueltig, match="tanzen"):
            joker.pruefe_wahl(["tanzen"])


class TestWannErlaubt:
    def test_nur_was_die_leitung_gewaehlt_hat(self) -> None:
        with pytest.raises(joker.JokerUngueltig, match="nicht dabei"):
            joker.pruefe_einsatz(
                "doppelt", aktiv={"spion"}, vorrat=dict.fromkeys({"spion"}, 1), lage=_lage()
            )

    def test_jeder_joker_einmal_je_spieler_oder_team(self) -> None:
        with pytest.raises(joker.JokerUngueltig, match="schon eingesetzt"):
            joker.pruefe_einsatz(
                "doppelt", aktiv={"doppelt"}, vorrat={}, benutzt={"doppelt"}, lage=_lage()
            )

    def test_die_meisten_nur_waehrend_die_frage_offen_ist(self) -> None:
        for phase in ("bereit", "gesperrt", "aufgeloest", "keine"):
            with pytest.raises(joker.JokerUngueltig):
                joker.pruefe_einsatz(
                    "doppelt",
                    aktiv={"doppelt"},
                    vorrat=dict.fromkeys({"doppelt"}, 1),
                    lage=_lage(phase=phase),
                )
        joker.pruefe_einsatz(
            "doppelt", aktiv={"doppelt"}, vorrat=dict.fromkeys({"doppelt"}, 1), lage=_lage()
        )

    @pytest.mark.parametrize(
        ("kennung", "daten"),
        [
            ("fuenfzig", FreitextDaten(loesungen=["x"])),
            ("spion", ZahlDaten(loesung=1)),
            ("buchstabe", AUSWAHL),
            ("buchstabe", FreitextDaten()),
            ("eingrenzen", ZahlDaten(loesung=1)),
            ("richtung", SchaetzDaten(minimum=0, maximum=10, loesung=5)),
            ("sortierhilfe", AUSWAHL),
            ("zuordnenhilfe", AUSWAHL),
            ("lupe", AUSWAHL),
            ("doppelt", BuzzerDaten()),
            ("zweite_chance", AUSWAHL),
        ],
    )
    def test_nur_beim_passenden_fragetyp(self, kennung: str, daten: object) -> None:
        with pytest.raises(joker.JokerUngueltig, match="passt nicht"):
            joker.pruefe_einsatz(
                kennung,
                aktiv={kennung},
                vorrat=dict.fromkeys({kennung}, 1),
                lage=_lage(daten=daten),
                ziel_ist_ich=False,
            )

    def test_fuenfzig_nicht_bei_mehreren_richtigen_oder_zu_wenigen_falschen(self) -> None:
        mehrfach = AuswahlDaten(
            optionen=[
                Option(text="A", richtig=True),
                Option(text="B", richtig=True),
                Option(text="C"),
            ]
        )
        knapp = AuswahlDaten(optionen=[Option(text="A", richtig=True), Option(text="B")])
        for daten in (mehrfach, knapp):
            with pytest.raises(joker.JokerUngueltig, match="passt nicht"):
                joker.pruefe_einsatz(
                    "fuenfzig",
                    aktiv={"fuenfzig"},
                    vorrat=dict.fromkeys({"fuenfzig"}, 1),
                    lage=_lage(daten=daten),
                )

    def test_zeit_joker_nur_mit_laufender_uhr(self) -> None:
        for kennung in ("mehrzeit", "zeitdruck"):
            with pytest.raises(joker.JokerUngueltig, match="Timer"):
                joker.pruefe_einsatz(
                    kennung,
                    aktiv={kennung},
                    vorrat=dict.fromkeys({kennung}, 1),
                    lage=_lage(hat_frist=False),
                    ziel_ist_ich=False,
                )

    def test_nachspielzeit_erst_wenn_gesperrt_oder_die_zeit_um_ist(self) -> None:
        aktiv = {"nachspielzeit"}
        with pytest.raises(joker.JokerUngueltig):
            joker.pruefe_einsatz(
                "nachspielzeit", aktiv=aktiv, vorrat=dict.fromkeys(aktiv, 1), lage=_lage()
            )
        joker.pruefe_einsatz(
            "nachspielzeit",
            aktiv=aktiv,
            vorrat=dict.fromkeys(aktiv, 1),
            lage=_lage(phase="gesperrt"),
        )
        joker.pruefe_einsatz(
            "nachspielzeit",
            aktiv=aktiv,
            vorrat=dict.fromkeys(aktiv, 1),
            lage=_lage(frist_vorbei=True),
        )

    def test_zweite_chance_erst_nach_einem_falschen_buzzer(self) -> None:
        lage = _lage(daten=BuzzerDaten(), mein_urteil="wartet")
        with pytest.raises(joker.JokerUngueltig, match="falsch"):
            joker.pruefe_einsatz(
                "zweite_chance",
                aktiv={"zweite_chance"},
                vorrat=dict.fromkeys({"zweite_chance"}, 1),
                lage=lage,
            )
        joker.pruefe_einsatz(
            "zweite_chance",
            aktiv={"zweite_chance"},
            vorrat=dict.fromkeys({"zweite_chance"}, 1),
            lage=_lage(daten=BuzzerDaten(), mein_urteil="falsch"),
        )

    def test_ziel_ist_pflicht_und_nie_man_selbst(self) -> None:
        aktiv = {"klau", "duell", "zeitdruck", "telefon"}
        for kennung in aktiv:
            with pytest.raises(joker.JokerUngueltig, match="wen"):
                joker.pruefe_einsatz(
                    kennung, aktiv=aktiv, vorrat=dict.fromkeys(aktiv, 1), lage=_lage()
                )
            with pytest.raises(joker.JokerUngueltig, match="dich selbst"):
                joker.pruefe_einsatz(
                    kennung,
                    aktiv=aktiv,
                    vorrat=dict.fromkeys(aktiv, 1),
                    lage=_lage(),
                    ziel_ist_ich=True,
                )

    def test_wette_zwischen_eins_und_fuenf(self) -> None:
        for einsatz in (None, 0, 6):
            with pytest.raises(joker.JokerUngueltig, match="1 und 5"):
                joker.pruefe_einsatz(
                    "wette",
                    aktiv={"wette"},
                    vorrat=dict.fromkeys({"wette"}, 1),
                    lage=_lage(),
                    einsatz=einsatz,
                )
        joker.pruefe_einsatz(
            "wette", aktiv={"wette"}, vorrat=dict.fromkeys({"wette"}, 1), lage=_lage(), einsatz=5
        )

    def test_abschreiben_nicht_als_fuehrender(self) -> None:
        with pytest.raises(joker.JokerUngueltig, match="vorn"):
            joker.pruefe_einsatz(
                "abschreiben",
                aktiv={"abschreiben"},
                vorrat=dict.fromkeys({"abschreiben"}, 1),
                lage=_lage(bin_fuehrender=True),
            )

    def test_schild_jederzeit_waehrend_der_runde(self) -> None:
        joker.pruefe_einsatz(
            "schild",
            aktiv={"schild"},
            vorrat=dict.fromkeys({"schild"}, 1),
            lage=_lage(phase="keine", daten=None),
        )
        with pytest.raises(joker.JokerUngueltig):
            joker.pruefe_einsatz(
                "schild",
                aktiv={"schild"},
                vorrat=dict.fromkeys({"schild"}, 1),
                lage=_lage(status="beendet"),
            )


class TestGluecksrad:
    def test_zieht_nur_passende_und_nichts_mit_ziel_oder_einsatz(self) -> None:
        aktiv = {"gluecksrad", "fuenfzig", "klau", "wette", "doppelt", "lupe"}
        gezogen = {
            joker.gluecksrad(aktiv, set(), _lage(daten=AUSWAHL), random.Random(i))
            for i in range(60)
        }
        assert gezogen == {"fuenfzig", "doppelt"}

    def test_ohne_passenden_joker_dreht_es_nicht(self) -> None:
        with pytest.raises(joker.JokerUngueltig, match="nichts"):
            joker.gluecksrad({"gluecksrad", "lupe"}, set(), _lage(daten=AUSWAHL), random.Random(1))


class TestHilfen:
    def test_fuenfzig_nimmt_zwei_falsche_immer_dieselben(self) -> None:
        weg = joker.fuenfzig_weg(AUSWAHL, FRAGE)
        assert len(weg) == 2 and 0 not in weg
        assert joker.fuenfzig_weg(AUSWAHL, FRAGE) == weg

    def test_fuenfzig_laesst_mindestens_eine_falsche(self) -> None:
        drei = AuswahlDaten(
            optionen=[Option(text="A", richtig=True), Option(text="B"), Option(text="C")]
        )
        assert len(joker.fuenfzig_weg(drei, FRAGE)) == 1
        bilder = BildauswahlDaten(optionen=[BildOption(richtig=True), BildOption(), BildOption()])
        assert len(joker.fuenfzig_weg(bilder, FRAGE)) == 1

    def test_erster_buchstabe_und_laenge(self) -> None:
        assert joker.buchstabe(FreitextDaten(loesungen=["  Paris", "Lutetia"])) == ("P", 5)

    def test_eingrenzen_halbiert_den_bereich_um_die_loesung(self) -> None:
        daten = SchaetzDaten(minimum=0, maximum=100, schritt=1, loesung=90)
        unten, oben = joker.eingrenzen(daten, FRAGE)
        assert oben - unten == pytest.approx(50)
        assert unten <= 90 <= oben
        assert unten >= 0 and oben <= 100

    def test_richtung_verraet_eine_seite(self) -> None:
        text = joker.richtung(ZahlDaten(loesung=100), FRAGE)
        assert text.startswith(("größer als", "kleiner als"))
        zahl = float(text.rsplit(" ", 1)[1].replace(",", "."))
        assert (zahl < 100) if text.startswith("größer") else (zahl > 100)

    def test_sortierhilfe_nennt_das_erste_element(self) -> None:
        kennung, text = joker.sortierhilfe(SortierDaten(elemente=["a", "b", "c"]), FRAGE)
        assert kennung == dienst.elementkennung(FRAGE, 0) and text == "a"

    def test_zuordnenhilfe_gibt_ein_paar(self) -> None:
        daten = ZuordnenDaten(paare=[Paar(links="X", rechts="1"), Paar(links="Y", rechts="2")])
        links, rechts = joker.zuordnenhilfe(daten, FRAGE)
        assert rechts == dienst.rechtskennung(FRAGE, int(links))

    def test_lupe_verdoppelt_den_zielkreis(self) -> None:
        daten = HotspotDaten(ziele=[Ziel(x=50, y=50, radius=10)])
        assert joker.lupen_daten(daten).ziele[0].radius == 20

    def test_lupe_bleibt_im_erlaubten_bereich(self) -> None:
        daten = HotspotDaten(ziele=[Ziel(x=50, y=50, radius=40)])
        assert joker.lupen_daten(daten).ziele[0].radius == 50


class TestZeit:
    def test_mehr_zeit_und_zeitdruck(self) -> None:
        frist = JETZT
        assert joker.persoenliche_frist(frist, eigene={"mehrzeit"}, zeitdruck=0) == (
            frist + dt.timedelta(seconds=15)
        )
        assert joker.persoenliche_frist(frist, eigene=set(), zeitdruck=2) == (
            frist - dt.timedelta(seconds=20)
        )
        assert joker.persoenliche_frist(None, eigene={"mehrzeit"}, zeitdruck=1) is None

    def test_nachspielzeit_ist_zehn_sekunden_ab_dem_einsatz(self) -> None:
        assert joker.nachspielzeit_bis(JETZT) == JETZT + dt.timedelta(seconds=10)

    def test_antwort_in_der_nachspielzeit(self) -> None:
        bis = JETZT + dt.timedelta(seconds=10)
        dienst.pruefe_antwort_erlaubt(
            "laeuft", "gesperrt", "freitext", None, JETZT, nachspielzeit_bis=bis
        )
        with pytest.raises(dienst.AntwortNichtMoeglich):
            dienst.pruefe_antwort_erlaubt(
                "laeuft",
                "gesperrt",
                "freitext",
                None,
                bis + dt.timedelta(seconds=1),
                nachspielzeit_bis=bis,
            )
        frist = JETZT - dt.timedelta(seconds=30)
        dienst.pruefe_antwort_erlaubt(
            "laeuft", "offen", "freitext", frist, JETZT, nachspielzeit_bis=bis
        )


class TestWertung:
    B = dienst.Bewertung

    def test_doppelt_und_alles_oder_nichts(self) -> None:
        assert joker.wertung(self.B(2, True), 2, {"doppelt"}, einzig=False) == self.B(4, True)
        assert joker.wertung(self.B(0, False), 2, {"doppelt"}, einzig=False) == self.B(0, False)
        assert joker.wertung(self.B(2, True), 2, {"alles_oder_nichts"}, einzig=False) == self.B(
            6, True
        )
        assert joker.wertung(self.B(0, False), 3, {"alles_oder_nichts"}, einzig=False) == self.B(
            -3, False
        )

    def test_sicherheitsnetz_und_freilos(self) -> None:
        assert joker.wertung(self.B(0, False), 3, {"netz"}, einzig=False) == self.B(2, False)
        assert joker.wertung(self.B(3, True), 3, {"netz"}, einzig=False) == self.B(3, True)
        assert joker.wertung(self.B(0, False), 3, {"freilos"}, einzig=False) == self.B(2, None)

    def test_jackpot_nur_wenn_allein_richtig(self) -> None:
        assert joker.wertung(self.B(2, True), 2, {"jackpot"}, einzig=True) == self.B(8, True)
        assert joker.wertung(self.B(2, True), 2, {"jackpot"}, einzig=False) == self.B(2, True)

    def test_mehrere_joker_auf_einer_frage(self) -> None:
        assert joker.wertung(self.B(2, True), 2, {"doppelt", "jackpot"}, einzig=True) == self.B(
            16, True
        )

    def test_von_hand_zu_bewerten_bleibt_unberuehrt(self) -> None:
        assert joker.wertung(self.B(None, None), 2, {"doppelt"}, einzig=False) == self.B(None, None)

    def test_wette_und_duell_als_korrekturen(self) -> None:
        anna, ben, cem = uuid.uuid4(), uuid.uuid4(), uuid.uuid4()
        richtig = {anna: True, ben: False, cem: None}
        assert joker.wette(anna, 3, richtig) == [(anna, 3)]
        assert joker.wette(ben, 3, richtig) == [(ben, -3)]
        assert joker.wette(cem, 3, richtig) == []
        assert joker.duell(anna, ben, 2, richtig) == [(anna, 2), (ben, -2)]
        assert joker.duell(ben, anna, 2, richtig) == [(anna, 2), (ben, -2)]
        assert joker.duell(anna, uuid.uuid4(), 2, richtig) == []


class TestVorrat:
    """Start-Joker bekommt jeder einmal; zu verdienende nur, wem die Leitung
    einen schenkt. Was eingesetzt ist, ist weg."""

    SPIELER = uuid.UUID("00000000-0000-0000-0000-0000000000a1")
    ANDERER = uuid.UUID("00000000-0000-0000-0000-0000000000b2")
    TEAM = uuid.UUID("00000000-0000-0000-0000-0000000000c3")

    def _einsatz(
        self, kennung: str, wer: uuid.UUID, team: uuid.UUID | None = None, **wert: object
    ) -> joker.Einsatz:
        return joker.Einsatz(
            id=uuid.uuid4(),
            kennung=kennung,
            spieler_id=wer,
            team_id=team,
            frage_id=None,
            ziel_id=None,
            wert=wert,
        )

    def _gabe(self, kennung: str, wer: uuid.UUID, team: uuid.UUID | None = None) -> joker.Gabe:
        return joker.Gabe(kennung=kennung, spieler_id=wer, team_id=team)

    def test_start_joker_einmal_fuer_jeden(self) -> None:
        vorrat = joker.vorrat(
            start={"doppelt", "spion"},
            gaben=[],
            einsaetze=[],
            spieler_id=self.SPIELER,
            team_id=None,
        )
        assert vorrat == {"spion": 1, "doppelt": 1}

    def test_in_der_reihenfolge_des_katalogs(self) -> None:
        vorrat = joker.vorrat(
            start={"doppelt", "fuenfzig"},
            gaben=[],
            einsaetze=[],
            spieler_id=self.SPIELER,
            team_id=None,
        )
        assert list(vorrat) == ["fuenfzig", "doppelt"]

    def test_geschenkte_kommen_dazu_auch_doppelt(self) -> None:
        vorrat = joker.vorrat(
            start={"doppelt"},
            gaben=[self._gabe("doppelt", self.SPIELER), self._gabe("klau", self.SPIELER)],
            einsaetze=[],
            spieler_id=self.SPIELER,
            team_id=None,
        )
        assert vorrat == {"doppelt": 2, "klau": 1}

    def test_geschenke_an_andere_zaehlen_nicht(self) -> None:
        vorrat = joker.vorrat(
            start=set(),
            gaben=[self._gabe("klau", self.ANDERER)],
            einsaetze=[],
            spieler_id=self.SPIELER,
            team_id=None,
        )
        assert vorrat == {}

    def test_eingesetzte_sind_weg(self) -> None:
        vorrat = joker.vorrat(
            start={"doppelt"},
            gaben=[self._gabe("doppelt", self.SPIELER)],
            einsaetze=[self._einsatz("doppelt", self.SPIELER)],
            spieler_id=self.SPIELER,
            team_id=None,
        )
        assert vorrat == {"doppelt": 1}

    def test_was_das_gluecksrad_zieht_verbraucht_nichts(self) -> None:
        vorrat = joker.vorrat(
            start={"doppelt", "gluecksrad"},
            gaben=[],
            einsaetze=[
                self._einsatz("gluecksrad", self.SPIELER),
                self._einsatz("doppelt", self.SPIELER, gluecksrad=True),
            ],
            spieler_id=self.SPIELER,
            team_id=None,
        )
        assert vorrat == {"doppelt": 1}

    def test_mit_teams_gehoert_der_vorrat_dem_team(self) -> None:
        vorrat = joker.vorrat(
            start={"doppelt"},
            gaben=[self._gabe("klau", self.ANDERER, self.TEAM)],
            einsaetze=[self._einsatz("doppelt", self.ANDERER, self.TEAM)],
            spieler_id=self.SPIELER,
            team_id=self.TEAM,
        )
        assert vorrat == {"klau": 1}

    def test_ein_geschenk_vor_der_teamwahl_bleibt_beim_spieler(self) -> None:
        vorrat = joker.vorrat(
            start=set(),
            gaben=[self._gabe("klau", self.SPIELER)],
            einsaetze=[],
            spieler_id=self.SPIELER,
            team_id=self.TEAM,
        )
        assert vorrat == {"klau": 1}

    def test_einsetzen_nur_was_im_vorrat_ist(self) -> None:
        with pytest.raises(joker.JokerUngueltig, match="erst verdienen"):
            joker.pruefe_einsatz(
                "klau", aktiv={"klau"}, vorrat={}, lage=_lage(), ziel_ist_ich=False
            )
        with pytest.raises(joker.JokerUngueltig, match="schon eingesetzt"):
            joker.pruefe_einsatz(
                "klau",
                aktiv={"klau"},
                vorrat={},
                benutzt={"klau"},
                lage=_lage(),
                ziel_ist_ich=False,
            )
        joker.pruefe_einsatz(
            "klau", aktiv={"klau"}, vorrat={"klau": 1}, lage=_lage(), ziel_ist_ich=False
        )


class TestPool:
    def test_start_und_verdienen_getrennt(self) -> None:
        assert joker.pruefe_pool(["spion", "fuenfzig"], ["klau"]) == (
            ["fuenfzig", "spion"],
            ["klau"],
        )

    def test_ein_joker_nicht_beides(self) -> None:
        with pytest.raises(joker.JokerUngueltig, match="Spion"):
            joker.pruefe_pool(["spion"], ["spion"])

    def test_unbekannte_auch_beim_verdienen(self) -> None:
        with pytest.raises(joker.JokerUngueltig, match="tanzen"):
            joker.pruefe_pool([], ["tanzen"])

    def test_schenken_nur_aus_dem_pool(self) -> None:
        joker.pruefe_gabe("klau", pool={"klau"}, status="laeuft")
        with pytest.raises(joker.JokerUngueltig, match="nicht dabei"):
            joker.pruefe_gabe("spion", pool={"klau"}, status="laeuft")
        with pytest.raises(joker.JokerUngueltig, match="vorbei"):
            joker.pruefe_gabe("klau", pool={"klau"}, status="beendet")
        with pytest.raises(joker.JokerUngueltig, match="gibt es nicht"):
            joker.pruefe_gabe("tanzen", pool={"klau"}, status="laeuft")
