from __future__ import annotations

from collections.abc import AsyncIterator, Awaitable, Callable
from typing import Any

import pytest
from homepi_core import Base, Modul, ServiceSettings, create_service, register_aus
from homepi_core.auth import Rolle
from homepi_core.auth import speicher as auth_speicher
from homepi_core.testing.datenbank import datenbank_fuer_tests
from httpx import ASGITransport, AsyncClient

from homepi_einkaufsliste import dienst
from homepi_einkaufsliste import modul as artefakt

#: Nur fuer Tests. Die Konten werden in den Fixtures unten angelegt.
PASSWORT = "korrekt-pferd-batterie-heftklammer"

Anmelden = Callable[[Rolle], Awaitable[AsyncClient]]


@pytest.fixture(autouse=True)
def ohne_alexa(monkeypatch: pytest.MonkeyPatch) -> None:
    """Kein Test spricht versehentlich mit einem echten Home Assistant."""
    for name in (dienst.HA_TOKEN, dienst.HA_URL, dienst.HA_LISTE):
        monkeypatch.delenv(name, raising=False)


@pytest.fixture
async def app() -> AsyncIterator[Any]:
    """Echte Datenbank, frische Tabellen. Die Tests sind als Integration markiert."""
    # Erst hier lesen, nicht als Konstante oben in der Datei: pytest laedt
    # diese conftest, bevor das Plugin die eigene Datenbank dieses Laufs anlegt.
    settings = ServiceSettings(
        service_name="einkaufsliste-test",
        service_version="0.0.1",
        database_url=datenbank_fuer_tests(),
        zeitplaner=False,
    )
    anwendung = create_service(settings, module=register_aus([artefakt]), anmeldung=True)
    kontext = anwendung.state.homepi
    async with kontext.db.engine.begin() as verbindung:
        await verbindung.run_sync(Base.metadata.drop_all)
        await verbindung.run_sync(Base.metadata.create_all)
    yield anwendung
    await kontext.db.dispose()


@pytest.fixture
async def anmelden(app: Any) -> AsyncIterator[Anmelden]:
    """Ein angemeldeter Client je Rolle - so gehen die Tests denselben Weg wie
    ein echter Aufruf und nicht an der Pruefung vorbei."""
    clients: list[AsyncClient] = []

    async def mit_rolle(rolle: Rolle) -> AsyncClient:
        name = f"{rolle.value}{len(clients)}"
        async with app.state.homepi.db.session() as sitzung:
            benutzer = await auth_speicher.lege_benutzer_an(
                sitzung, name, PASSWORT, name.capitalize()
            )
            await auth_speicher.setze_recht(sitzung, benutzer.id, artefakt.id, rolle)
        c = AsyncClient(transport=ASGITransport(app=app), base_url="http://test")
        clients.append(c)
        antwort = await c.post("/auth/anmelden", json={"name": name, "passwort": PASSWORT})
        assert antwort.status_code == 200, antwort.text
        return c

    yield mit_rolle
    for c in clients:
        await c.aclose()


@pytest.fixture
async def client(anmelden: Anmelden) -> AsyncClient:
    """Ein Verwalter - er darf alles."""
    return await anmelden(Rolle.VERWALTER)


@pytest.fixture
def modul() -> Modul:
    return artefakt
