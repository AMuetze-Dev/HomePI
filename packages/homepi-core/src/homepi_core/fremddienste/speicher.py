"""Lesen und Ablegen der Werte. Keine Entscheidungen."""

from __future__ import annotations

import os
from collections.abc import Collection
from datetime import UTC, datetime

from sqlalchemy import delete, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from . import verschluesselung
from .dienst import Gespeichert
from .modelle import FremddienstWert


async def gespeicherte(sitzung: AsyncSession, namen: Collection[str]) -> dict[str, Gespeichert]:
    # Spalten statt Objekte: Die Sitzung gaebe sonst nach einem ``setze`` noch
    # das alte Objekt heraus.
    ergebnis = await sitzung.execute(
        select(
            FremddienstWert.name,
            FremddienstWert.wert,
            FremddienstWert.geaendert,
            FremddienstWert.geaendert_von,
        ).where(FremddienstWert.name.in_(namen))
    )
    return {
        z.name: Gespeichert(
            verschluesselung.entschluessle(z.wert, os.environ), z.geaendert, z.geaendert_von
        )
        for z in ergebnis
    }


async def werte(sitzung: AsyncSession, namen: Collection[str]) -> dict[str, str]:
    """Was gilt: die Verwaltung vor der .env. Fehlendes und Unlesbares ist leer."""
    eingetragen = await gespeicherte(sitzung, namen)
    return {
        n: (eingetragen[n].wert or "") if n in eingetragen else os.environ.get(n, "").strip()
        for n in namen
    }


async def setze(sitzung: AsyncSession, name: str, wert: str, *, von: str) -> None:
    daten = {
        "wert": verschluesselung.verschluessle(wert, os.environ),
        "geaendert_von": von,
        "geaendert": datetime.now(UTC),
    }
    await sitzung.execute(
        insert(FremddienstWert)
        .values(name=name, **daten)
        .on_conflict_do_update(index_elements=["name"], set_=daten)
    )


async def entferne(sitzung: AsyncSession, name: str) -> None:
    await sitzung.execute(delete(FremddienstWert).where(FremddienstWert.name == name))
