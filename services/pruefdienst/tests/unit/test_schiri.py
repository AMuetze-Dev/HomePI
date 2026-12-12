"""Was die Schiri-Ansetzung von DFBnet liefert, und was daraus wird.

Die Rohdaten haben die Form, die `api.dfbnet.org/api/referee/...` am
06.12.2026 lieferte -- die Werte sind erfunden.
"""

from __future__ import annotations

from typing import Any

from homepi_pruefdienst import schiri

API = "https://api.dfbnet.org/api/referee"


def person(rolle: str, vor: str, nach: str, **rest: Any) -> dict[str, Any]:
    return {
        "id": f"P-{nach}",
        "title": None,
        "firstName": vor,
        "lastName": nach,
        "phoneNumberMobile": "0151 000000",
        "phoneNumberPrivate": "",
        "phoneNumberBusiness": None,
        "email": "x@example.org",
        "street": rest.get("street", "Musterweg 1"),
        "zipCode": rest.get("zipCode", "01067"),
        "city": rest.get("city", "Dresden"),
        "countryIsoCode": "DE",
        "role": rolle,
        "appointmentConfirmed": True,
    }


def termin(spiel_id: str = "M1", *referees: dict[str, Any]) -> dict[str, Any]:
    return {
        "id": spiel_id,
        "kickoff": "2026-12-06T11:00:00+01:00",
        "actionStates": [{"role": "REFEREE", "actionState": "APPOINTMENT_CONFIRMED"}],
        "referees": list(referees)
        or [
            person("REFEREE", "Max", "Muster"),
            person("ASSISTANT_1", "Paul", "Probe", street="Am Hang 3", zipCode="01309"),
            person("ASSISTANT_2", "Erika", "Beispiel"),
            person("OBSERVER", "Otto", "Beobachter"),
        ],
        "divisionId": "D1",
        "expenseAccountingPossible": True,
        "expensesChargeable": True,
    }


def spiel(spiel_id: str = "M1", **rest: Any) -> dict[str, Any]:
    return {
        "id": spiel_id,
        "homeTeamId": rest.get("heim", "T-HEIM"),
        "homeClubId": "C1",
        "guestTeamId": rest.get("gast", "T-GAST"),
        "guestClubId": "C2",
        "goalsHome": 0,
        "goalsGuest": 0,
        "venueId": rest.get("ort", "V1"),
        "kickoff": rest.get("kickoff", "2026-12-06T11:00:00+01:00"),
        "matchDay": 12,
        "divisionId": "D1",
        "divisionName": rest.get("staffel", "Sparkassenoberliga"),
        "divisionShortName": "10005101",
        "leagueId": 1,
        "comment": None,
        "status": "ACKNOWLEDGED",
        "reasonForCancellation": None,
        "matchBlock": None,
    }


def ort(ort_id: str = "V1") -> dict[str, Any]:
    return {
        "id": ort_id,
        "name": "SpA Musterstraße",
        "type": "GRASS_PITCH",
        "address": {
            "id": "A1",
            "street": "Musterstraße 5",
            "zipCode": "01279",
            "city": "Dresden",
            "latitude": 51.0,
            "longitude": 13.8,
        },
    }


def mannschaft(
    team_id: str,
    name: str,
    art: str = "Herren",
    stufe: str = "Kreisoberliga",
    ebene: str = "COUNTRY",
) -> dict[str, Any]:
    return {
        "id": team_id,
        "permanentId": "X",
        "name": name,
        "leagueId": 1,
        "type": {"id": 1, "name": art, "groupId": 1, "groupName": art},
        "level": {"id": 1, "name": stufe, "areaType": ebene},
        "discipline": {"id": 1, "name": "Fußball"},
        "club": {},
    }


def funde(**rest: Any) -> schiri.Funde:
    f = schiri.Funde()
    f.nehmen(f"{API}/appointment/with-action-state", rest.get("termine", [termin()]))
    f.nehmen(f"{API}/match", rest.get("spiele", [spiel()]))
    f.nehmen(f"{API}/venue/query", rest.get("orte", [ort()]))
    f.nehmen(
        f"{API}/club-team/query",
        rest.get(
            "mannschaften",
            [mannschaft("T-HEIM", "SG Heimverein"), mannschaft("T-GAST", "FV Gastverein 2")],
        ),
    )
    return f


class TestFunde:
    def test_ordnet_antworten_nach_pfad(self) -> None:
        f = funde()
        assert set(f.termine) == {"M1"}
        assert set(f.spiele) == {"M1"}
        assert set(f.orte) == {"V1"}
        assert set(f.mannschaften) == {"T-HEIM", "T-GAST"}

    def test_fremde_antworten_bleiben_draussen(self) -> None:
        f = schiri.Funde()
        f.nehmen(f"{API}/referee-id-card/X", {"cardNumber": "1"})
        f.nehmen("https://www.dfbnet.org/irgendwas", [termin()])
        f.nehmen(f"{API}/appointment/with-action-state", {"kein": "liste"})
        assert not f.termine
        assert not f.termine_gesehen

    def test_mehrere_antworten_werden_vereinigt(self) -> None:
        """Die Seite laedt erst die kuenftigen Spiele, nach dem Filter die
        ganze Saison -- beides zusammen ist die Liste."""
        f = funde()
        f.nehmen(f"{API}/appointment/with-action-state", [termin("M2")])
        assert set(f.termine) == {"M1", "M2"}
        assert f.termin_antworten == 2

    def test_weiss_was_noch_fehlt(self) -> None:
        f = schiri.Funde()
        assert f.fehlt()
        f.nehmen(f"{API}/appointment/with-action-state", [termin()])
        assert f.fehlt()
        f.nehmen(f"{API}/match", [spiel()])
        assert f.fehlt()
        f.nehmen(f"{API}/venue/query", [ort()])
        assert f.fehlt()
        f.nehmen(f"{API}/club-team/query", [mannschaft("T-HEIM", "A"), mannschaft("T-GAST", "B")])
        assert not f.fehlt()

    def test_keine_ansetzungen_ist_auch_eine_antwort(self) -> None:
        f = schiri.Funde()
        f.nehmen(f"{API}/appointment/with-action-state", [])
        assert f.termine_gesehen
        assert not f.fehlt()


class TestSpieleAus:
    def test_ein_spiel_mit_allem(self) -> None:
        (s,) = schiri.spiele_aus(funde())
        assert s == {
            "kennung": "M1",
            "datum": "2026-12-06",
            "uhrzeit": "11:00",
            "heim": "SG Heimverein",
            "gast": "FV Gastverein 2",
            "spielklasse": "Sparkassenoberliga (Stadtoberliga)",
            "mannschaftsart": "Herren",
            "spielstaette": {
                "name": "SpA Musterstraße",
                "strasse": "Musterstraße 5",
                "plz": "01279",
                "ort": "Dresden",
            },
            "gespann": [
                {
                    "rolle": "SR",
                    "name": "Max Muster",
                    "strasse": "Musterweg 1",
                    "plz": "01067",
                    "ort": "Dresden",
                },
                {
                    "rolle": "SRA1",
                    "name": "Paul Probe",
                    "strasse": "Am Hang 3",
                    "plz": "01309",
                    "ort": "Dresden",
                },
                {
                    "rolle": "SRA2",
                    "name": "Erika Beispiel",
                    "strasse": "Musterweg 1",
                    "plz": "01067",
                    "ort": "Dresden",
                },
            ],
        }

    def test_ohne_assistenten_nur_der_schiedsrichter(self) -> None:
        f = funde(termine=[termin("M1", person("REFEREE", "Max", "Muster"))])
        (s,) = schiri.spiele_aus(f)
        assert [p["rolle"] for p in s["gespann"]] == ["SR"]

    def test_spielklasse_kennt_auch_den_gast(self) -> None:
        f = funde(
            mannschaften=[
                mannschaft("T-HEIM", "SG Heimverein 2", stufe="2.Kreisliga (B)"),
                mannschaft("T-GAST", "FV Gastverein 2", stufe="1.Kreisliga (A)"),
            ],
            spiele=[spiel(staffel="Qualifikationsrunde (+3)")],
        )
        assert schiri.spiele_aus(f)[0]["spielklasse"] == "Qualifikationsrunde (+3) (Stadtliga A)"

    def test_uhrzeit_ohne_fuehrende_null(self) -> None:
        f = funde(spiele=[spiel(kickoff="2026-12-06T09:30:00+01:00")])
        assert schiri.spiele_aus(f)[0]["uhrzeit"] == "9:30"

    def test_fehlt_ort_oder_mannschaft_bleiben_die_felder_leer(self) -> None:
        f = funde(orte=[], mannschaften=[])
        (s,) = schiri.spiele_aus(f)
        assert s["heim"] == ""
        assert s["spielstaette"] == {"name": "", "strasse": "", "plz": "", "ort": ""}
        assert s["spielklasse"] == "Sparkassenoberliga"

    def test_ein_termin_ohne_spiel_faellt_weg(self) -> None:
        f = funde(termine=[termin("M1"), termin("M9")])
        assert [s["kennung"] for s in schiri.spiele_aus(f)] == ["M1"]

    def test_nach_anstoss_sortiert(self) -> None:
        f = funde(
            termine=[termin("M1"), termin("M2")],
            spiele=[spiel("M1"), spiel("M2", kickoff="2026-11-29T14:00:00+01:00")],
        )
        assert [s["kennung"] for s in schiri.spiele_aus(f)] == ["M2", "M1"]

    def test_leere_namen_werden_nicht_zu_leerzeichen(self) -> None:
        p = person("REFEREE", "", "Muster")
        f = funde(termine=[termin("M1", p)])
        assert schiri.spiele_aus(f)[0]["gespann"][0]["name"] == "Muster"


class TestSpielklasse:
    """Die Klasse ist der Schluessel fuer Spesen und Abrechnungsart im
    Artefakt. DFBnet nennt die Staffel oft beim Sponsor und Freundschafts-
    spiele nur mit einem Kuerzel -- die Stufe der Heimmannschaft macht sie
    lesbar."""

    def test_stadtliga_aus_der_kreisstufe(self) -> None:
        heim = mannschaft("T", "A", stufe="1.Kreisliga (A)")
        assert schiri.spielklasse("Brandible Stadtliga A", heim) == "Brandible Stadtliga A"
        heim = mannschaft("T", "A", stufe="2.Kreisliga (B)")
        assert schiri.spielklasse("Staffel 3", heim) == "Staffel 3 (Stadtliga B)"
        heim = mannschaft("T", "A", stufe="Kreisklasse")
        assert schiri.spielklasse("Staffel 4", heim) == "Staffel 4 (Stadtklasse)"

    def test_landesebene_bekommt_ihre_stufe(self) -> None:
        heim = mannschaft("T", "A", stufe="Landesklasse", ebene="STATE")
        assert schiri.spielklasse("Landesklasse Mitte", heim) == "Landesklasse Mitte"
        assert schiri.spielklasse("Sachsen Mitte", heim) == "Sachsen Mitte (Landesklasse)"

    def test_landesebene_ohne_landes_im_namen_wird_benannt(self) -> None:
        heim = mannschaft("T", "A", stufe="Oberliga", ebene="REGION")
        assert schiri.spielklasse("NOFV-Oberliga Süd", heim) == (
            "NOFV-Oberliga Süd (Oberliga, Landesebene)"
        )

    def test_landesfreundschaftsspiel(self) -> None:
        heim = mannschaft("T", "A", art="B-Junioren", stufe="Landesliga", ebene="STATE")
        assert schiri.spielklasse("FS/BJ/L-FS/FVS/1", heim) == "Landesfreundschaftsspiel"

    def test_kreisfreundschaftsspiel_mit_stufe_der_heimmannschaft(self) -> None:
        heim = mannschaft("T", "A")
        assert schiri.spielklasse("FS/H/K-FS/DD/1", heim) == "Freundschaftsspiel (Stadtoberliga)"

    def test_kreisfreundschaftsspiel_einer_landesmannschaft_bleibt_kreis(self) -> None:
        """Abgerechnet wird nach dem Spiel, nicht nach der Mannschaft."""
        heim = mannschaft("T", "A", stufe="Landesklasse", ebene="STATE")
        assert schiri.spielklasse("FS/H/K-FS/DD/1", heim) == "Freundschaftsspiel"

    def test_pokal_nach_der_hoeherklassigen_mannschaft(self) -> None:
        """Im Pokal gilt die Klasse der hoeheren Mannschaft, egal wer Heim ist."""
        heim = mannschaft("T", "A", stufe="2.Kreisliga (B)")
        gast = mannschaft("U", "B", stufe="1.Kreisliga (A)")
        assert schiri.spielklasse("Qualifikationsrunde (+3)", heim, gast) == (
            "Qualifikationsrunde (+3) (Stadtliga A)"
        )
        assert schiri.spielklasse("Qualifikationsrunde (+3)", gast, heim) == (
            "Qualifikationsrunde (+3) (Stadtliga A)"
        )

    def test_pokal_gegen_eine_landesmannschaft(self) -> None:
        heim = mannschaft("T", "A", stufe="Kreisklasse")
        gast = mannschaft("U", "B", stufe="Landesklasse", ebene="STATE")
        assert schiri.spielklasse("Stadtpokal 1. Runde", heim, gast) == (
            "Stadtpokal 1. Runde (Landesklasse)"
        )

    def test_ohne_mannschaft_bleibt_der_name(self) -> None:
        assert schiri.spielklasse("Stadtoberliga Frauen", None) == "Stadtoberliga Frauen"


class TestGrund:
    def test_zeitueberschreitung_in_worten(self) -> None:
        class TimeoutError_(Exception):
            pass

        TimeoutError_.__name__ = "TimeoutError"
        assert "nicht rechtzeitig" in schiri.grund(TimeoutError_("Timeout 120000ms exceeded"))

    def test_sonst_der_satz_des_fehlers(self) -> None:
        assert schiri.grund(schiri.AnmeldungAbgelehnt("Kennung prüfen")) == "Kennung prüfen"

    def test_ohne_satz_der_name(self) -> None:
        assert schiri.grund(ValueError()) == "ValueError"

    def test_lange_meldungen_werden_gekuerzt(self) -> None:
        assert len(schiri.grund(RuntimeError("x" * 5000))) <= 900
