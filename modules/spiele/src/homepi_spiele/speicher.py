"""Datenbankzugriff. Hier faellt I/O an, hier stehen keine Entscheidungen."""

from __future__ import annotations

import datetime as dt

from sqlalchemy import delete, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from . import dienst
from .modelle import Ablage, Tisch


async def tisch_mit_code(sitzung: AsyncSession, code: str, *, sperren: bool = False) -> Tisch:
    """Mit ``sperren`` haelt die Zeile bis zum Ende der Transaktion: Zwei
    Zuege, die gleichzeitig ankommen, laufen nacheinander - der zweite sieht
    den Stand nach dem ersten, nicht den davor."""
    abfrage = select(Tisch).where(Tisch.code == code)
    if sperren:
        abfrage = abfrage.with_for_update()
    tisch = await sitzung.scalar(abfrage)
    if tisch is None:
        raise dienst.TischUnbekannt("Zu diesem Code gibt es keinen Tisch.")
    return tisch


async def code_vergeben(sitzung: AsyncSession, code: str) -> bool:
    return (await sitzung.scalar(select(Tisch.id).where(Tisch.code == code))) is not None


async def tisch_anlegen(sitzung: AsyncSession, code: str) -> Tisch:
    tisch = Tisch(code=code)
    sitzung.add(tisch)
    await sitzung.flush()
    await sitzung.refresh(tisch)
    return tisch


async def alte_tische_loeschen(sitzung: AsyncSession, vor: dt.datetime) -> None:
    await sitzung.execute(delete(Tisch).where(Tisch.geaendert < vor))


async def anzahl_tische(sitzung: AsyncSession) -> int:
    return int(await sitzung.scalar(select(func.count()).select_from(Tisch)) or 0)


async def ablegen(
    sitzung: AsyncSession, tisch: Tisch, spiel: str, gewinner: int | None, grund: str
) -> None:
    sitzung.add(
        Ablage(
            tisch_id=tisch.id,
            spiel=spiel,
            name1=tisch.name1 or "",
            name2=tisch.name2 or "",
            gewinner=gewinner,
            grund=grund,
        )
    )
    await sitzung.flush()


async def abgelegte_zwischen(sitzung: AsyncSession, a: str, b: str) -> list[dienst.Abgelegt]:
    """Alle Partien, in denen genau diese beiden Namen sassen - in beliebiger
    Reihenfolge. Die Gross- und Kleinschreibung entscheidet ``dienst.bilanz``."""
    namen = [a.lower(), b.lower()]
    zeilen = await sitzung.scalars(
        select(Ablage).where(
            or_(func.lower(Ablage.name1).in_(namen), func.lower(Ablage.name2).in_(namen))
        )
    )
    return [
        dienst.Abgelegt(spiel=z.spiel, namen=(z.name1, z.name2), gewinner=z.gewinner)
        for z in zeilen
    ]
