from __future__ import annotations

from collections.abc import AsyncIterator, Callable
from contextlib import AbstractAsyncContextManager, asynccontextmanager

import pytest
from fastapi import FastAPI
from homepi_core import Base, Modul, ServiceSettings, create_service, register_aus
from homepi_core.testing.datenbank import datenbank_fuer_tests
from httpx import ASGITransport, AsyncClient

from homepi_spiele import modul as artefakt

Geraete = Callable[[], AbstractAsyncContextManager[AsyncClient]]


@pytest.fixture
async def app() -> AsyncIterator[FastAPI]:
    """Echte Datenbank, frische Tabellen.

    Das Artefakt ist offen - niemand meldet sich an. Jedes Geraet (zwei
    Handys, eine Tafel) ist ein eigener Client mit eigenen Cookies.
    """
    # Erst hier lesen: pytest laedt diese conftest, bevor das Plugin die
    # eigene Datenbank dieses Laufs anlegt.
    settings = ServiceSettings(
        service_name="spiele-test", service_version="0.0.1", database_url=datenbank_fuer_tests()
    )
    anwendung = create_service(settings, module=register_aus([artefakt]), anmeldung=True)
    kontext = anwendung.state.homepi
    async with kontext.db.engine.begin() as verbindung:
        await verbindung.run_sync(Base.metadata.drop_all)
        await verbindung.run_sync(Base.metadata.create_all)
    yield anwendung
    await kontext.db.dispose()


@pytest.fixture
def geraet(app: FastAPI) -> Geraete:
    @asynccontextmanager
    async def neues() -> AsyncIterator[AsyncClient]:
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as c:
            yield c

    return neues


@pytest.fixture
def modul() -> Modul:
    return artefakt
