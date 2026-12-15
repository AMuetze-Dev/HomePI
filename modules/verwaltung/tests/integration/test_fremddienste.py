"""Schluessel & Dienste: eintragen, pruefen, entfernen - und was man nie sieht."""

from __future__ import annotations

import logging
from collections.abc import AsyncIterator, Mapping
from contextlib import asynccontextmanager
from typing import Any

import pytest
from cryptography.fernet import Fernet
from fastapi import APIRouter
from homepi_core import (
    Base,
    Einstellwert,
    Fremddienst,
    Modul,
    ServiceSettings,
    create_service,
    register_aus,
)
from homepi_core.auth import VERWALTUNG, Rolle
from homepi_core.auth import speicher as auth_speicher
from homepi_core.fremddienste.dienst import PruefungGescheitert
from homepi_core.testing.datenbank import datenbank_fuer_tests
from httpx import ASGITransport, AsyncClient

from homepi_verwaltung import modul as artefakt

pytestmark = pytest.mark.integration

PASSWORT = "korrekt-pferd-batterie-heftklammer"
BASIS = "/verwaltung/fremddienste"
GEHEIM = "sk-streng-geheimer-schluessel-9876"


class Haus:
    """Der nachgestellte fremde Dienst."""

    def __init__(self) -> None:
        self.gesehen: list[dict[str, str]] = []
        self.fehler: Exception | None = None

    async def pruefen(self, werte: Mapping[str, str]) -> str:
        self.gesehen.append(dict(werte))
        if self.fehler is not None:
            raise self.fehler
        return "Das Haus antwortet."


@pytest.fixture
def haus() -> Haus:
    return Haus()


@pytest.fixture
async def anwendung(haus: Haus, monkeypatch: pytest.MonkeyPatch) -> AsyncIterator[Any]:
    monkeypatch.setenv("HOMEPI_SCHLUESSEL", Fernet.generate_key().decode())
    monkeypatch.delenv("STAFFELPILOT_SCHLUESSEL", raising=False)
    monkeypatch.delenv("HAUS_TOKEN", raising=False)
    monkeypatch.setenv("HAUS_URL", "http://ha:8123")
    dienst = Fremddienst(
        "ha",
        "Home Assistant",
        (
            Einstellwert("HAUS_URL", "Adresse", geheim=False, adresse=True),
            Einstellwert("HAUS_TOKEN", "Token", hinweis="Aus dem Profil"),
        ),
        haus.pruefen,
        "Fuer die Liste.",
    )
    module = [artefakt, Modul(id="haus", titel="Haus", router=APIRouter(), fremddienste=(dienst,))]
    app = create_service(
        ServiceSettings(
            service_name="verwaltung-test",
            service_version="0.0.1",
            database_url=datenbank_fuer_tests(),
        ),
        module=register_aus(module),
        anmeldung=True,
    )
    db = app.state.homepi.db
    async with db.engine.begin() as verbindung:
        await verbindung.run_sync(Base.metadata.drop_all)
        await verbindung.run_sync(Base.metadata.create_all)
    async with db.session() as sitzung:
        chefin = await auth_speicher.lege_benutzer_an(sitzung, "chefin", PASSWORT, "Chefin")
        await auth_speicher.setze_recht(sitzung, chefin.id, VERWALTUNG, Rolle.VERWALTER)
        nutzer = await auth_speicher.lege_benutzer_an(sitzung, "nutzer", PASSWORT, "Nutzer")
        await auth_speicher.setze_recht(sitzung, nutzer.id, VERWALTUNG, Rolle.NUTZER)
        await auth_speicher.setze_recht(sitzung, nutzer.id, "haus", Rolle.VERWALTER)
    yield app
    await db.dispose()


@asynccontextmanager
async def als(app: Any, name: str | None) -> AsyncIterator[AsyncClient]:
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as c:
        if name is not None:
            antwort = await c.post("/auth/anmelden", json={"name": name, "passwort": PASSWORT})
            assert antwort.status_code == 200, antwort.text
        yield c


@pytest.fixture
async def chefin(anwendung: Any) -> AsyncIterator[AsyncClient]:
    async with als(anwendung, "chefin") as c:
        yield c


async def setze(c: AsyncClient, werte: dict[str, str | None], passwort: str = PASSWORT) -> Any:
    return await c.put(f"{BASIS}/haus/ha", json={"passwort": passwort, "werte": werte})


async def wert(c: AsyncClient, name: str) -> dict[str, Any]:
    dienst = (await c.get(BASIS)).json()["dienste"][0]
    return next(w for w in dienst["werte"] if w["name"] == name)


# --- Wer darf ------------------------------------------------------------------


@pytest.mark.parametrize(("wer", "status"), [(None, 401), ("nutzer", 403)])
async def test_nur_verwalter_der_verwaltung(anwendung: Any, wer: str | None, status: int) -> None:
    """Auch wer das Artefakt selbst verwaltet, kommt hier nicht heran."""
    async with als(anwendung, wer) as c:
        assert (await c.get(BASIS)).status_code == status
        assert (await setze(c, {"HAUS_TOKEN": GEHEIM})).status_code == status
        assert (await c.post(f"{BASIS}/haus/ha/pruefen")).status_code == status


async def test_ohne_das_eigene_passwort_aendert_sich_nichts(chefin: AsyncClient) -> None:
    antwort = await setze(chefin, {"HAUS_TOKEN": GEHEIM}, passwort="falsch")
    assert antwort.status_code == 403
    assert "Passwort" in antwort.json()["detail"]
    assert (await wert(chefin, "HAUS_TOKEN"))["quelle"] == "fehlt"


async def test_wer_das_passwort_raet_wird_gebremst(chefin: AsyncClient) -> None:
    stati = [
        (await setze(chefin, {"HAUS_TOKEN": GEHEIM}, passwort="falsch")).status_code
        for _ in range(12)
    ]
    assert stati[-1] == 429
    assert (await setze(chefin, {"HAUS_TOKEN": GEHEIM})).status_code == 429


# --- Sehen ---------------------------------------------------------------------


async def test_die_liste_nennt_dienst_werte_und_herkunft(chefin: AsyncClient) -> None:
    daten = (await chefin.get(BASIS)).json()
    assert daten["hindernis"] is None
    dienst = daten["dienste"][0]
    assert (dienst["artefakt"], dienst["id"], dienst["artefakt_titel"]) == ("haus", "ha", "Haus")
    assert await wert(chefin, "HAUS_URL") == {
        "name": "HAUS_URL",
        "titel": "Adresse",
        "hinweis": "",
        "geheim": False,
        "quelle": "umgebung",
        "anzeige": "http://ha:8123",
        "geaendert": None,
        "geaendert_von": "",
    }


async def test_ein_geheimnis_kommt_nie_wieder_heraus(
    chefin: AsyncClient, caplog: pytest.LogCaptureFixture
) -> None:
    caplog.set_level(logging.DEBUG)
    antwort = await setze(chefin, {"HAUS_TOKEN": f" {GEHEIM}\n"})
    assert antwort.status_code == 200, antwort.text
    liste = await chefin.get(BASIS)
    for text in (antwort.text, liste.text, caplog.text):
        assert GEHEIM not in text
    eintrag = await wert(chefin, "HAUS_TOKEN")
    assert (eintrag["quelle"], eintrag["anzeige"]) == ("oberflaeche", "…9876")
    assert eintrag["geaendert_von"] == "chefin"
    assert eintrag["geaendert"] is not None
    # Wer was geaendert hat, steht im Protokoll.
    assert "HAUS_TOKEN" in caplog.text
    assert "chefin" in caplog.text


async def test_auch_eine_abgelehnte_eingabe_steht_nicht_in_der_antwort(
    chefin: AsyncClient,
) -> None:
    antwort = await setze(chefin, {"HAUS_TOKEN": "zwei teile"})
    assert antwort.status_code == 422
    assert "zwei teile" not in antwort.text
    antwort = await chefin.put(
        f"{BASIS}/haus/ha", json={"passwort": 5, "werte": {"HAUS_TOKEN": [GEHEIM]}}
    )
    assert antwort.status_code == 422
    assert GEHEIM not in antwort.text


# --- Aendern -------------------------------------------------------------------


async def test_entfernen_gibt_der_env_wieder_das_wort(
    chefin: AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("HAUS_TOKEN", "aus-der-env-aus-der-env-1111")
    await setze(chefin, {"HAUS_TOKEN": GEHEIM})
    assert (await setze(chefin, {"HAUS_TOKEN": None})).status_code == 200
    eintrag = await wert(chefin, "HAUS_TOKEN")
    assert (eintrag["quelle"], eintrag["anzeige"]) == ("umgebung", "…1111")


async def test_eine_neue_adresse_bekommt_das_alte_token_nicht(
    chefin: AsyncClient, haus: Haus
) -> None:
    await setze(chefin, {"HAUS_TOKEN": GEHEIM})
    antwort = await setze(chefin, {"HAUS_URL": "http://boese"})
    assert antwort.status_code == 422
    await chefin.post(f"{BASIS}/haus/ha/pruefen")
    assert haus.gesehen[-1]["HAUS_URL"] == "http://ha:8123"


async def test_ohne_hauptschluessel_sagt_die_liste_woran_es_liegt(
    chefin: AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delenv("HOMEPI_SCHLUESSEL")
    assert "HOMEPI_SCHLUESSEL" in (await chefin.get(BASIS)).json()["hindernis"]
    assert (await setze(chefin, {"HAUS_TOKEN": GEHEIM})).status_code == 503


@pytest.mark.parametrize("pfad", ["haus/gibtsnicht", "gibtsnicht/ha"])
async def test_unbekannter_dienst(chefin: AsyncClient, pfad: str) -> None:
    antwort = await chefin.put(
        f"{BASIS}/{pfad}", json={"passwort": PASSWORT, "werte": {"HAUS_TOKEN": GEHEIM}}
    )
    assert antwort.status_code == 404


# --- Pruefen -------------------------------------------------------------------


async def test_pruefen_nimmt_die_geltenden_werte(chefin: AsyncClient, haus: Haus) -> None:
    await setze(chefin, {"HAUS_TOKEN": GEHEIM})
    antwort = await chefin.post(f"{BASIS}/haus/ha/pruefen")
    assert antwort.json() == {"ok": True, "meldung": "Das Haus antwortet."}
    assert haus.gesehen == [{"HAUS_URL": "http://ha:8123", "HAUS_TOKEN": GEHEIM}]


async def test_fehlt_etwas_wird_der_dienst_nicht_gefragt(chefin: AsyncClient, haus: Haus) -> None:
    antwort = (await chefin.post(f"{BASIS}/haus/ha/pruefen")).json()
    assert antwort["ok"] is False
    assert "Token" in antwort["meldung"]
    assert haus.gesehen == []


@pytest.mark.parametrize(
    ("fehler", "meldung"),
    [
        (PruefungGescheitert("Token abgelehnt."), "Token abgelehnt."),
        (RuntimeError(f"kaputt mit {GEHEIM}"), "Unerwarteter Fehler"),
    ],
)
async def test_die_ablehnung_kommt_woertlich_ein_absturz_nicht(
    chefin: AsyncClient, haus: Haus, fehler: Exception, meldung: str
) -> None:
    await setze(chefin, {"HAUS_TOKEN": GEHEIM})
    haus.fehler = fehler
    antwort = await chefin.post(f"{BASIS}/haus/ha/pruefen")
    assert antwort.status_code == 200
    assert antwort.json()["ok"] is False
    assert meldung in antwort.json()["meldung"]
    assert GEHEIM not in antwort.text
