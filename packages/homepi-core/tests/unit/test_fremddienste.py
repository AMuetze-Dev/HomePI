"""Was ein Artefakt anmelden darf, und was ein Verwalter eintragen darf."""

from __future__ import annotations

from collections.abc import Mapping

import pytest
from cryptography.fernet import Fernet
from fastapi import APIRouter

from homepi_core import Einstellwert, Fremddienst, Modul
from homepi_core.fremddienste import dienst, verschluesselung
from homepi_core.fremddienste.dienst import Gespeichert, Quelle, WertUngueltig
from homepi_core.fremddienste.verschluesselung import SchluesselFehlt

URL = Einstellwert("HAUS_URL", "Adresse", geheim=False, adresse=True)
TOKEN = Einstellwert("HAUS_TOKEN", "Token")
LISTE = Einstellwert("HAUS_LISTE", "Liste", geheim=False)


async def pruefen(_werte: Mapping[str, str]) -> str:
    return "Geht."


HAUS = Fremddienst("ha", "Home Assistant", (URL, TOKEN, LISTE), pruefen)
BISHER = {"HAUS_URL": "http://ha:8123", "HAUS_TOKEN": "t" * 20, "HAUS_LISTE": "todo.x"}


# --- Anmelden ----------------------------------------------------------------


def modul(dienste: tuple[Fremddienst, ...], kennung: str = "haus") -> Modul:
    return Modul(id=kennung, titel="Haus", router=APIRouter(), fremddienste=dienste)


def test_ein_artefakt_meldet_seine_dienste_an() -> None:
    assert modul((HAUS,)).fremddienste == (HAUS,)


def test_ein_artefakt_meldet_nur_eigene_variablen_an() -> None:
    """Sonst machte ein Tippfehler DATABASE_URL in der Oberflaeche aenderbar."""
    fremd = Fremddienst("db", "Datenbank", (Einstellwert("DATABASE_URL", "Adresse"),), pruefen)
    with pytest.raises(ValueError, match="HAUS_"):
        modul((fremd,))


def test_ein_hauptschluessel_laesst_sich_nicht_anmelden() -> None:
    """Mit ihm sind die Werte verschluesselt - er kann nicht bei ihnen liegen."""
    haupt = Fremddienst("x", "X", (Einstellwert("STAFFELPILOT_SCHLUESSEL", "Schlüssel"),), pruefen)
    with pytest.raises(ValueError, match="Hauptschlüssel"):
        modul((haupt,), "staffelpilot")


def test_doppelte_kennungen_fallen_auf() -> None:
    with pytest.raises(ValueError, match="doppelt"):
        modul((HAUS, HAUS))


@pytest.mark.parametrize(
    "bauen",
    [
        lambda: Fremddienst("Gross", "X", (TOKEN,), pruefen),
        lambda: Fremddienst("leer", "X", (), pruefen),
        lambda: Fremddienst("doppelt", "X", (TOKEN, TOKEN), pruefen),
        lambda: Einstellwert("klein", "X"),
    ],
)
def test_unsinnige_anmeldungen_scheitern_beim_start(bauen) -> None:
    with pytest.raises(ValueError):
        bauen()


# --- Eintragen ---------------------------------------------------------------


def test_leerraum_vom_kopieren_stoert_nicht() -> None:
    assert dienst.pruefe_aenderung(HAUS, {"HAUS_TOKEN": "  neu-neu \n"}, BISHER) == {
        "HAUS_TOKEN": "neu-neu"
    }


@pytest.mark.parametrize("eingabe", ["zwei teile", "mit\nUmbruch", "schlüssel", "   "])
def test_was_kein_schluessel_sein_kann_wird_abgelehnt(eingabe: str) -> None:
    """Es landet in einer Kopfzeile: Ein Umlaut scheiterte dort unverstaendlich."""
    with pytest.raises(WertUngueltig) as fehler:
        dienst.pruefe_aenderung(HAUS, {"HAUS_TOKEN": eingabe}, BISHER)
    assert "Token" in str(fehler.value)
    if eingabe.strip():
        assert eingabe not in str(fehler.value)


def test_offene_werte_duerfen_umlaute_haben() -> None:
    assert dienst.pruefe_aenderung(HAUS, {"HAUS_LISTE": "todo.küche"}, BISHER)


@pytest.mark.parametrize("eingabe", ["ha:8123", "ftp://ha", "http://", "file:///etc/passwd"])
def test_eine_adresse_beginnt_mit_http(eingabe: str) -> None:
    with pytest.raises(WertUngueltig, match="http"):
        dienst.pruefe_aenderung(HAUS, {"HAUS_URL": eingabe, "HAUS_TOKEN": "neu"}, BISHER)


def test_unbekannte_namen_werden_abgelehnt() -> None:
    with pytest.raises(WertUngueltig, match="DATABASE_URL"):
        dienst.pruefe_aenderung(HAUS, {"DATABASE_URL": "x"}, BISHER)


def test_ohne_aenderung_wird_nichts_gespeichert() -> None:
    with pytest.raises(WertUngueltig, match="nichts"):
        dienst.pruefe_aenderung(HAUS, {}, BISHER)


def test_eine_neue_adresse_verlangt_das_token_neu() -> None:
    """Sonst schickte das Gateway das gespeicherte Token an jede Adresse, die
    jemand eintraegt - und der verborgene Wert waere lesbar."""
    with pytest.raises(WertUngueltig, match="Token"):
        dienst.pruefe_aenderung(HAUS, {"HAUS_URL": "http://boese"}, BISHER)
    assert dienst.pruefe_aenderung(
        HAUS, {"HAUS_URL": "http://neu", "HAUS_TOKEN": "auch-neu"}, BISHER
    )


def test_das_token_zu_entfernen_zaehlt_nicht_als_neu_eingeben() -> None:
    """Danach gaelte wieder das aus der .env - und ginge an die neue Adresse."""
    with pytest.raises(WertUngueltig, match="Token"):
        dienst.pruefe_aenderung(HAUS, {"HAUS_URL": "http://boese", "HAUS_TOKEN": None}, BISHER)


def test_dieselbe_adresse_und_die_erste_sind_frei() -> None:
    assert dienst.pruefe_aenderung(HAUS, {"HAUS_URL": "http://ha:8123"}, BISHER)
    assert dienst.pruefe_aenderung(HAUS, {"HAUS_URL": "http://ha"}, {})


def test_none_heisst_entfernen() -> None:
    assert dienst.pruefe_aenderung(HAUS, {"HAUS_TOKEN": None}, BISHER) == {"HAUS_TOKEN": None}


# --- Was gilt, und was man davon sieht -----------------------------------------


def test_die_oberflaeche_geht_vor() -> None:
    stand = dienst.stand(TOKEN, Gespeichert("aus-der-oberflaeche-1234"), "aus-der-env-5678")
    assert (stand.wert, stand.quelle) == ("aus-der-oberflaeche-1234", Quelle.OBERFLAECHE)


def test_sonst_gilt_die_umgebung() -> None:
    assert dienst.stand(TOKEN, None, " env ").wert == "env"
    assert dienst.stand(TOKEN, None, " env ").quelle is Quelle.UMGEBUNG
    assert dienst.stand(TOKEN, None, " ").quelle is Quelle.FEHLT


def test_ein_unlesbarer_wert_faellt_nicht_still_auf_die_env_zurueck() -> None:
    stand = dienst.stand(TOKEN, Gespeichert(None), "alter-wert")
    assert (stand.wert, stand.quelle) == ("", Quelle.UNLESBAR)


def test_von_einem_geheimnis_sieht_man_nur_das_ende() -> None:
    assert dienst.stand(TOKEN, None, "sk-abcdefghijkl-9876").anzeige == "…9876"
    # Von einem kurzen waeren vier Zeichen zu viel.
    assert dienst.stand(TOKEN, None, "kurz1234").anzeige == ""
    assert dienst.stand(URL, None, "http://ha").anzeige == "http://ha"


def test_der_stand_verraet_sein_geheimnis_nicht_im_protokoll() -> None:
    assert "geheim" not in repr(dienst.stand(TOKEN, Gespeichert("geheimgeheimgeheim"), ""))
    assert "geheim" not in repr(Gespeichert("geheimgeheimgeheim"))


# --- Verschluesseln ------------------------------------------------------------


def test_hin_und_zurueck() -> None:
    umgebung = {"HOMEPI_SCHLUESSEL": Fernet.generate_key().decode()}
    token = verschluesselung.verschluessle("geheim", umgebung)
    assert "geheim" not in token
    assert verschluesselung.entschluessle(token, umgebung) == "geheim"


def test_der_schluessel_des_staffelpilot_tut_es_auch() -> None:
    umgebung = {"STAFFELPILOT_SCHLUESSEL": Fernet.generate_key().decode()}
    token = verschluesselung.verschluessle("geheim", umgebung)
    # Kommt spaeter ein eigener dazu, bleibt das Alte lesbar.
    umgebung["HOMEPI_SCHLUESSEL"] = Fernet.generate_key().decode()
    assert verschluesselung.entschluessle(token, umgebung) == "geheim"


def test_mit_fremdem_schluessel_kommt_none() -> None:
    token = verschluesselung.verschluessle(
        "geheim", {"HOMEPI_SCHLUESSEL": Fernet.generate_key().decode()}
    )
    fremd = {"HOMEPI_SCHLUESSEL": Fernet.generate_key().decode()}
    assert verschluesselung.entschluessle(token, fremd) is None
    assert verschluesselung.entschluessle(token, {}) is None


@pytest.mark.parametrize("umgebung", [{}, {"HOMEPI_SCHLUESSEL": "kein-fernet"}])
def test_ohne_brauchbaren_schluessel_wird_nichts_abgelegt(umgebung: dict[str, str]) -> None:
    with pytest.raises(SchluesselFehlt, match="HOMEPI_SCHLUESSEL"):
        verschluesselung.verschluessle("geheim", umgebung)
    assert "HOMEPI_SCHLUESSEL" in (verschluesselung.hindernis(umgebung) or "")


def test_mit_schluessel_gibt_es_kein_hindernis() -> None:
    assert verschluesselung.hindernis({"HOMEPI_SCHLUESSEL": Fernet.generate_key().decode()}) is None
