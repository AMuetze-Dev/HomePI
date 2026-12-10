"""Reine Fachlogik - keine Datenbank, keine Fixtures, Millisekunden.

Was hier **nicht** steht: die Regeln der Spielordnung selbst. Die teilt sich
dieses Artefakt mit dem StaffelPilot - sie laufen im Pruefdienst, und ihre
Fristgrenzen sind dort getestet (`services/pruefdienst/tests/unit/regelwerk/
test_trainer_fristgrenzen.py`). Hier steht, was aus ihren Befunden fuer einen
Trainer wird: je Spieler ein Urteil, je Aufstellung eine Antwort.
"""

from __future__ import annotations

import datetime as dt

import pytest

from homepi_spielrecht import dienst

# ── Altersklassen sind Daten ──────────────────────────────────────────────


def test_herren_sind_freigegeben() -> None:
    klasse = dienst.altersklasse("herren")

    assert klasse.name == "Herren"
    assert klasse.freigegeben
    assert klasse.regelwert == "maenner"


@pytest.mark.parametrize("schluessel", ["ue32", "ue35", "ue40", "ue50"])
def test_alte_herren_gehoeren_zum_maennerbereich(schluessel: str) -> None:
    klasse = dienst.altersklasse(schluessel)

    assert klasse.freigegeben
    assert klasse.regelwert == schluessel


def test_die_jugend_ist_angelegt_aber_noch_nicht_freigegeben() -> None:
    """Fuer spaeter vorbereitet: die Klasse gibt es, pruefen laesst sie sich
    noch nicht - und die Meldung sagt warum."""
    with pytest.raises(dienst.AltersklasseGesperrt, match="Jugend"):
        dienst.altersklasse_waehlbar("a_junioren")


def test_jede_jugendklasse_steht_in_der_liste() -> None:
    schluessel = {k.schluessel for k in dienst.ALTERSKLASSEN}

    assert {"a_junioren", "b_junioren", "c_junioren", "d_junioren"} <= schluessel


def test_unbekannte_altersklasse() -> None:
    with pytest.raises(dienst.UngueltigeEingabe, match="Altersklasse"):
        dienst.altersklasse("bambini-plus")


def test_freigegebene_klasse_ist_waehlbar() -> None:
    assert dienst.altersklasse_waehlbar("herren").schluessel == "herren"


# ── Spielkennung aus dem, was der Trainer einfuegt ────────────────────────


@pytest.mark.parametrize(
    "eingabe",
    [
        "02TK7M5HIG000000VS5489B3VVDH3E4E",
        "  02TK7M5HIG000000VS5489B3VVDH3E4E  ",
        "https://www.dfbnet.org/sbo-mobile/v2/#/match-report/report/02TK7M5HIG000000VS5489B3VVDH3E4E",
        "https://www.dfbnet.org/sbo-mobile/v2/#/match-report/report/02TK7M5HIG000000VS5489B3VVDH3E4E/teams",
        "https://www.fussball.de/spiel/x-y/-/spiel/02TK7M5HIG000000VS5489B3VVDH3E4E",
    ],
)
def test_spielkennung_aus_link_oder_kennung(eingabe: str) -> None:
    assert dienst.spielkennung_aus(eingabe) == "02TK7M5HIG000000VS5489B3VVDH3E4E"


@pytest.mark.parametrize("eingabe", ["", "   ", "abc", "https://example.org/", "x" * 300])
def test_unbrauchbare_spielkennung(eingabe: str) -> None:
    with pytest.raises(dienst.UngueltigeEingabe, match="Spielkennung"):
        dienst.spielkennung_aus(eingabe)


# ── Hoehere Mannschaften ──────────────────────────────────────────────────


def test_hoehere_ohne_doppelte_und_ohne_die_eigene() -> None:
    assert dienst.hoehere_bereinigen(
        ["SV Muster", " SV Muster ", "SV Muster 2", "", "SV  Muster"], eigene="SV Muster 2"
    ) == ["SV Muster"]


def test_hoehere_hoechstens_fuenf() -> None:
    with pytest.raises(dienst.UngueltigeEingabe, match="höchstens 5"):
        dienst.hoehere_bereinigen([f"SV Muster {i}" for i in range(6)], eigene="SV Muster 9")


def test_unbestaetigte_hoehere_gehen_nicht_in_die_pruefung() -> None:
    """Nicht bestaetigt heisst: der Pruefdienst schliesst aus den Namen, und
    das Ergebnis sagt, dass es vorlaeufig ist."""
    angaben = dienst.angaben_fuer_pruefung(
        mannschaft={
            "name": "SV Muster 2",
            "altersklasse": "herren",
            "spieltage": 26,
            "hoehere": ["SV Muster"],
            "hoehere_bestaetigt": False,
        },
        spiel={"kennung": "K1", "heim": "SV Muster 2", "gast": "FC Probe"},
    )

    assert angaben["mannschaft"]["hoehere"] is None
    assert angaben["mannschaft"]["altersklasse"] == "maenner"
    assert angaben["spiel"]["kennung"] == "K1"


def test_bestaetigte_hoehere_gehen_in_die_pruefung_auch_leer() -> None:
    """Bestaetigt und leer heisst: es gibt keine hoehere Mannschaft. Das ist
    etwas anderes als "weiss ich nicht"."""
    angaben = dienst.angaben_fuer_pruefung(
        mannschaft={
            "name": "SV Muster",
            "altersklasse": "herren",
            "spieltage": None,
            "hoehere": [],
            "hoehere_bestaetigt": True,
        },
        spiel={"kennung": "K1"},
    )

    assert angaben["mannschaft"]["hoehere"] == []
    assert angaben["mannschaft"]["spieltage"] == 0


# ── Auswerten: je Spieler ein Urteil ──────────────────────────────────────


def _spieler(name: str, pass_nr: str, aufstellung: str = "startelf", trikot: str = "") -> dict:
    return {"name": name, "pass_nr": pass_nr, "aufstellung": aufstellung, "trikot": trikot}


def _befund(
    regel: str, schwere: str, person: str = "", pass_nr: str = "", text: str = "Text"
) -> dict:
    return {
        "regel": regel,
        "regelname": regel.replace("_", " ").title(),
        "schwere": schwere,
        "paragraf": "§ 68 (2) a) SpO SFV",
        "text": text,
        "person": person,
        "pass_nr": pass_nr,
    }


def _roh(spieler: list[dict], befunde: list[dict], **mehr: object) -> dict:
    return {"spieler": spieler, "befunde": befunde, **mehr}


def test_ohne_befund_ist_jeder_spielberechtigt() -> None:
    ergebnis = dienst.auswerten(
        _roh([_spieler("Muster, Max", "1"), _spieler("Probe, Paul", "2")], [])
    )

    assert [s["urteil"] for s in ergebnis["spieler"]] == ["spielberechtigt", "spielberechtigt"]
    assert ergebnis["gesamt"] == "zulaessig"
    assert ergebnis["zusammenfassung"] == "Alle 2 Spieler sind spielberechtigt."


def test_kritischer_befund_heisst_nicht_spielberechtigt() -> None:
    ergebnis = dienst.auswerten(
        _roh(
            [_spieler("Muster, Max", "1"), _spieler("Probe, Paul", "2")],
            [
                _befund(
                    "pflichtspielrecht_spaeter", "kritisch", "Muster, Max", "1", "erst ab 10.12."
                )
            ],
        )
    )

    max_ = ergebnis["spieler"][0]
    assert max_["urteil"] == "nicht_spielberechtigt"
    assert max_["befunde"][0]["text"] == "erst ab 10.12."
    assert max_["befunde"][0]["paragraf"] == "§ 68 (2) a) SpO SFV"
    assert ergebnis["gesamt"] == "nicht_zulaessig"
    assert ergebnis["zusammenfassung"] == "1 von 2 Spielern nicht spielberechtigt."


def test_warnung_heisst_pruefen() -> None:
    ergebnis = dienst.auswerten(
        _roh([_spieler("Muster, Max", "1")], [_befund("foto_alt", "warnung", "Muster, Max", "1")])
    )

    assert ergebnis["spieler"][0]["urteil"] == "pruefen"
    assert ergebnis["gesamt"] == "pruefen"
    assert ergebnis["zusammenfassung"] == "1 von 1 Spieler bitte prüfen."


def test_hinweis_aendert_das_urteil_nicht() -> None:
    ergebnis = dienst.auswerten(
        _roh([_spieler("Muster, Max", "1")], [_befund("info", "hinweis", "Muster, Max", "1")])
    )

    assert ergebnis["spieler"][0]["urteil"] == "spielberechtigt"
    assert ergebnis["spieler"][0]["befunde"][0]["schwere"] == "hinweis"
    assert ergebnis["gesamt"] == "zulaessig"


def test_der_schwerste_befund_entscheidet_und_steht_oben() -> None:
    ergebnis = dienst.auswerten(
        _roh(
            [_spieler("Muster, Max", "1")],
            [
                _befund("a", "hinweis", "Muster, Max", "1"),
                _befund("b", "warnung", "Muster, Max", "1"),
                _befund("c", "kritisch", "Muster, Max", "1"),
            ],
        )
    )

    spieler = ergebnis["spieler"][0]
    assert spieler["urteil"] == "nicht_spielberechtigt"
    assert [b["schwere"] for b in spieler["befunde"]] == ["kritisch", "warnung", "hinweis"]


def test_zuordnung_ueber_passnummer_vor_namen() -> None:
    """Zwei Spieler gleichen Namens: die Passnummer entscheidet."""
    ergebnis = dienst.auswerten(
        _roh(
            [_spieler("Müller, Tom", "11"), _spieler("Müller, Tom", "22")],
            [_befund("x", "kritisch", "Müller, Tom", "22")],
        )
    )

    assert [s["urteil"] for s in ergebnis["spieler"]] == [
        "spielberechtigt",
        "nicht_spielberechtigt",
    ]


def test_zuordnung_ueber_den_namen_ohne_passnummer() -> None:
    ergebnis = dienst.auswerten(
        _roh([_spieler("Muster, Max", "")], [_befund("x", "warnung", "Muster, Max")])
    )

    assert ergebnis["spieler"][0]["urteil"] == "pruefen"


def test_ersatzbank_gilt_bei_einwechslung() -> None:
    """Vor dem Spiel weiss niemand, wer eingewechselt wird. Ein Verstoss auf
    der Bank heisst: er darf nicht kommen."""
    ergebnis = dienst.auswerten(
        _roh(
            [_spieler("Muster, Max", "1", "bank")],
            [_befund("stammspieler_wartefrist", "kritisch", "Muster, Max", "1")],
        )
    )

    spieler = ergebnis["spieler"][0]
    assert spieler["urteil"] == "nicht_spielberechtigt"
    assert spieler["hinweis"] == "Darf nicht eingewechselt werden."


def test_befund_ohne_person_steht_bei_der_mannschaft() -> None:
    ergebnis = dienst.auswerten(
        _roh(
            [_spieler("A", "1"), _spieler("B", "2"), _spieler("C", "3")],
            [_befund("stammspieler_limit", "kritisch", text="3 Stammspieler, erlaubt sind 2")],
        )
    )

    assert all(s["urteil"] == "spielberechtigt" for s in ergebnis["spieler"])
    assert ergebnis["mannschaft"][0]["text"] == "3 Stammspieler, erlaubt sind 2"
    assert ergebnis["gesamt"] == "nicht_zulaessig"
    assert ergebnis["zusammenfassung"] == (
        "Alle 3 Spieler sind einzeln spielberechtigt, aber die Aufstellung verstößt "
        "gegen eine Regel."
    )


def test_obergrenze_bekommt_eine_erklaerung_fuer_vor_dem_spiel() -> None:
    """Auf dem Bogen zaehlt jeder mit. Zulaessig ist, nur zwei davon
    einzusetzen - das muss beim Befund stehen, sonst streicht der Trainer
    unnoetig Spieler."""
    ergebnis = dienst.auswerten(
        _roh([_spieler("A", "1")], [_befund("stammspieler_limit", "kritisch", text="...")])
    )

    assert "einzusetzen" in ergebnis["mannschaft"][0]["erklaerung"]


def test_befund_zu_unbekannter_person_geht_nicht_verloren() -> None:
    ergebnis = dienst.auswerten(
        _roh([_spieler("A", "1")], [_befund("x", "warnung", "Niemand, Nie", "99")])
    )

    assert ergebnis["mannschaft"][0]["person"] == "Niemand, Nie"
    assert ergebnis["gesamt"] == "pruefen"


def test_fehlerhafte_regel_macht_die_pruefung_unvollstaendig() -> None:
    ergebnis = dienst.auswerten(
        _roh([_spieler("A", "1")], [_befund("regel_fehlerhaft", "kritisch", text="kaputt")])
    )

    assert ergebnis["unvollstaendig"]
    assert ergebnis["gesamt"] == "nicht_zulaessig"


def test_reihenfolge_startelf_vor_bank_dann_trikot() -> None:
    ergebnis = dienst.auswerten(
        _roh(
            [
                _spieler("Bank 14", "4", "bank", "14"),
                _spieler("Elf 9", "9", "startelf", "9"),
                _spieler("Elf 1", "1", "startelf", "1"),
                _spieler("Elf ohne", "0", "startelf", ""),
            ],
            [],
        )
    )

    assert [s["name"] for s in ergebnis["spieler"]] == ["Elf 1", "Elf 9", "Elf ohne", "Bank 14"]


def test_leere_aufstellung_ist_keine_saubere() -> None:
    """Keine Spieler heisst: in DFBnet steht noch keine Aufstellung. Das darf
    nicht als "alle spielberechtigt" durchgehen."""
    ergebnis = dienst.auswerten(_roh([], []))

    assert ergebnis["gesamt"] == "keine_aufstellung"
    assert "Aufstellung" in ergebnis["zusammenfassung"]


def test_vorlaeufig_wenn_hoehere_nicht_bestaetigt() -> None:
    ergebnis = dienst.auswerten(_roh([_spieler("A", "1")], [], hoehere_bestaetigt=False))

    assert ergebnis["vorlaeufig"]


def test_nicht_vorlaeufig_wenn_bestaetigt() -> None:
    ergebnis = dienst.auswerten(_roh([_spieler("A", "1")], [], hoehere_bestaetigt=True))

    assert not ergebnis["vorlaeufig"]


def test_entwurf_kommt_mit_und_fehlt_als_nein() -> None:
    """Geprueft wird meist vor der Freigabe. Aeltere Ergebnisse kennen das
    Feld nicht - dann ist nichts bekannt, und es steht nichts da."""
    roh = _roh([_spieler("A", "1")], [])

    assert dienst.auswerten({**roh, "entwurf": True})["entwurf"] is True
    assert dienst.auswerten(roh)["entwurf"] is False


def test_unbekannte_schwere_gilt_als_warnung() -> None:
    """Lieber einmal zu oft hinsehen als einen Verstoss durchwinken."""
    ergebnis = dienst.auswerten(
        _roh([_spieler("A", "1")], [_befund("x", "katastrophal", "A", "1")])
    )

    assert ergebnis["spieler"][0]["urteil"] == "pruefen"


# ── Spiele ────────────────────────────────────────────────────────────────


def test_naechstes_spiel_ist_das_erste_ab_heute() -> None:
    spiele = [
        {"id": "alt", "datum": "2026-12-01", "uhrzeit": "14:00"},
        {"id": "spaeter", "datum": "2026-12-20", "uhrzeit": "14:00"},
        {"id": "heute", "datum": "2026-12-07", "uhrzeit": "19:30"},
        {"id": "ohne", "datum": "", "uhrzeit": ""},
    ]

    sortiert = dienst.sortiert(spiele, dt.date(2026, 12, 7))

    assert [s["id"] for s in sortiert] == ["heute", "spaeter", "ohne", "alt"]
    assert dienst.naechstes(spiele, dt.date(2026, 12, 7)) == "heute"


def test_kein_naechstes_spiel() -> None:
    assert dienst.naechstes([{"id": "a", "datum": "2026-01-01"}], dt.date(2026, 12, 7)) is None


# ── Auftraege und Pruefdienst ─────────────────────────────────────────────


def test_abgeschlossener_auftrag_nimmt_nichts_mehr() -> None:
    dienst.darf_abschliessen("laeuft")
    with pytest.raises(dienst.AuftragAbgeschlossen):
        dienst.darf_abschliessen("fertig")


def test_pruefdienst_zustand() -> None:
    jetzt = dt.datetime(2026, 12, 7, 12, tzinfo=dt.UTC)

    assert dienst.pruefdienst_zustand(jetzt, None, False, konto_gesetzt=False) == "fehlt"
    assert dienst.pruefdienst_zustand(jetzt, None, True, konto_gesetzt=True) == "bereit"
    assert dienst.pruefdienst_zustand(jetzt, None, False, konto_gesetzt=True) == "still"
    vor_einer_minute = jetzt - dt.timedelta(seconds=60)
    assert (
        dienst.pruefdienst_zustand(jetzt, vor_einer_minute, False, konto_gesetzt=True) == "bereit"
    )


def test_dienstkonto_braucht_namen_und_recht() -> None:
    assert dienst.ist_dienstkonto("Pruefdienst", verwalter=True, dienstkonto="pruefdienst")
    assert not dienst.ist_dienstkonto("pruefdienst", verwalter=False, dienstkonto="pruefdienst")
    assert not dienst.ist_dienstkonto("trainer", verwalter=True, dienstkonto="pruefdienst")
    assert not dienst.ist_dienstkonto("pruefdienst", verwalter=True, dienstkonto="")


def test_dienstkonto_und_schluessel_vom_staffelpiloten() -> None:
    umgebung = {"STAFFELPILOT_DIENSTKONTO": "pd", "STAFFELPILOT_SCHLUESSEL": "abc"}

    assert dienst.dienstkonto_aus(umgebung) == "pd"
    assert dienst.schluessel_aus(umgebung) == b"abc"
    eigene = {**umgebung, "SPIELRECHT_DIENSTKONTO": "eigen", "SPIELRECHT_SCHLUESSEL": "xyz"}
    assert dienst.dienstkonto_aus(eigene) == "eigen"
    assert dienst.schluessel_aus(eigene) == b"xyz"


def test_ohne_schluessel_wird_nichts_gespeichert() -> None:
    with pytest.raises(dienst.SchluesselFehlt):
        dienst.schluessel_aus({})


def test_verschluesseln_hin_und_zurueck() -> None:
    from cryptography.fernet import Fernet

    schluessel = Fernet.generate_key()
    geheim = dienst.verschluesseln("geheim", schluessel)

    assert "geheim" not in geheim
    assert dienst.entschluesseln(geheim, schluessel) == "geheim"
    with pytest.raises(dienst.SchluesselPasstNicht):
        dienst.entschluesseln(geheim, Fernet.generate_key())


# ── Gegenpruefung ─────────────────────────────────────────────────────────


def _gegner(*schweren: str, anzahl: int = 15, luecken: tuple[str, ...] = ()) -> dict:
    return {
        "gegner": "SG Probe 2",
        "anzahl": anzahl,
        "befunde": [
            {"regel": f"r{i}", "schwere": s, "text": "…", "person": "Muster, Max"}
            for i, s in enumerate(schweren)
        ],
        "hoehere": ["SG Probe"],
        "luecken": list(luecken),
    }


@pytest.mark.parametrize("datum", ["2026-12-09", "2026-12-10"])
def test_den_gegner_prueft_man_ab_dem_spieltag(datum: str) -> None:
    dienst.gegner_pruefbar({"datum": datum}, dt.date(2026, 12, 10))


@pytest.mark.parametrize("datum", ["2026-12-11", "", None])
def test_vorher_oder_ohne_datum_nicht(datum: str | None) -> None:
    with pytest.raises(dienst.GegnerNochNicht, match="Spieltag"):
        dienst.gegner_pruefbar({"datum": datum}, dt.date(2026, 12, 10))


@pytest.mark.parametrize(
    ("schweren", "gesamt", "text"),
    [
        ((), "sauber", "15 Spieler geprüft, kein Verstoß gefunden."),
        (("hinweis",), "sauber", "15 Spieler geprüft, kein Verstoß gefunden."),
        (("warnung",), "pruefen", "15 Spieler geprüft, 1 Punkt bitte selbst prüfen."),
        (("warnung", "kritisch"), "verstoss", "15 Spieler geprüft, 1 möglicher Verstoß."),
        (("kritisch", "kritisch"), "verstoss", "15 Spieler geprüft, 2 mögliche Verstöße."),
    ],
)
def test_gegner_auswerten(schweren: tuple[str, ...], gesamt: str, text: str) -> None:
    ergebnis = dienst.auswerten_gegner(_gegner(*schweren))

    assert ergebnis["gesamt"] == gesamt
    assert ergebnis["zusammenfassung"] == text
    assert len(ergebnis["befunde"]) == len(schweren)


def test_gegner_ohne_aufstellung_ist_nicht_sauber() -> None:
    assert dienst.auswerten_gegner(_gegner(anzahl=0))["gesamt"] == "keine_aufstellung"


def test_luecken_beim_gegner_stehen_in_der_antwort() -> None:
    """ "Kein Verstoss" ist eine Behauptung, wenn nicht alles pruefbar war."""
    ergebnis = dienst.auswerten_gegner(_gegner(luecken=("Es fehlen Minuten.",)))

    assert "nicht alles" in ergebnis["zusammenfassung"]
    assert ergebnis["luecken"] == ["Es fehlen Minuten."]


def test_schwerste_befunde_des_gegners_zuerst_und_ohne_vorabhinweis() -> None:
    """ "Vor dem Spiel zaehlt jeder mit" ist hinterher falsch."""
    roh = _gegner("warnung", "kritisch")
    roh["befunde"][1]["regel"] = "stammspieler_limit"

    befunde = dienst.auswerten_gegner(roh)["befunde"]

    assert befunde[0]["regel"] == "stammspieler_limit"
    assert befunde[0]["erklaerung"] == ""
