"""Datenbank und Umgebung der Geschichten. Keine Entscheidungen."""

from __future__ import annotations

import uuid

from homepi_core.fremddienste import speicher as fremddienste
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from ..dienst import Unbekannt
from . import dienst
from .modelle import Geschichte, GeschichteneinstellungenZeile
from .schemas import Geschichteneinstellungen


async def zugaenge(sitzung: AsyncSession) -> dienst.Zugaenge:
    """Aus der Verwaltung, sonst aus der .env. Jedes Mal frisch: Ein neuer
    Schluessel gilt damit ohne Neustart."""
    return dienst.zugaenge_aus(await fremddienste.werte(sitzung, tuple(dienst.WORT)))


async def einstellungen(sitzung: AsyncSession) -> Geschichteneinstellungen:
    zeile = await sitzung.get(GeschichteneinstellungenZeile, 1)
    if zeile is None:
        return Geschichteneinstellungen()
    return Geschichteneinstellungen.model_validate(zeile.werte)


async def speichere_einstellungen(sitzung: AsyncSession, werte: Geschichteneinstellungen) -> None:
    daten = werte.model_dump(mode="json")
    await sitzung.execute(
        insert(GeschichteneinstellungenZeile)
        .values(id=1, werte=daten)
        .on_conflict_do_update(index_elements=["id"], set_={"werte": daten})
    )


async def geschichten(sitzung: AsyncSession) -> list[Geschichte]:
    ergebnis = await sitzung.execute(select(Geschichte).order_by(Geschichte.angelegt.desc()))
    return list(ergebnis.scalars())


async def finde(sitzung: AsyncSession, geschichte_id: uuid.UUID) -> Geschichte | None:
    return await sitzung.get(Geschichte, geschichte_id)


async def hole(sitzung: AsyncSession, geschichte_id: uuid.UUID) -> Geschichte:
    geschichte = await finde(sitzung, geschichte_id)
    if geschichte is None:
        raise Unbekannt("Diese Geschichte gibt es nicht (mehr).")
    return geschichte


async def ton(sitzung: AsyncSession, geschichte_id: uuid.UUID) -> bytes:
    ergebnis = await sitzung.execute(select(Geschichte.ton).where(Geschichte.id == geschichte_id))
    daten = ergebnis.scalar_one_or_none()
    if daten is None:
        raise Unbekannt("Diese Geschichte ist noch nicht vertont.")
    return daten
