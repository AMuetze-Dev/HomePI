"""Reine Fachlogik - keine Datenbank, keine Fixtures, Millisekunden."""

from __future__ import annotations

import datetime as dt
import io
import random
import uuid
import wave

import pytest

from homepi_kinderzimmer import dienst
from homepi_kinderzimmer.dienst import (
    AufnahmeInGebrauch,
    AufnahmeUngueltig,
    SpielNichtVerfuegbar,
    UidUngueltig,
)
from homepi_kinderzimmer.schemas import (
    AufnahmeAusgabe,
    Einstellungen,
    EreignisEingang,
    FigurAusgabe,
    Knopf,
    SymbolAusgabe,
)

JETZT = dt.datetime(2026, 11, 20, 9, 0, tzinfo=dt.UTC)


def wav(
    sekunden: float = 1.0,
    rate: int = 22050,
    kanaele: int = 1,
    breite: int = 2,
) -> bytes:
    puffer = io.BytesIO()
    with wave.open(puffer, "wb") as datei:
        datei.setnchannels(kanaele)
        datei.setsampwidth(breite)
        datei.setframerate(rate)
        datei.writeframes(b"\x00" * int(sekunden * rate) * kanaele * breite)
    return puffer.getvalue()


def aufnahme(**felder: object) -> AufnahmeAusgabe:
    werte: dict[str, object] = {
        "id": uuid.uuid4(),
        "titel": "Oma sagt Hallo",
        "art": "stimme",
        "dauer_ms": 1500,
        "bytes": 66000,
        "sha256": "a" * 64,
        "angelegt": JETZT,
    }
    werte.update(felder)
    return AufnahmeAusgabe.model_validate(werte)


def figur(**felder: object) -> FigurAusgabe:
    werte: dict[str, object] = {
        "id": uuid.uuid4(),
        "uid": "04A1B2C3D4E5F6",
        "name": "Oma",
        "art": "familie",
        "farbe": None,
        "form": None,
        "menge": None,
        "stimme": None,
        "klang": None,
    }
    werte.update(felder)
    return FigurAusgabe.model_validate(werte)


# --- UID ---------------------------------------------------------------------


@pytest.mark.parametrize(
    ("roh", "erwartet"),
    [
        ("04:a1:b2:c3:d4:e5:f6", "04A1B2C3D4E5F6"),
        ("04 A1 B2 C3", "04A1B2C3"),
        ("04-a1-b2-c3-d4-e5-f6-07-08-09", "04A1B2C3D4E5F6070809"),
        ("  04a1b2c3d4e5f6 ", "04A1B2C3D4E5F6"),
    ],
)
def test_uid_wird_einheitlich_geschrieben(roh: str, erwartet: str) -> None:
    """Der PN532 liefert Bytes, ein Handy zeigt 04:A1:..., jemand tippt
    klein - gemeint ist jedes Mal dieselbe Figur."""
    assert dienst.normalisiere_uid(roh) == erwartet


@pytest.mark.parametrize("roh", ["", "04A1B2", "04A1B2C3D4", "ZZA1B2C3", "04A1B2C3D4E5F60708"])
def test_falsche_uid_wird_abgelehnt(roh: str) -> None:
    with pytest.raises(UidUngueltig, match="Byte"):
        dienst.normalisiere_uid(roh)


# --- Aufnahmen -----------------------------------------------------------------


def test_passende_wav_wird_vermessen() -> None:
    daten = wav(sekunden=2.0)

    info = dienst.pruefe_wav(daten)

    assert info.dauer_ms == 2000
    assert info.bytes == len(daten)
    assert len(info.sha256) == 64


@pytest.mark.parametrize(
    ("daten", "grund"),
    [
        (b"kein wav", "keine WAV"),
        (wav(rate=44100), "22050"),
        (wav(kanaele=2), "mono"),
        (wav(breite=1), "16 Bit"),
        (wav(sekunden=31), "30 Sekunden"),
        (wav(sekunden=0), "leer"),
    ],
)
def test_unpassende_aufnahme_wird_mit_grund_abgelehnt(daten: bytes, grund: str) -> None:
    """Der ESP spielt die Samples ohne Decoder ab. Was hier durchrutscht,
    kommt dort als Rauschen oder gar nicht an."""
    with pytest.raises(AufnahmeUngueltig, match=grund):
        dienst.pruefe_wav(daten)


def test_benutzte_aufnahme_laesst_sich_nicht_loeschen() -> None:
    gemeint = uuid.uuid4()
    figuren = [figur(name="Oma", stimme=gemeint), figur(name="Kuh", uid="04A1B2C3")]
    knoepfe = [Knopf(nummer=2, klang=gemeint)]

    with pytest.raises(AufnahmeInGebrauch, match="Figur „Oma“, Knopf 2"):
        dienst.pruefe_loeschbar(gemeint, figuren, knoepfe)


def test_unbenutzte_aufnahme_darf_weg() -> None:
    dienst.pruefe_loeschbar(uuid.uuid4(), [figur()], [Knopf(nummer=1)])


def test_unbekannte_aufnahme_wird_nicht_zugeordnet() -> None:
    bekannt = {uuid.uuid4()}
    fremd = uuid.uuid4()

    with pytest.raises(dienst.AufnahmeUnbekannt):
        dienst.pruefe_aufnahmen_vorhanden([fremd, None], bekannt)
    dienst.pruefe_aufnahmen_vorhanden([None, *bekannt], bekannt)


# --- Einstellungen -------------------------------------------------------------


def test_spielauswahl_mit_bereiten_spielen_geht_durch() -> None:
    dienst.pruefe_spielauswahl(Einstellungen(spiele_aktiv=["stimmen"], startspiel="stimmen"))


def test_geplantes_spiel_laesst_sich_nicht_einschalten() -> None:
    """Die Firmware kann es noch nicht - eingeschaltet waere es ein Knopf
    auf dem Elternpult, der nichts tut."""
    with pytest.raises(SpielNichtVerfuegbar, match="Finde etwas Rotes"):
        dienst.pruefe_spielauswahl(
            Einstellungen(spiele_aktiv=["stimmen", "farben"], startspiel="stimmen")
        )


def test_unbekanntes_spiel_wird_abgelehnt() -> None:
    with pytest.raises(SpielNichtVerfuegbar, match="quatsch"):
        dienst.pruefe_spielauswahl(Einstellungen(spiele_aktiv=["quatsch"], startspiel="quatsch"))


def test_startspiel_muss_eingeschaltet_sein() -> None:
    with pytest.raises(SpielNichtVerfuegbar, match="Startspiel"):
        dienst.pruefe_spielauswahl(
            Einstellungen(spiele_aktiv=["stimmen"], startspiel="licht-und-klang")
        )


def test_knopf_darf_nicht_doppelt_vorkommen() -> None:
    with pytest.raises(ValueError, match="nur einmal"):
        Einstellungen(knoepfe=[Knopf(nummer=1), Knopf(nummer=1)])


# --- Manifest ------------------------------------------------------------------


def test_manifest_enthaelt_jede_aufnahme_mit_titel_und_art() -> None:
    """Am Elternpult laesst sich jede Aufnahme auf einen Knopf legen - also
    muss das Geraet auch die haben, die gerade nirgends liegen."""
    oma, muh, uebrig, glocke = aufnahme(), aufnahme(), aufnahme(), aufnahme(art="klang")
    figuren = [figur(stimme=oma.id, klang=muh.id)]
    einstellungen = Einstellungen(knoepfe=[Knopf(nummer=1, klang=glocke.id)])

    manifest = dienst.baue_manifest(einstellungen, figuren, [oma, muh, uebrig, glocke])

    assert {d.id for d in manifest.dateien} == {str(a.id) for a in (oma, muh, uebrig, glocke)}
    glocke_datei = next(d for d in manifest.dateien if d.id == str(glocke.id))
    assert (glocke_datei.titel, glocke_datei.art) == ("Oma sagt Hallo", "klang")
    assert manifest.format == 1
    assert manifest.figuren[0].stimme == str(oma.id)
    assert manifest.einstellungen.knoepfe[0].klang == str(glocke.id)


def test_stand_haengt_am_inhalt_nicht_an_der_reihenfolge() -> None:
    """Gleicher Inhalt, gleicher Stand - sonst glaubt das Geraet nach jedem
    Speichern an eine Aenderung und laedt alles neu."""
    a, b = figur(name="A", uid="04A1B2C3"), figur(name="B", uid="04A1B2C4")
    e = Einstellungen()

    assert dienst.baue_manifest(e, [a, b], []).stand == dienst.baue_manifest(e, [b, a], []).stand


def test_jede_aenderung_aendert_den_stand() -> None:
    e = Einstellungen()
    vorher = dienst.baue_manifest(e, [figur()], []).stand

    assert dienst.baue_manifest(e, [figur(name="Opa")], []).stand != vorher
    assert dienst.baue_manifest(Einstellungen(lautstaerke_max=41), [figur()], []).stand != vorher
    neue_datei = aufnahme(sha256="b" * 64)
    mit_datei = dienst.baue_manifest(e, [figur(stimme=neue_datei.id)], [neue_datei])
    assert mit_datei.stand != vorher


def test_stand_ist_kurz_und_lesbar() -> None:
    stand = dienst.baue_manifest(Einstellungen(), [], []).stand
    assert len(stand) == 16
    int(stand, 16)


# --- Ereignisse ----------------------------------------------------------------


def ereignis(**felder: object) -> EreignisEingang:
    werte: dict[str, object] = {"nr": 1, "ms": 1000, "art": "knopf", "knopf": 1}
    werte.update(felder)
    return EreignisEingang.model_validate(werte)


def test_uhrzeit_vom_geraet_gilt() -> None:
    zeit = dt.datetime(2026, 11, 20, 8, 15, tzinfo=dt.UTC)
    e = ereignis(zeit=zeit)

    assert dienst.zeitpunkt(e, start=3, jetzt_ms=9000, empfangen=JETZT) == zeit


def test_ohne_uhrzeit_wird_aus_der_laufzeit_zurueckgerechnet() -> None:
    """Vor dem ersten NTP-Abgleich kennt der ESP nur seine Laufzeit."""
    e = ereignis(ms=4000)

    ergebnis = dienst.zeitpunkt(e, start=3, jetzt_ms=10000, empfangen=JETZT)

    assert ergebnis == JETZT - dt.timedelta(seconds=6)


def test_aus_einem_frueheren_start_ohne_uhrzeit_ist_die_zeit_unbekannt() -> None:
    """Die Laufzeit eines vergangenen Starts sagt nichts ueber heute."""
    e = ereignis(ms=4000, start=3)

    assert dienst.zeitpunkt(e, start=4, jetzt_ms=10000, empfangen=JETZT) is None


def test_nachgereichtes_aus_dem_laufenden_start_wird_zurueckgerechnet() -> None:
    e = ereignis(ms=4000, start=4)

    ergebnis = dienst.zeitpunkt(e, start=4, jetzt_ms=10000, empfangen=JETZT)

    assert ergebnis == JETZT - dt.timedelta(seconds=6)


def test_laufzeit_aus_der_zukunft_wird_nicht_geglaubt() -> None:
    e = ereignis(ms=20000)

    assert dienst.zeitpunkt(e, start=3, jetzt_ms=10000, empfangen=JETZT) is None


NAMEN = {"04A1B2C3D4E5F6": "Oma"}


@pytest.mark.parametrize(
    ("felder", "text"),
    [
        ({"art": "knopf", "knopf": 2}, "Knopf 2 gedrückt"),
        ({"art": "figur_auf", "uid": "04A1B2C3D4E5F6"}, "„Oma“ aufgelegt"),
        ({"art": "figur_ab", "uid": "04A1B2C3D4E5F6"}, "„Oma“ weggenommen"),
        ({"art": "figur_auf", "uid": "04FFFFFF"}, "Unbekannte Figur 04FFFFFF aufgelegt"),
        ({"art": "spiel", "spiel": "stimmen"}, "Spiel „Vertraute Stimmen“ gewählt"),
        ({"art": "spiel", "spiel": "weg"}, "Spiel „weg“ gewählt"),
        ({"art": "start"}, "Gerät eingeschaltet"),
        ({"art": "ruhe"}, "Still geworden – niemand hat mehr gespielt"),
        ({"art": "abgleich"}, "Neuen Stand übernommen"),
        (
            {"art": "belegung", "knopf": 3, "spiel": "stimmen", "aufnahme": "mama"},
            "Knopf 3 bei „Vertraute Stimmen“ belegt: „Mama sagt Hallo“",
        ),
        (
            {"art": "belegung", "knopf": 1, "spiel": "licht-und-klang", "aufnahme": None},
            "Knopf 1 bei „Licht und Klang“ geleert",
        ),
        (
            {"art": "plaettchen", "knopf": 3, "symbol": "kuh"},
            "Plättchen „Kuh“ auf Knopf 3 gesteckt",
        ),
        ({"art": "plaettchen", "knopf": 3, "symbol": None}, "Plättchen von Knopf 3 genommen"),
        (
            {"art": "plaettchen", "knopf": 2, "symbol": "weg"},
            "Ein gelöschtes Plättchen auf Knopf 2",
        ),
        ({"art": "frage", "knopf": 3, "symbol": "kuh"}, "Gefragt: Wo ist „Kuh“?"),
        ({"art": "frage", "knopf": 3, "symbol": None}, "Gefragt nach Knopf 3"),
        (
            {"art": "belegung", "knopf": 1, "spiel": "licht-und-klang", "aufnahme": "weg"},
            "Knopf 1 bei „Licht und Klang“ belegt: eine gelöschte Aufnahme",
        ),
    ],
)
def test_protokoll_spricht_in_saetzen(felder: dict[str, object], text: str) -> None:
    assert (
        dienst.beschreibe(
            str(felder["art"]),
            knopf=felder.get("knopf"),  # type: ignore[arg-type]
            uid=felder.get("uid"),  # type: ignore[arg-type]
            spiel=felder.get("spiel"),  # type: ignore[arg-type]
            aufnahme=felder.get("aufnahme"),  # type: ignore[arg-type]
            symbol=felder.get("symbol"),  # type: ignore[arg-type]
            figurennamen=NAMEN,
            aufnahmetitel={"mama": "Mama sagt Hallo"},
            symbolnamen={"kuh": "Kuh"},
        )
        == text
    )


def test_unbekannte_figuren_neueste_zuerst_ohne_doppelte() -> None:
    frueh, spaet = JETZT - dt.timedelta(hours=1), JETZT
    gesehen = [("04AAAAAA", frueh), ("04BBBBBB", spaet), ("04AAAAAA", frueh), ("04CCCCCC", None)]

    ergebnis = dienst.unbekannte_figuren(gesehen, bekannte={"04BBBBBB"})

    assert ergebnis == [("04AAAAAA", frueh), ("04CCCCCC", None)]


def test_unbekannte_figuren_nimmt_den_juengsten_zeitpunkt() -> None:
    frueh, spaet = JETZT - dt.timedelta(hours=1), JETZT
    gesehen = [("04AAAAAA", frueh), ("04AAAAAA", spaet)]

    assert dienst.unbekannte_figuren(gesehen, bekannte=set()) == [("04AAAAAA", spaet)]


# --- Geraete -------------------------------------------------------------------


def test_token_ist_lang_und_nur_als_hash_gespeichert() -> None:
    klartext, hashwert = dienst.neues_token()

    assert len(klartext) >= 40
    assert hashwert == dienst.token_hash(klartext)
    assert klartext not in hashwert


def test_zwei_tokens_sind_verschieden() -> None:
    assert dienst.neues_token()[0] != dienst.neues_token()[0]


@pytest.mark.parametrize(
    ("geraet", "aktuell", "erwartet"),
    [(None, "abc", None), ("abc", "abc", True), ("alt", "abc", False)],
)
def test_stand_des_geraets(geraet: str | None, aktuell: str, erwartet: bool | None) -> None:
    assert dienst.stand_aktuell(geraet, aktuell) is erwartet


@pytest.mark.parametrize(
    ("kopf", "erwartet"),
    [
        ("Bearer abc123", "abc123"),
        ("bearer   abc123 ", "abc123"),
        ("Basic abc123", None),
        ("Bearer", None),
        ("", None),
        (None, None),
    ],
)
def test_token_aus_dem_kopf(kopf: str | None, erwartet: str | None) -> None:
    assert dienst.token_aus_kopf(kopf) == erwartet


# --- Konflikte -----------------------------------------------------------------


def test_konflikt_bei_der_uid_wird_beim_namen_genannt() -> None:
    """Die Datenbank sagt, welcher Schluessel doppelt ist - der Mensch soll
    nicht raten muessen, ob es der Name oder die UID war."""
    text = 'duplicate key value violates unique constraint "kinderzimmer_figuren_uid_key"'

    assert "UID" in dienst.konfliktmeldung(text, "allgemein")
    assert "Namen" in dienst.konfliktmeldung(text.replace("uid", "name"), "allgemein")
    assert dienst.konfliktmeldung("irgendwas", "allgemein") == "allgemein"


# --- Symbole auf den Knoepfen ----------------------------------------------------


def symbol(**felder: object) -> SymbolAusgabe:
    werte: dict[str, object] = {
        "id": uuid.uuid4(),
        "name": "Kuh",
        "art": "tier",
        "farbe": None,
        "form": None,
        "menge": None,
        "klang": None,
    }
    werte.update(felder)
    return SymbolAusgabe.model_validate(werte)


def test_symbol_bestimmt_den_klang_des_knopfs() -> None:
    """Auf dem Knopf klebt die Kuh - also muht er, egal was der Knopf
    selbst als Klang hatte."""
    muh, glocke = aufnahme(art="klang"), aufnahme(art="klang")
    kuh = symbol(klang=muh.id)
    einstellungen = Einstellungen(knoepfe=[Knopf(nummer=1, klang=glocke.id, symbol=kuh.id)])

    manifest = dienst.baue_manifest(einstellungen, [], [muh, glocke], [kuh])

    assert manifest.einstellungen.knoepfe[0].klang == str(muh.id)
    assert manifest.einstellungen.knoepfe[0].symbol == "Kuh"


def test_knopf_ohne_symbol_behaelt_seinen_klang() -> None:
    glocke = aufnahme(art="klang")
    einstellungen = Einstellungen(knoepfe=[Knopf(nummer=1, klang=glocke.id)])

    knopf = dienst.baue_manifest(einstellungen, [], [glocke], []).einstellungen.knoepfe[0]

    assert knopf.klang == str(glocke.id)
    assert knopf.symbol is None


def test_umstecken_aendert_den_stand() -> None:
    """Das Geraet muss es mitbekommen, wenn die Kuh auf einen anderen Knopf
    wandert - sonst muht der falsche."""
    kuh = symbol()
    vorher = Einstellungen(knoepfe=[Knopf(nummer=1, symbol=kuh.id), Knopf(nummer=2)])
    nachher = Einstellungen(knoepfe=[Knopf(nummer=1), Knopf(nummer=2, symbol=kuh.id)])

    assert (
        dienst.baue_manifest(vorher, [], [], [kuh]).stand
        != dienst.baue_manifest(nachher, [], [], [kuh]).stand
    )


def test_ein_symbol_liegt_nur_auf_einem_knopf() -> None:
    """Ein Plaettchen gibt es einmal. Zweimal eingetragen hiesse: ein Knopf
    verspricht ein Bild, das dort gar nicht klebt."""
    kuh = uuid.uuid4()
    with pytest.raises(ValueError, match="nur auf einem Knopf"):
        Einstellungen(knoepfe=[Knopf(nummer=1, symbol=kuh), Knopf(nummer=2, symbol=kuh)])


def test_unbekanntes_symbol_wird_abgelehnt() -> None:
    with pytest.raises(dienst.SymbolUnbekannt):
        dienst.pruefe_symbole_vorhanden([uuid.uuid4(), None], set())
    bekannt = uuid.uuid4()
    dienst.pruefe_symbole_vorhanden([bekannt, None], {bekannt})


def test_symbol_auf_einem_knopf_laesst_sich_nicht_loeschen() -> None:
    kuh = symbol()
    knoepfe = [Knopf(nummer=3, symbol=kuh.id)]

    with pytest.raises(dienst.SymbolInGebrauch, match="Knopf 3"):
        dienst.pruefe_symbol_loeschbar(kuh, knoepfe)
    dienst.pruefe_symbol_loeschbar(kuh, [Knopf(nummer=3)])


def test_aufnahme_eines_symbols_bleibt() -> None:
    muh = uuid.uuid4()
    with pytest.raises(AufnahmeInGebrauch, match="Symbol „Kuh“"):
        dienst.pruefe_loeschbar(muh, [], [], [symbol(klang=muh)])


def _belegung(knoepfe: list[Knopf]) -> dict[int, uuid.UUID | None]:
    return {k.nummer: k.symbol for k in knoepfe}


def test_mischen_bewegt_jedes_symbol_auf_einen_anderen_knopf() -> None:
    """Sonst lernt das Kind die Stelle statt das Bild."""
    ids = [uuid.uuid4() for _ in range(4)]
    knoepfe = [Knopf(nummer=n + 1, symbol=ids[n]) for n in range(4)] + [
        Knopf(nummer=n) for n in (5, 6, 7, 8)
    ]
    for saat in range(50):
        gemischt = dienst.mische_symbole(knoepfe, random.Random(saat))
        vorher, nachher = _belegung(knoepfe), _belegung(gemischt)
        neu = {sid: nr for nr, sid in nachher.items() if sid is not None}
        assert sorted(neu, key=str) == sorted(ids, key=str), "kein Symbol geht verloren"
        assert all(neu[sid] != nr for nr, sid in vorher.items() if sid is not None)


def test_mischen_laesst_farbe_und_eigenen_klang_am_knopf() -> None:
    """Die Kappe ist fest pink oder blau - nur das Plaettchen wandert."""
    glocke = uuid.uuid4()
    knoepfe = [
        Knopf(nummer=1, farbe="#FF69B4", symbol=uuid.uuid4()),
        Knopf(nummer=2, farbe="#1E90FF", klang=glocke, symbol=uuid.uuid4()),
    ]

    gemischt = dienst.mische_symbole(knoepfe, random.Random(1))

    assert [(k.nummer, k.farbe, k.klang) for k in gemischt] == [
        (1, "#FF69B4", None),
        (2, "#1E90FF", glocke),
    ]


def test_mischen_ist_mal_so_mal_so() -> None:
    ids = [uuid.uuid4() for _ in range(4)]
    knoepfe = [Knopf(nummer=n + 1, symbol=ids[n]) for n in range(4)]

    ergebnisse = {
        tuple(k.symbol for k in dienst.mische_symbole(knoepfe, random.Random(s))) for s in range(30)
    }

    assert len(ergebnisse) > 1


@pytest.mark.parametrize(
    ("knoepfe", "grund"),
    [
        ([Knopf(nummer=1), Knopf(nummer=2)], "kein Knopf"),
        ([Knopf(nummer=1, symbol=uuid.uuid4())], "zwei Knöpfe"),
    ],
)
def test_mischen_braucht_etwas_zum_mischen(knoepfe: list[Knopf], grund: str) -> None:
    with pytest.raises(dienst.MischenNichtMoeglich, match=grund):
        dienst.mische_symbole(knoepfe, random.Random(0))


# --- Belegung je Spiel -----------------------------------------------------------


def test_knopf_hat_beim_spiel_stimmen_seine_stimme() -> None:
    """Dieselben Knoepfe, anderes Spiel: bei Licht und Klang die Glocke, bei
    Vertraute Stimmen Mama."""
    glocke, mama = aufnahme(art="klang"), aufnahme()
    einstellungen = Einstellungen(knoepfe=[Knopf(nummer=1, klang=glocke.id, stimme=mama.id)])

    knopf = dienst.baue_manifest(einstellungen, [], [glocke, mama]).einstellungen.knoepfe[0]

    assert (knopf.klang, knopf.stimme) == (str(glocke.id), str(mama.id))


def belegung(spiel: str, knopf: int, auf: uuid.UUID | None) -> dienst.Belegung:
    return dienst.Belegung(spiel=spiel, knopf=knopf, aufnahme=auf)


def test_belegung_vom_pult_landet_am_richtigen_spiel() -> None:
    glocke, mama, papa = aufnahme(art="klang"), aufnahme(), aufnahme()
    vorher = Einstellungen(knoepfe=[Knopf(nummer=1, klang=glocke.id, stimme=mama.id)])

    nachher = dienst.belege(
        vorher,
        [belegung("stimmen", 1, papa.id), belegung("licht-und-klang", 1, None)],
        vorhanden={glocke.id, mama.id, papa.id},
    )

    assert (nachher.knoepfe[0].klang, nachher.knoepfe[0].stimme) == (None, papa.id)
    assert vorher.knoepfe[0].stimme == mama.id


def test_die_spaetere_belegung_gewinnt() -> None:
    mama, papa = aufnahme(), aufnahme()

    nachher = dienst.belege(
        Einstellungen(knoepfe=[Knopf(nummer=2)]),
        [belegung("stimmen", 2, mama.id), belegung("stimmen", 2, papa.id)],
        vorhanden={mama.id, papa.id},
    )

    assert nachher.knoepfe[0].stimme == papa.id


@pytest.mark.parametrize(
    ("spiel", "knopf", "bekannt"),
    [
        ("kuckuck", 1, True),  # kein Knopfspiel
        ("stimmen", 5, True),  # diesen Knopf gibt es nicht
        ("stimmen", 1, False),  # die Aufnahme ist inzwischen geloescht
    ],
)
def test_unpassende_belegung_aendert_nichts(spiel: str, knopf: int, bekannt: bool) -> None:
    """Das Geraet meldet nachgereicht, was vor Stunden am Pult geschah. Was
    inzwischen nicht mehr passt, faellt still weg - ein Fehler hielte die
    ganze Sendung auf."""
    mama = aufnahme()
    vorher = Einstellungen(knoepfe=[Knopf(nummer=1)])

    nachher = dienst.belege(
        vorher, [belegung(spiel, knopf, mama.id)], vorhanden={mama.id} if bekannt else set()
    )

    assert nachher == vorher


def test_ein_symbol_haelt_den_klang_fest() -> None:
    """Klebt die Kuh auf dem Knopf, muht er bei Licht und Klang. Das aendert
    nur, wer das Plaettchen umsteckt - nicht das Pult."""
    kuh, glocke = uuid.uuid4(), aufnahme(art="klang")
    vorher = Einstellungen(knoepfe=[Knopf(nummer=1, symbol=kuh)])

    nachher = dienst.belege(
        vorher, [belegung("licht-und-klang", 1, glocke.id)], vorhanden={glocke.id}
    )

    assert nachher == vorher


# --- Plaettchen umstecken und Hoer und finde ------------------------------------


def umstecken(knopf: int, sym: uuid.UUID | None) -> dienst.Umstecken:
    return dienst.Umstecken(knopf=knopf, symbol=sym)


def test_manifest_kennt_plaettchen_eigenen_klang_und_lob() -> None:
    """Steckt die Familie am Pult ein Plaettchen um, muss die Box den Klang
    selbst wechseln koennen: dafuer braucht sie die Plaettchen mit ihrem
    Klang und den eigenen Klang jedes Knopfs."""
    muh, glocke, lob = aufnahme(art="klang"), aufnahme(art="klang"), aufnahme()
    kuh = symbol(klang=muh.id)
    einstellungen = Einstellungen(
        knoepfe=[Knopf(nummer=1, klang=glocke.id, symbol=kuh.id)], lob=lob.id
    )

    manifest = dienst.baue_manifest(einstellungen, [], [muh, glocke, lob], [kuh])

    k = manifest.einstellungen.knoepfe[0]
    assert (k.klang, k.eigener_klang, k.plaettchen) == (str(muh.id), str(glocke.id), str(kuh.id))
    assert manifest.einstellungen.lob == str(lob.id)
    assert [(p.id, p.name, p.klang) for p in manifest.symbole] == [
        (str(kuh.id), "Kuh", str(muh.id))
    ]


def test_plaettchen_vom_pult_wird_umgesteckt() -> None:
    kuh = uuid.uuid4()
    vorher = Einstellungen(knoepfe=[Knopf(nummer=1, symbol=kuh), Knopf(nummer=2)])

    nachher = dienst.stecke(vorher, [umstecken(2, kuh)], vorhanden={kuh})

    # Ein Plaettchen gibt es nur einmal: auf Knopf 2 heisst weg von Knopf 1.
    assert [k.symbol for k in nachher.knoepfe] == [None, kuh]


def test_plaettchen_abnehmen() -> None:
    kuh = uuid.uuid4()
    vorher = Einstellungen(knoepfe=[Knopf(nummer=1, symbol=kuh)])

    nachher = dienst.stecke(vorher, [umstecken(1, None)], vorhanden={kuh})

    assert nachher.knoepfe[0].symbol is None


@pytest.mark.parametrize(
    "aenderung",
    [umstecken(5, None), umstecken(1, uuid.UUID(int=7))],
    ids=["knopf-fehlt", "plaettchen-geloescht"],
)
def test_unpassendes_umstecken_aendert_nichts(aenderung: dienst.Umstecken) -> None:
    vorher = Einstellungen(knoepfe=[Knopf(nummer=1)])

    assert dienst.stecke(vorher, [aenderung], vorhanden=set()) == vorher


def test_stimme_und_lob_halten_ihre_aufnahme_fest() -> None:
    """Geloescht fehlte sie der Box: Knopf 2 waere bei Vertraute Stimmen
    stumm, und das Lob nach dem Finden bliebe aus."""
    mama, lob = uuid.uuid4(), uuid.uuid4()
    knoepfe = [Knopf(nummer=2, stimme=mama)]

    assert dienst.verwendungen(mama, [], knoepfe) == ["Knopf 2 bei „Vertraute Stimmen“"]
    assert dienst.verwendungen(lob, [], knoepfe, lob=lob) == ["dem Lob bei „Hör und finde“"]
