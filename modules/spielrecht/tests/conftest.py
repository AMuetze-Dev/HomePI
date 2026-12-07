from __future__ import annotations

from collections.abc import AsyncIterator

import pytest
from fastapi import FastAPI
from homepi_core import Base, Modul, ServiceSettings, create_service, register_aus
from homepi_core.auth import Rolle
from homepi_core.auth import speicher as auth_speicher
from homepi_core.testing.datenbank import datenbank_fuer_tests
from httpx import ASGITransport, AsyncClient

from homepi_spielrecht import modul as artefakt

#: Nur fuer Tests. Die Konten werden in der Fixture unten angelegt.
PASSWORT = "korrekt-pferd-batterie-heftklammer"

#: Ein gueltiger Fernet-Schluessel, nur fuer Tests.
SCHLUESSEL = "dGVzdC1zY2hsdWVzc2VsLW51ci1mdWVyLXRlc3RzISE="

#: Wer mit welcher Rolle angelegt wird. Trainer sind `nutzer`; "chef" ist
#: Verwalter, aber nicht der Pruefdienst - auch er sieht nur sein Eigenes.
KONTEN = {
    "trainer": Rolle.NUTZER,
    "anderer": Rolle.NUTZER,
    "chef": Rolle.VERWALTER,
    "pruefdienst": Rolle.VERWALTER,
}


@pytest.fixture
async def app(monkeypatch: pytest.MonkeyPatch) -> AsyncIterator[FastAPI]:
    """Echte Datenbank, frische Tabellen, vier Konten (siehe `KONTEN`)."""
    # Erst hier lesen: pytest laedt diese conftest, bevor das Plugin die
    # eigene Datenbank dieses Laufs anlegt.
    datenbank = datenbank_fuer_tests()
    monkeypatch.setenv("SPIELRECHT_SCHLUESSEL", SCHLUESSEL)
    monkeypatch.setenv("SPIELRECHT_DIENSTKONTO", "pruefdienst")
    monkeypatch.delenv("STAFFELPILOT_SCHLUESSEL", raising=False)
    monkeypatch.delenv("STAFFELPILOT_DIENSTKONTO", raising=False)
    settings = ServiceSettings(
        service_name="spielrecht-test", service_version="0.0.1", database_url=datenbank
    )
    anwendung = create_service(settings, module=register_aus([artefakt]), anmeldung=True)
    kontext = anwendung.state.homepi

    async with kontext.db.engine.begin() as verbindung:
        await verbindung.run_sync(Base.metadata.drop_all)
        await verbindung.run_sync(Base.metadata.create_all)

    async with kontext.db.session() as sitzung:
        for name, rolle in KONTEN.items():
            benutzer = await auth_speicher.lege_benutzer_an(sitzung, name, PASSWORT, name)
            await auth_speicher.setze_recht(sitzung, benutzer.id, artefakt.id, rolle)

    yield anwendung
    await kontext.db.dispose()


async def _angemeldet(app: FastAPI, name: str) -> AsyncIterator[AsyncClient]:
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as c:
        antwort = await c.post("/auth/anmelden", json={"name": name, "passwort": PASSWORT})
        assert antwort.status_code == 200, antwort.text
        yield c


@pytest.fixture
async def client(app: FastAPI) -> AsyncIterator[AsyncClient]:
    """Ein Trainer."""
    async for c in _angemeldet(app, "trainer"):
        yield c


@pytest.fixture
async def anderer(app: FastAPI) -> AsyncIterator[AsyncClient]:
    """Ein zweiter Trainer - er darf vom ersten nichts sehen."""
    async for c in _angemeldet(app, "anderer"):
        yield c


@pytest.fixture
async def chef(app: FastAPI) -> AsyncIterator[AsyncClient]:
    async for c in _angemeldet(app, "chef"):
        yield c


@pytest.fixture
async def pruefdienst(app: FastAPI) -> AsyncIterator[AsyncClient]:
    async for c in _angemeldet(app, "pruefdienst"):
        yield c


@pytest.fixture
def modul() -> Modul:
    return artefakt
