from __future__ import annotations

from collections.abc import AsyncIterator

import pytest
from homepi_core import Base, Modul, ServiceSettings, create_service, register_aus
from homepi_core.auth import Rolle
from homepi_core.auth import speicher as auth_speicher
from homepi_core.testing.datenbank import datenbank_fuer_tests
from httpx import ASGITransport, AsyncClient

from homepi_vorkochen import modul as artefakt

#: Nur fuer Tests. Das Konto wird in der Fixture unten angelegt.
PASSWORT = "korrekt-pferd-batterie-heftklammer"


@pytest.fixture
async def client() -> AsyncIterator[AsyncClient]:
    """Echte Datenbank, frische Tabellen, angemeldeter Benutzer.

    Der Router besteht fast nur aus Datenbankzugriff - ihn gegen eine
    nachgebaute Sitzung zu testen wuerde vor allem den Nachbau testen.
    Deshalb sind die Tests damit als Integration markiert.

    Angemeldet, weil das Artefakt geschuetzt ist: die Tests gehen damit
    denselben Weg wie ein echter Aufruf und nicht an der Pruefung vorbei.
    Ist das Artefakt oeffentlich, kann der Anmeldeteil hier weg.
    """
    # Erst hier lesen, nicht als Konstante oben in der Datei: pytest laedt
    # diese conftest, bevor das Plugin in pytest_configure die eigene
    # Datenbank dieses Laufs anlegt. Eine Konstante zeigte deshalb noch auf
    # die gemeinsame Vorlage "test". Und nur eine Datenbank, die erkennbar
    # zum Testen da ist - diese Tests werfen Tabellen weg.
    datenbank = datenbank_fuer_tests()
    settings = ServiceSettings(
        service_name="vorkochen-test", service_version="0.0.1", database_url=datenbank
    )
    app = create_service(settings, module=register_aus([artefakt]), anmeldung=True)
    kontext = app.state.homepi

    async with kontext.db.engine.begin() as verbindung:
        await verbindung.run_sync(Base.metadata.drop_all)
        await verbindung.run_sync(Base.metadata.create_all)

    async with kontext.db.session() as sitzung:
        benutzer = await auth_speicher.lege_benutzer_an(sitzung, "pruefer", PASSWORT, "Pruefer")
        await auth_speicher.setze_recht(sitzung, benutzer.id, artefakt.id, Rolle.VERWALTER)

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as c:
        antwort = await c.post("/auth/anmelden", json={"name": "pruefer", "passwort": PASSWORT})
        assert antwort.status_code == 200, antwort.text
        yield c

    await kontext.db.dispose()


@pytest.fixture
def modul() -> Modul:
    return artefakt


@pytest.fixture(autouse=True)
async def _schlange_aufraeumen() -> AsyncIterator[None]:
    """Die Warteschlange lebt im Speicher; jeder Test beginnt mit einer leeren."""
    from homepi_vorkochen import ablauf

    yield
    await ablauf.halt_an()
