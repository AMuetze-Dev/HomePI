"""Die Regeln der Gute-Nacht-Geschichten: Alter, Auftrag, Pruefung, Ablauf."""

from __future__ import annotations

import datetime as dt

import pytest

from homepi_kinderzimmer.geschichten import dienst
from homepi_kinderzimmer.geschichten.dienst import Schritt, Stand
from homepi_kinderzimmer.geschichten.schemas import Gutachten, Urteil

HEUTE = dt.date(2026, 12, 15)


def gutachten(**abweichend: Urteil) -> Gutachten:
    gut = Urteil(ok=True, anmerkung="")
    felder = dict.fromkeys(
        ("alter", "sprache", "geborgenheit", "fakten", "wert", "ausklang"), gut
    ) | dict(abweichend)
    return Gutachten(**felder, aenderungen=[], fazit="Schön.")  # type: ignore[arg-type]


def auftrag(**rest: object) -> dienst.Auftrag:
    werte: dict[str, object] = {
        "thema": "Delfine",
        "art": "fachwissen",
        "laenge_min": 3,
        "alter_monate": 30,
    }
    return dienst.Auftrag(**(werte | rest))  # type: ignore[arg-type]


# --- Alter ---------------------------------------------------------------------


@pytest.mark.parametrize(
    ("geburt", "monate"),
    [
        (dt.date(2026, 6, 15), 6),
        (dt.date(2026, 6, 16), 5),
        (dt.date(2024, 12, 15), 24),
        (dt.date(2026, 12, 15), 0),
    ],
)
def test_das_alter_zaehlt_vollendete_monate(geburt: dt.date, monate: int) -> None:
    assert dienst.alter_in_monaten(geburt, HEUTE) == monate


def test_ein_geburtsdatum_in_der_zukunft_wird_abgelehnt() -> None:
    with pytest.raises(dienst.GeburtsdatumUngueltig):
        dienst.pruefe_geburtsdatum(HEUTE + dt.timedelta(days=1), HEUTE)


def test_jede_altersstufe_schliesst_an_die_vorige_an() -> None:
    assert dienst.STUFEN[0].ab_monat == 0
    grenzen = [s.ab_monat for s in dienst.STUFEN]
    assert grenzen == sorted(set(grenzen))


def test_mit_sechs_monaten_gilt_die_erste_stufe_und_ein_kurzer_text() -> None:
    stufe = dienst.stufe_fuer(6)
    assert stufe is dienst.STUFEN[0]
    assert stufe.laenge_min <= 2


def test_das_alter_steht_lesbar_da() -> None:
    assert dienst.alter_in_worten(1) == "1 Monat"
    assert dienst.alter_in_worten(6) == "6 Monate"
    assert dienst.alter_in_worten(24) == "2 Jahre"
    assert dienst.alter_in_worten(31) == "2 Jahre und 7 Monate"


# --- Auftraege an die KIs --------------------------------------------------------


def test_der_auftrag_nennt_thema_alter_und_wortzahl() -> None:
    text = dienst.schreibauftrag(auftrag())
    assert "Delfine" in text
    assert "2 Jahre und 6 Monate" in text
    assert str(dienst.zielwoerter(3)) in text
    assert dienst.stufe_fuer(30).sprache in text


def test_fachwissen_verbietet_erfundenes_und_fantasie_nicht() -> None:
    sach = dienst.schreibauftrag(auftrag(art="fachwissen"))
    fantasie = dienst.schreibauftrag(auftrag(art="fantasie"))
    assert dienst.ARTEN["fachwissen"].anweisung in sach
    assert dienst.ARTEN["fachwissen"].anweisung not in fantasie


def test_das_gegenlesen_bekommt_text_alter_und_tatsachen() -> None:
    text = dienst.pruefauftrag(auftrag(), "Titel", "Delfine atmen Luft.", ["Delfine atmen Luft"])
    assert "Delfine atmen Luft." in text
    assert "2 Jahre und 6 Monate" in text


def test_die_ueberarbeitung_nennt_nur_die_offenen_punkte() -> None:
    bericht = dienst.baue_bericht(
        gutachten(geborgenheit=Urteil(ok=False, anmerkung="Der Hai macht Angst.")),
        text="wort " * dienst.zielwoerter(3),
        laenge_min=3,
        pruefer="x",
        zeit=dt.datetime(2026, 12, 15, tzinfo=dt.UTC),
    )
    text = dienst.ueberarbeitungsauftrag(auftrag(), "Titel", "Alter Text", bericht)
    assert "Der Hai macht Angst." in text
    assert "Alter Text" in text


def test_woertliche_rede_bekommt_deutsche_anfuehrungszeichen() -> None:
    """Die KI schreibt »so«: Ein gerades Zeichen beendete ihr den ganzen Text."""
    assert dienst.saeubere("»Psst«, sagt sie.  \n\n\n\nStille. ") == "„Psst“, sagt sie.\n\nStille."


def test_beide_kis_wissen_wie_sie_zitieren_sollen() -> None:
    assert "»" in dienst.SCHREIBROLLE
    assert "»" in dienst.PRUEFROLLE


# --- In Copilot schreiben lassen ------------------------------------------------------


def test_der_auftrag_zum_mitnehmen_ist_vollstaendig() -> None:
    auftrag = dienst.Auftrag("Delfine", "fantasie", 3, 6)
    text = dienst.kopierauftrag(auftrag)
    assert "Delfine" in text
    assert "6 Monate" in text
    assert "Keine Moral" in text
    # Die Felder kennt nur die Schnittstelle, ein Chat schriebe sie dazu.
    assert "tatsachen" not in text


@pytest.mark.parametrize(
    ("eingefuegt", "titel", "text"),
    [
        ("**Der Mond**\r\n\r\nEs war Abend.\r\n\r\nGut.", "Der Mond", "Es war Abend.\n\nGut."),
        ("# Titel: Der Mond\n\n---\n\nEs war Abend.", "Der Mond", "Es war Abend."),
        ("„Der Mond“\n\nEs war Abend.", "Der Mond", "Es war Abend."),
        ("Es war Abend.\n\nAlles schlief.", None, "Es war Abend.\n\nAlles schlief."),
        ("Es war Abend.", None, "Es war Abend."),
    ],
)
def test_titel_und_text_werden_getrennt(eingefuegt: str, titel: str | None, text: str) -> None:
    assert dienst.lies_eingefuegtes(eingefuegt) == (titel, text)


# --- Pruefbericht ----------------------------------------------------------------


def bericht(g: Gutachten, text: str) -> object:
    return dienst.baue_bericht(
        g, text=text, laenge_min=3, pruefer="x", zeit=dt.datetime(2026, 12, 15, tzinfo=dt.UTC)
    )


def test_bestanden_ist_nur_wenn_jeder_punkt_stimmt() -> None:
    passend = "wort " * dienst.zielwoerter(3)
    assert bericht(gutachten(), passend).bestanden  # type: ignore[attr-defined]
    schlecht = gutachten(fakten=Urteil(ok=False, anmerkung="Delfine sind keine Fische."))
    assert not bericht(schlecht, passend).bestanden  # type: ignore[attr-defined]


def test_offene_aenderungen_heissen_nicht_bestanden() -> None:
    """Manchmal nennt die KI einen Punkt in Ordnung und verlangt trotzdem eine
    Korrektur. Dann zaehlt die Korrektur."""
    passend = "wort " * dienst.zielwoerter(3)
    g = gutachten().model_copy(update={"aenderungen": ["Der Mond umkreist die Erde."]})
    assert not bericht(g, passend).bestanden  # type: ignore[attr-defined]


def test_die_laenge_zaehlt_der_code_und_nicht_die_ki() -> None:
    zu_kurz = bericht(gutachten(), "Nur vier kurze Wörter.")
    laenge = next(k for k in zu_kurz.kriterien if k.id == "laenge")  # type: ignore[attr-defined]
    assert not laenge.ok
    assert "4 Wörter" in laenge.anmerkung


# --- Ablauf ------------------------------------------------------------------------


def stand(**rest: object) -> Stand:
    werte: dict[str, object] = {
        "hat_text": True,
        "geprueft": True,
        "bestanden": True,
        "ueberarbeitungen": 0,
        "von_hand": False,
        "freigegeben": False,
        "hat_audio": False,
    }
    return Stand(**(werte | rest))  # type: ignore[arg-type]


@pytest.mark.parametrize(
    ("lage", "schritt"),
    [
        (stand(hat_text=False, geprueft=False, bestanden=False), Schritt.SCHREIBEN),
        (stand(geprueft=False, bestanden=False), Schritt.PRUEFEN),
        (stand(bestanden=False), Schritt.UEBERARBEITEN),
        (stand(bestanden=False, ueberarbeitungen=2), None),
        (stand(), None),
        (stand(freigegeben=True), Schritt.VERTONEN),
        (stand(freigegeben=True, hat_audio=True), None),
    ],
)
def test_der_naechste_schritt_folgt_aus_dem_stand(lage: Stand, schritt: Schritt | None) -> None:
    assert dienst.naechster_schritt(lage) is schritt


def test_euren_eigenen_text_schreibt_die_ki_nicht_um() -> None:
    assert dienst.naechster_schritt(stand(bestanden=False, von_hand=True)) is None


def test_vertont_wird_nur_nach_freigabe() -> None:
    """Ungelesenes kommt nie ans Kind."""
    for lage in (stand(), stand(bestanden=False), stand(von_hand=True, geprueft=False)):
        assert dienst.naechster_schritt(lage) is not Schritt.VERTONEN


def test_ohne_gegenlesen_gibt_es_keine_freigabe() -> None:
    with pytest.raises(dienst.NichtFreigebbar, match="gegengelesen"):
        dienst.pruefe_freigabe(hat_text=True, berichte=0)
    dienst.pruefe_freigabe(hat_text=True, berichte=1)


# --- Warteschlange --------------------------------------------------------------------


@pytest.mark.parametrize("zustand", ["wartet", *Schritt])
def test_was_in_der_schlange_steht_fasst_niemand_an(zustand: str) -> None:
    with pytest.raises(dienst.LaeuftSchon):
        dienst.pruefe_ruhend(zustand)


@pytest.mark.parametrize("zustand", ["entwurf", "fertig", "gescheitert"])
def test_was_ruht_darf_man_aendern(zustand: str) -> None:
    dienst.pruefe_ruhend(zustand)


# --- Vertonen ------------------------------------------------------------------------


def test_zwischen_titel_und_absaetzen_wird_pause_gemacht() -> None:
    assert dienst.sprechstuecke("Der Mond", "Es war Abend.\n\nAlles\nschlief.") == [
        "Der Mond. <long pause> Es war Abend. <long pause> Alles schlief."
    ]


def test_eine_lange_geschichte_wird_an_absaetzen_geteilt() -> None:
    absatz = "Der kleine Delfin schwimmt übers Meer. " * 25
    stuecke = dienst.sprechstuecke("Titel", "\n\n".join([absatz] * 10))
    assert 2 < len(stuecke) < 5
    assert all(len(s) <= dienst.HOECHSTENS_ZEICHEN and s.endswith(".") for s in stuecke)


def test_ein_absatz_ohne_ende_wird_an_woertern_geteilt() -> None:
    stuecke = dienst.sprechstuecke("Titel", "wort " * 2000)
    assert all(len(s) <= dienst.HOECHSTENS_ZEICHEN for s in stuecke)
    assert " ".join(stuecke).split().count("wort") == 2000


def test_regieanweisungen_im_text_fallen_weg() -> None:
    (stueck,) = dienst.sprechstuecke("*Mond*", "Er rief <laugh> # laut.")
    assert stueck == "Mond. <long pause> Er rief laugh laut."


def test_wer_sich_verhaspelt_faellt_auf() -> None:
    """Sprachmodelle wiederholen sich manchmal endlos oder brechen ab."""
    satz = "Der kleine Delfin schwimmt übers Meer und freut sich auf den Abend."
    assert dienst.klingt_vollstaendig(satz, 5.0)
    assert not dienst.klingt_vollstaendig(satz, 0.8)
    assert not dienst.klingt_vollstaendig(satz, 38.0)
    assert dienst.klingt_vollstaendig("Psst.", 1.4)


# --- Ausliefern in Teilen ----------------------------------------------------------------


@pytest.mark.parametrize(
    ("kopf", "erwartet"),
    [
        (None, None),
        ("bytes=0-1", (0, 1)),
        ("bytes=10-", (10, 99)),
        ("bytes=-5", (95, 99)),
        ("bytes=0-500", (0, 99)),
        ("bytes=0-1,4-5", None),
        ("quatsch", None),
    ],
)
def test_ein_teilabruf(kopf: str | None, erwartet: tuple[int, int] | None) -> None:
    """Safari auf dem iPhone spielt Ton nur ab, wenn er ihn in Teilen holen darf."""
    assert dienst.teilbereich(kopf, 100) == erwartet


def test_ein_teilabruf_hinter_dem_ende_geht_nicht() -> None:
    with pytest.raises(dienst.BereichUngueltig):
        dienst.teilbereich("bytes=100-", 100)
