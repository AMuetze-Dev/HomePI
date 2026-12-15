"""Die Ablage gegen eine echte Datenbank."""

from __future__ import annotations

from collections.abc import AsyncIterator

import pytest
from cryptography.fernet import Fernet
from sqlalchemy import text

from homepi_core import Base, Database
from homepi_core.fremddienste import speicher
from homepi_core.fremddienste.dienst import Quelle
from homepi_core.testing.datenbank import datenbank_fuer_tests

pytestmark = pytest.mark.integration


@pytest.fixture
async def db(monkeypatch: pytest.MonkeyPatch) -> AsyncIterator[Database]:
    monkeypatch.setenv("HOMEPI_SCHLUESSEL", Fernet.generate_key().decode())
    monkeypatch.delenv("STAFFELPILOT_SCHLUESSEL", raising=False)
    monkeypatch.setenv("HAUS_TOKEN", "aus-der-env")
    datenbank = Database(datenbank_fuer_tests())
    async with datenbank.engine.begin() as verbindung:
        await verbindung.run_sync(Base.metadata.drop_all)
        await verbindung.run_sync(Base.metadata.create_all)
    yield datenbank
    await datenbank.dispose()


async def test_setzen_ueberschreiben_entfernen(db: Database) -> None:
    namen = ("HAUS_TOKEN", "HAUS_LISTE")
    async with db.session() as s:
        assert await speicher.werte(s, namen) == {"HAUS_TOKEN": "aus-der-env", "HAUS_LISTE": ""}
        await speicher.setze(s, "HAUS_TOKEN", "erster", von="chefin")
    async with db.session() as s:
        await speicher.setze(s, "HAUS_TOKEN", "zweiter", von="chef")
    async with db.session() as s:
        assert (await speicher.werte(s, namen))["HAUS_TOKEN"] == "zweiter"
        eintrag = (await speicher.gespeicherte(s, namen))["HAUS_TOKEN"]
        assert eintrag.geaendert_von == "chef"
        assert eintrag.geaendert is not None
        await speicher.entferne(s, "HAUS_TOKEN")
    async with db.session() as s:
        assert (await speicher.werte(s, namen))["HAUS_TOKEN"] == "aus-der-env"


async def test_in_der_tabelle_steht_kein_klartext(db: Database) -> None:
    async with db.session() as s:
        await speicher.setze(s, "HAUS_TOKEN", "streng-geheim", von="chefin")
    async with db.session() as s:
        zeilen = (await s.execute(text("SELECT * FROM fremddienst_werte"))).all()
    assert len(zeilen) == 1
    assert "streng-geheim" not in str(zeilen)


async def test_nach_einem_schluesselwechsel_gilt_der_wert_als_unlesbar(
    db: Database, monkeypatch: pytest.MonkeyPatch
) -> None:
    async with db.session() as s:
        await speicher.setze(s, "HAUS_TOKEN", "geheim", von="chefin")
    monkeypatch.setenv("HOMEPI_SCHLUESSEL", Fernet.generate_key().decode())
    async with db.session() as s:
        assert (await speicher.werte(s, ["HAUS_TOKEN"])) == {"HAUS_TOKEN": ""}
        eintrag = (await speicher.gespeicherte(s, ["HAUS_TOKEN"]))["HAUS_TOKEN"]
    assert eintrag.wert is None
    assert Quelle.UNLESBAR == "unlesbar"
