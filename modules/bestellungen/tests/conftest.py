from __future__ import annotations

from collections.abc import AsyncIterator

import pytest
from cryptography.fernet import Fernet
from fastapi import FastAPI
from homepi_core import Base, Modul, ServiceSettings, create_service, register_aus
from homepi_core.auth import Rolle
from homepi_core.auth import speicher as auth_speicher
from homepi_core.testing.datenbank import datenbank_fuer_tests
from httpx import ASGITransport, AsyncClient

from homepi_bestellungen import modul as artefakt

#: Nur fuer Tests. Die Konten werden in der Fixture unten angelegt.
PASSWORT = "korrekt-pferd-batterie-heftklammer"

KONTEN = {"besteller": Rolle.NUTZER, "anderer": Rolle.NUTZER, "leser": Rolle.LESER}


@pytest.fixture
async def app(monkeypatch: pytest.MonkeyPatch) -> AsyncIterator[FastAPI]:
    """Echte Datenbank, frische Tabellen, Konten (siehe `KONTEN`)."""
    # Erst hier lesen: pytest laedt diese conftest, bevor das Plugin die
    # eigene Datenbank dieses Laufs anlegt.
    datenbank = datenbank_fuer_tests()
    monkeypatch.setenv("BESTELLUNGEN_SCHLUESSEL", Fernet.generate_key().decode())
    settings = ServiceSettings(
        service_name="bestellungen-test", service_version="0.0.1", database_url=datenbank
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
    """Wer bestellt."""
    async for c in _angemeldet(app, "besteller"):
        yield c


@pytest.fixture
async def anderer(app: FastAPI) -> AsyncIterator[AsyncClient]:
    async for c in _angemeldet(app, "anderer"):
        yield c


@pytest.fixture
async def leser(app: FastAPI) -> AsyncIterator[AsyncClient]:
    async for c in _angemeldet(app, "leser"):
        yield c


@pytest.fixture
async def gast(app: FastAPI) -> AsyncIterator[AsyncClient]:
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as c:
        yield c


@pytest.fixture
def modul() -> Modul:
    return artefakt
