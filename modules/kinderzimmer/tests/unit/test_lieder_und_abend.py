"""Lange Klaenge (Lieder) und die Gute-Nacht-Geschichte fuer heute Abend.

Rein: keine Datenbank, Millisekunden.
"""

from __future__ import annotations

import datetime as dt
import uuid

import pytest

from homepi_kinderzimmer import dienst
from homepi_kinderzimmer.dienst import AbendNichtMoeglich, AufnahmeUngueltig
from homepi_kinderzimmer.schemas import AufnahmeAusgabe, Einstellungen, FigurAusgabe

JETZT = dt.datetime(2026, 12, 17, 18, 30, tzinfo=dt.UTC)


def aufnahme(**felder: object) -> AufnahmeAusgabe:
    werte: dict[str, object] = {
        "id": uuid.uuid4(),
        "titel": "Zähneputzlied",
        "art": "lied",
        "dauer_ms": 180_000,
        "bytes": 1_440_000,
        "sha256": "b" * 64,
        "angelegt": JETZT,
    }
    werte.update(felder)
    return AufnahmeAusgabe.model_validate(werte)


def abend(**felder: object) -> dienst.AbendDatei:
    werte: dict[str, object] = {
        "id": str(uuid.uuid4()),
        "sha256": "c" * 64,
        "bytes": 4_000_000,
        "dauer_ms": 480_000,
        "titel": "Der kleine Delfin",
    }
    werte.update(felder)
    return dienst.AbendDatei(**werte)  # type: ignore[arg-type]


def figur(**felder: object) -> FigurAusgabe:
    werte: dict[str, object] = {
        "id": uuid.uuid4(),
        "uid": "04A1B2C3",
        "name": "Zahnbürste",
        "art": "ritual",
        "farbe": None,
        "form": None,
        "menge": None,
        "stimme": None,
        "klang": None,
    }
    werte.update(felder)
    return FigurAusgabe.model_validate(werte)


# --- Lieder ---------------------------------------------------------------------


def test_ein_lied_liegt_als_mp3_im_manifest_kurze_klaenge_als_wav() -> None:
    lied = aufnahme()
    klang = aufnahme(art="klang", titel="Muh", dauer_ms=1200, bytes=53_000)

    manifest = dienst.baue_manifest(Einstellungen(), [], [lied, klang])

    typen = {d.titel: (d.art, d.typ) for d in manifest.dateien}
    assert typen == {"Zähneputzlied": ("lied", "mp3"), "Muh": ("klang", "wav")}


def test_ein_lied_wird_vermessen() -> None:
    drei_minuten = 180 * dienst.LIEDRATE * 2

    info = dienst.vermesse_lied(b"\xff\xf3mp3", pcm_bytes=drei_minuten)

    assert (info.dauer_ms, info.bytes) == (180_000, 5)
    assert len(info.sha256) == 64


def test_ein_zu_langes_lied_wird_abgelehnt() -> None:
    elf_minuten = 11 * 60 * dienst.LIEDRATE * 2

    with pytest.raises(AufnahmeUngueltig, match="höchstens 10 Minuten"):
        dienst.vermesse_lied(b"\xff\xf3", pcm_bytes=elf_minuten)


@pytest.mark.parametrize(
    ("alt", "neu", "geht"),
    [
        ("stimme", "klang", True),
        ("klang", "stimme", True),
        ("lied", "lied", True),
        ("lied", "klang", False),
        ("stimme", "lied", False),
    ],
)
def test_ein_lied_bleibt_ein_lied(alt: str, neu: str, geht: bool) -> None:
    """Ein Lied liegt als MP3 vor, Stimmen und Klaenge als WAV: Die Art
    umzuschreiben aenderte nicht das Format."""
    if geht:
        dienst.pruefe_artwechsel(alt, neu)
    else:
        with pytest.raises(AufnahmeUngueltig, match="Lied"):
            dienst.pruefe_artwechsel(alt, neu)


def test_ein_lied_an_einer_figur_haelt_die_aufnahme_fest() -> None:
    lied = aufnahme()
    zahnbuerste = figur(klang=lied.id)

    with pytest.raises(dienst.AufnahmeInGebrauch, match="Zahnbürste"):
        dienst.pruefe_loeschbar(lied.id, [zahnbuerste], [])


# --- Abendgeschichte ------------------------------------------------------------


def test_die_abendgeschichte_steht_im_manifest() -> None:
    heute = abend()

    manifest = dienst.baue_manifest(Einstellungen(), [], [], abend=heute)

    assert manifest.abend == heute.id
    (datei,) = manifest.dateien
    assert (datei.id, datei.typ, datei.art, datei.titel) == (
        heute.id,
        "mp3",
        "geschichte",
        "Der kleine Delfin",
    )
    assert (datei.sha256, datei.bytes, datei.dauer_ms) == ("c" * 64, 4_000_000, 480_000)


def test_ohne_auswahl_gibt_es_keine_abendgeschichte() -> None:
    manifest = dienst.baue_manifest(Einstellungen(), [], [])

    assert manifest.abend is None
    assert manifest.dateien == []


def test_eine_andere_abendgeschichte_aendert_den_stand() -> None:
    ohne = dienst.baue_manifest(Einstellungen(), [], [])
    delfin = dienst.baue_manifest(Einstellungen(), [], [], abend=abend(id="a"))
    mond = dienst.baue_manifest(Einstellungen(), [], [], abend=abend(id="b"))

    assert len({ohne.stand, delfin.stand, mond.stand}) == 3


def test_eine_neu_vertonte_abendgeschichte_aendert_den_stand() -> None:
    """Gleiche Geschichte, anderer Ton: Das Geraet muss ihn neu holen."""
    vorher = dienst.baue_manifest(Einstellungen(), [], [], abend=abend(id="a", sha256="1" * 64))
    nachher = dienst.baue_manifest(Einstellungen(), [], [], abend=abend(id="a", sha256="2" * 64))

    assert vorher.stand != nachher.stand


@pytest.mark.parametrize(
    ("felder", "grund"),
    [
        ({"hat_ton": False, "lesung_passt": None}, "noch nicht vertont"),
        ({"hat_ton": True, "lesung_passt": False}, "anderen Geschichte"),
        ({"hat_ton": False, "lesung_passt": False}, "anderen Geschichte"),
    ],
)
def test_nur_was_sich_anhoeren_laesst_wird_abendgeschichte(
    felder: dict[str, bool | None], grund: str
) -> None:
    with pytest.raises(AbendNichtMoeglich, match=grund):
        dienst.pruefe_abendwahl(**felder)  # type: ignore[arg-type]


@pytest.mark.parametrize(
    "felder",
    [
        {"hat_ton": True, "lesung_passt": None},
        {"hat_ton": False, "lesung_passt": True},
        {"hat_ton": True, "lesung_passt": True},
    ],
)
def test_vertont_oder_selbst_vorgelesen_geht(felder: dict[str, bool | None]) -> None:
    dienst.pruefe_abendwahl(**felder)  # type: ignore[arg-type]


# --- Abgleich ohne Download -----------------------------------------------------


@pytest.mark.parametrize(
    ("kopf", "erwartet"),
    [
        (None, False),
        ("", False),
        ('"9f2c4a1b0e7d3c55"', True),
        ("9f2c4a1b0e7d3c55", True),
        ('W/"9f2c4a1b0e7d3c55"', True),
        ('"aaaa", "9f2c4a1b0e7d3c55"', True),
        ('"0000000000000000"', False),
        ("*", False),
    ],
)
def test_ein_geraet_mit_aktuellem_stand_bekommt_kein_manifest(
    kopf: str | None, erwartet: bool
) -> None:
    """Das Geraet fragt jede Minute nach. Meist hat sich nichts geaendert,
    und dann reicht ein 304 statt des ganzen Manifests."""
    assert dienst.stand_unveraendert(kopf, "9f2c4a1b0e7d3c55") is erwartet


# --- Rituale sind kein Spiel zum Auswählen -------------------------------------


def test_rituale_sind_kein_startspiel() -> None:
    # Rituale laufen in jedem Spiel mit; am Pult stehen sie nicht zur Wahl.
    # Als Startspiel hätte die Box nach dem Einschalten nichts zu tun.
    with pytest.raises(dienst.SpielNichtVerfuegbar, match="läuft in jedem Spiel mit"):
        dienst.pruefe_spielauswahl(
            Einstellungen(spiele_aktiv=["rituale", "stimmen"], startspiel="rituale")
        )


def test_rituale_allein_reichen_nicht() -> None:
    with pytest.raises(dienst.SpielNichtVerfuegbar, match="läuft in jedem Spiel mit"):
        dienst.pruefe_spielauswahl(Einstellungen(spiele_aktiv=["rituale"], startspiel="rituale"))
