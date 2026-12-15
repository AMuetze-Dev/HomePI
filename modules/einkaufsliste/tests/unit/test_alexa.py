"""Was der Abgleich mit der Alexa-Liste entscheidet - ohne HA, ohne Datenbank.

Die Texte der Mengen- und Kuerzeltests sind so in der echten Alexa-Liste
vorgekommen.
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

import pytest

from homepi_einkaufsliste.dienst import (
    AlexaArtikel,
    AlexaUnvollstaendig,
    Begriff,
    NeuerEintrag,
    Verknuepfung,
    Zeile,
    alexa_eingeschaltet,
    alexa_gestoert,
    alexa_zugang_aus,
    gleiche_ab,
    ohne_ladenkuerzel,
    passt,
    suchbegriff,
    zerlege_menge,
)

JETZT = datetime(2026, 12, 15, 8, 0, tzinfo=UTC)

# --- Menge -------------------------------------------------------------------


@pytest.mark.parametrize(
    ("gesagt", "text", "anzahl"),
    [
        ("zwei Milch", "Milch", 2),
        ("2 zucchini", "zucchini", 2),
        (" 2 brokkolie", "brokkolie", 2),
        (" 4 karotten", "karotten", 4),
        ("1x eis vanille 2,5l", "eis vanille 2,5l", 1),
        ("1\u00d7 ketchup", "ketchup", 1),
        ("2 x Butter", "Butter", 2),
        ("eine Gurke", "Gurke", 1),
        ("zwölf Eier", "Eier", 12),
        ("Zwei Packungen Nudeln", "Nudeln", 2),
        ("3 Stück Butter", "Butter", 3),
        # Ein Gebinde, das etwas aussagt, bleibt stehen.
        ("2 Dosen Mais", "Dosen Mais", 2),
        # Die Zahl hinter dem Kuerzel zaehlt, das Kuerzel bleibt.
        ("K  1 kürbis", "K kürbis", 1),
        ("K 2 kürbis", "K kürbis", 2),
    ],
)
def test_eine_zahl_am_anfang_ist_die_anzahl(gesagt: str, text: str, anzahl: int) -> None:
    assert zerlege_menge(gesagt) == (text, anzahl)


@pytest.mark.parametrize(
    "text",
    [
        "500 g Hackfleisch",
        "200g kochschinken",
        "2 kg Mehl",
        "zwei Liter Milch",
        "2,5 l Cola",
        "100 Teelichter",
        "0 Cola",
        "K pastinaken ca 10 stck brauch ich",
        "K lachs",
        "Klopapier (w)",
        "Eier",
        "Einlegegurken",
        "2",
        "2 Packungen",
    ],
)
def test_gewicht_und_alles_andere_bleibt_text(text: str) -> None:
    assert zerlege_menge(text) == (text, 1)


def test_leerzeichen_zaehlen_nicht() -> None:
    assert zerlege_menge("K pastinaken  ca 10 stck") == ("K pastinaken ca 10 stck", 1)


# --- K und L -----------------------------------------------------------------


@pytest.mark.parametrize(
    ("text", "gesucht"),
    [
        ("K lachs", "lachs"),
        ("L mozarella", "mozarella"),
        ("k pre", "pre"),
        ("Flammkuchen (k)", "Flammkuchen"),
        ("Glühwein und punsch (k)", "Glühwein und punsch"),
        ("K roggenmischbrot", "roggenmischbrot"),
        # Kein Kuerzel:
        ("Klopapier (w)", "Klopapier (w)"),
        ("Kartoffeln", "Kartoffeln"),
        ("K", "K"),
        ("Lachs", "Lachs"),
    ],
)
def test_das_ladenkuerzel_faellt_fuer_die_suche_weg(text: str, gesucht: str) -> None:
    assert ohne_ladenkuerzel(text) == gesucht


def test_k_milch_ist_der_begriff_milch() -> None:
    milch = Begriff("Milch", ("H-Milch",), ("Buttermilch",))

    assert suchbegriff("K milch", [milch]) == milch
    assert suchbegriff("L H-Milch", [milch]).ausschluesse == ("Buttermilch",)


def test_k_lachs_findet_lachs() -> None:
    assert passt(suchbegriff("K lachs", []), "Räucherlachs")


# --- Zugang ------------------------------------------------------------------

VOLL = {
    "EINKAUFSLISTE_HA_URL": "http://ha:8123/",
    "EINKAUFSLISTE_HA_TOKEN": "geheim",
    "EINKAUFSLISTE_HA_LISTE": "todo.einkauf",
}


def test_ohne_token_ist_die_anbindung_aus() -> None:
    assert alexa_zugang_aus({}) is None
    assert not alexa_eingeschaltet({})
    assert alexa_zugang_aus({**VOLL, "EINKAUFSLISTE_HA_TOKEN": " "}) is None


def test_vollstaendiger_zugang() -> None:
    zugang = alexa_zugang_aus(VOLL)

    assert zugang is not None
    assert (zugang.url, zugang.liste) == ("http://ha:8123", "todo.einkauf")
    assert "geheim" not in repr(zugang)


def test_ein_halber_zugang_nennt_was_fehlt() -> None:
    halb = {**VOLL, "EINKAUFSLISTE_HA_LISTE": ""}

    assert alexa_eingeschaltet(halb)
    with pytest.raises(AlexaUnvollstaendig, match="EINKAUFSLISTE_HA_LISTE"):
        alexa_zugang_aus(halb)


# --- Stoerung ----------------------------------------------------------------


def test_gestoert_erst_nach_dreissig_minuten() -> None:
    assert not alexa_gestoert(JETZT - timedelta(minutes=29), "Antwort 500", JETZT)
    assert alexa_gestoert(JETZT - timedelta(minutes=31), "Antwort 500", JETZT)
    # Auch ohne Fehler: dann laeuft der Zeitplaner nicht.
    assert alexa_gestoert(JETZT - timedelta(minutes=31), None, JETZT)


def test_nie_gelungen_ist_nur_mit_fehler_eine_stoerung() -> None:
    assert not alexa_gestoert(None, None, JETZT)
    assert alexa_gestoert(None, "Antwort 401", JETZT)


# --- Abgleich ----------------------------------------------------------------


def alexa(uid: str, text: str, offen: bool = True) -> AlexaArtikel:
    return AlexaArtikel(uid, text, offen)


def test_ein_neuer_artikel_kommt_auf_die_liste() -> None:
    ergebnis = gleiche_ab([alexa("a", "zwei Milch")], [], [], JETZT)

    assert ergebnis.neu == [NeuerEintrag("Milch", 2, ["a"])]
    assert ergebnis.senden == {}


def test_was_beim_ersten_sehen_erledigt_ist_wird_ignoriert() -> None:
    ergebnis = gleiche_ab([alexa("a", "Milch", offen=False)], [], [], JETZT)

    assert ergebnis.neu == []
    assert ergebnis.verknuepfungen == []


def test_steht_er_schon_offen_wird_nur_verknuepft() -> None:
    ergebnis = gleiche_ab([alexa("a", "2 MILCH")], [Zeile("1", "Milch", False)], [], JETZT)

    assert ergebnis.neu == []
    assert ergebnis.verknuepfungen == [Verknuepfung("a", "1", True)]


def test_durchgestrichenes_wird_neu_eingetragen() -> None:
    ergebnis = gleiche_ab([alexa("a", "Milch")], [Zeile("1", "Milch", True)], [], JETZT)

    assert ergebnis.neu == [NeuerEintrag("Milch", 1, ["a"])]


def test_zweimal_dasselbe_gibt_einen_eintrag() -> None:
    ergebnis = gleiche_ab([alexa("a", "Milch"), alexa("b", "milch")], [], [], JETZT)

    assert ergebnis.neu == [NeuerEintrag("Milch", 1, ["a", "b"])]


def test_ein_artikel_ohne_text_wird_uebergangen() -> None:
    assert gleiche_ab([alexa("a", "  ")], [], [], JETZT).neu == []


def test_ein_ueberlanger_text_wird_gekuerzt() -> None:
    assert len(gleiche_ab([alexa("a", "x" * 300)], [], [], JETZT).neu[0].text) == 100


def test_unveraendert_passiert_nichts() -> None:
    ergebnis = gleiche_ab(
        [alexa("a", "Milch")],
        [Zeile("1", "Milch", False)],
        [Verknuepfung("a", "1", True)],
        JETZT,
    )

    assert (ergebnis.neu, ergebnis.abhaken, ergebnis.oeffnen) == ([], [], [])
    assert ergebnis.senden == {}


@pytest.mark.parametrize("zeilen", [[Zeile("1", "Milch", True)], []])
def test_in_homepi_abgehakt_oder_geloescht_wird_in_alexa_abgehakt(zeilen: list[Zeile]) -> None:
    verknuepft = Verknuepfung("a", zeilen[0].id if zeilen else None, True)

    ergebnis = gleiche_ab([alexa("a", "Milch")], zeilen, [verknuepft], JETZT)

    assert ergebnis.senden == {"a": False}
    assert (ergebnis.neu, ergebnis.abhaken, ergebnis.oeffnen) == ([], [], [])


def test_in_homepi_wieder_geoeffnet_wird_in_alexa_geoeffnet() -> None:
    ergebnis = gleiche_ab(
        [alexa("a", "Milch", offen=False)],
        [Zeile("1", "Milch", False)],
        [Verknuepfung("a", "1", False)],
        JETZT,
    )

    assert ergebnis.senden == {"a": True}
    assert ergebnis.abhaken == []


def test_in_alexa_abgehakt_wird_in_homepi_abgehakt() -> None:
    ergebnis = gleiche_ab(
        [alexa("a", "Milch", offen=False)],
        [Zeile("1", "Milch", False)],
        [Verknuepfung("a", "1", True)],
        JETZT,
    )

    assert ergebnis.abhaken == ["1"]
    assert ergebnis.verknuepfungen == [Verknuepfung("a", "1", False)]


def test_in_alexa_wieder_geoeffnet_wird_in_homepi_geoeffnet() -> None:
    ergebnis = gleiche_ab(
        [alexa("a", "Milch")],
        [Zeile("1", "Milch", True)],
        [Verknuepfung("a", "1", False)],
        JETZT,
    )

    assert ergebnis.oeffnen == ["1"]
    assert (ergebnis.neu, ergebnis.senden) == ([], {})


def test_in_alexa_wieder_geoeffnet_und_hier_geloescht_wird_neu_eingetragen() -> None:
    ergebnis = gleiche_ab([alexa("a", "Milch")], [], [Verknuepfung("a", None, False)], JETZT)

    assert ergebnis.neu == [NeuerEintrag("Milch", 1, ["a"])]


def test_ein_geloeschter_artikel_hakt_ab_und_wird_vergessen() -> None:
    ergebnis = gleiche_ab([], [Zeile("1", "Milch", False)], [Verknuepfung("a", "1", True)], JETZT)

    assert ergebnis.abhaken == ["1"]
    assert ergebnis.vergessen == ["a"]


def test_geloescht_in_alexa_aber_in_homepi_wieder_offen_bleibt_offen() -> None:
    ergebnis = gleiche_ab([], [Zeile("1", "Milch", False)], [Verknuepfung("a", "1", False)], JETZT)

    assert ergebnis.abhaken == []
    assert ergebnis.vergessen == ["a"]


def test_beide_erledigt_und_der_eintrag_geloescht_wird_vergessen() -> None:
    ergebnis = gleiche_ab(
        [alexa("a", "Milch", offen=False)], [], [Verknuepfung("a", None, True)], JETZT
    )

    assert ergebnis.vergessen == ["a"]


# --- Was gesendet, aber noch nicht bestaetigt ist ----------------------------


def test_bestaetigtes_senden_wird_der_neue_stand() -> None:
    ergebnis = gleiche_ab(
        [alexa("a", "Milch", offen=False)],
        [Zeile("1", "Milch", True)],
        [Verknuepfung("a", "1", True, gesendet=False)],
        JETZT,
    )

    assert ergebnis.verknuepfungen == [Verknuepfung("a", "1", False)]
    assert ergebnis.senden == {}


def test_ein_alter_alexa_stand_oeffnet_nichts_wieder() -> None:
    """Eben abgehakt und gesendet, Amazon antwortet noch mit "offen"."""
    ergebnis = gleiche_ab(
        [alexa("a", "Milch")],
        [Zeile("1", "Milch", True)],
        [Verknuepfung("a", "1", True, gesendet=False)],
        JETZT,
    )

    assert ergebnis.oeffnen == []
    assert ergebnis.senden == {"a": False}


def test_gesendet_und_dann_in_homepi_wieder_geoeffnet_bleibt_offen() -> None:
    """Sonst hakte unser eigenes Abhaken den Eintrag gleich wieder ab."""
    ergebnis = gleiche_ab(
        [alexa("a", "Milch", offen=False)],
        [Zeile("1", "Milch", False)],
        [Verknuepfung("a", "1", True, gesendet=False)],
        JETZT,
    )

    assert ergebnis.abhaken == []
    assert ergebnis.senden == {"a": True}


# --- Mehrere Artikel an einem Eintrag ----------------------------------------


def test_ein_doppelter_artikel_weniger_hakt_nicht_ab() -> None:
    ergebnis = gleiche_ab(
        [alexa("a", "Milch", offen=False), alexa("b", "Milch")],
        [Zeile("1", "Milch", False)],
        [Verknuepfung("a", "1", True), Verknuepfung("b", "1", True)],
        JETZT,
    )

    assert ergebnis.abhaken == []
    assert ergebnis.vergessen == ["a"]


def test_wieder_oeffnen_oeffnet_in_alexa_nur_einen() -> None:
    ergebnis = gleiche_ab(
        [alexa("a", "Milch", offen=False), alexa("b", "Milch", offen=False)],
        [Zeile("1", "Milch", False)],
        [Verknuepfung("a", "1", False), Verknuepfung("b", "1", False)],
        JETZT,
    )

    assert ergebnis.senden == {"a": True}
    assert ergebnis.vergessen == ["b"]


# --- Schutz vor einer faelschlich leeren Antwort -----------------------------

ZEILEN = [Zeile(str(i), f"Ware {i}", False) for i in range(3)]


def test_drei_auf_einmal_verschwunden_wartet_ab() -> None:
    verknuepft = [Verknuepfung(f"u{i}", str(i), True) for i in range(3)]

    ergebnis = gleiche_ab([], ZEILEN, verknuepft, JETZT)

    assert (ergebnis.abhaken, ergebnis.vergessen) == ([], [])
    assert {v.vermisst_seit for v in ergebnis.verknuepfungen} == {JETZT}


def test_beim_naechsten_abgleich_immer_noch_weg_hakt_ab() -> None:
    seit = JETZT - timedelta(minutes=5)
    verknuepft = [Verknuepfung(f"u{i}", str(i), True, vermisst_seit=seit) for i in range(3)]

    assert gleiche_ab([], ZEILEN, verknuepft, JETZT).abhaken == ["0", "1", "2"]


def test_der_knopf_gleich_danach_hakt_noch_nicht_ab() -> None:
    seit = JETZT - timedelta(seconds=20)
    verknuepft = [Verknuepfung(f"u{i}", str(i), True, vermisst_seit=seit) for i in range(3)]

    assert gleiche_ab([], ZEILEN, verknuepft, JETZT).abhaken == []


def test_wieder_aufgetaucht_ist_nichts_gewesen() -> None:
    seit = JETZT - timedelta(minutes=5)
    verknuepft = [Verknuepfung(f"u{i}", str(i), True, vermisst_seit=seit) for i in range(3)]
    artikel = [alexa(f"u{i}", f"Ware {i}") for i in range(3)]

    ergebnis = gleiche_ab(artikel, ZEILEN, verknuepft, JETZT)

    assert ergebnis.abhaken == []
    assert all(v.vermisst_seit is None for v in ergebnis.verknuepfungen)
