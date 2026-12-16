"""Datenbank und Umgebung der Geschichten. Keine Entscheidungen."""

from __future__ import annotations

import datetime as dt
import uuid
from collections.abc import Sequence

from homepi_core.fremddienste import speicher as fremddienste
from sqlalchemy import delete, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from ..dienst import Unbekannt
from . import dienst
from .modelle import Geschichte, GeschichteneinstellungenZeile, Lesung, Stimmprobe
from .schemas import Geschichteneinstellungen


async def schluessel(sitzung: AsyncSession) -> str:
    """Aus der Verwaltung, sonst aus der .env. Jedes Mal frisch: Ein neuer
    Schluessel gilt damit ohne Neustart."""
    werte = await fremddienste.werte(sitzung, (dienst.SCHLUESSEL,))
    return werte.get(dienst.SCHLUESSEL, "").strip()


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


async def schlange(sitzung: AsyncSession) -> list[tuple[uuid.UUID, bool]]:
    """Alles Offene in der Reihenfolge, in der es drankommt, und ob es schon
    freigegeben ist: zuerst, was schon begonnen war, dann Freigegebenes - darauf
    wartet jemand -, dann Neues."""
    return await _in_reihenfolge(sitzung, dienst.OFFEN)


async def plaetze(sitzung: AsyncSession) -> dict[uuid.UUID, int]:
    """Wer wartet, und als Wievielter."""
    wartende = await _in_reihenfolge(sitzung, (dienst.WARTET,))
    return {i: platz for platz, (i, _) in enumerate(wartende, 1)}


async def _in_reihenfolge(
    sitzung: AsyncSession, zustaende: Sequence[str]
) -> list[tuple[uuid.UUID, bool]]:
    ergebnis = await sitzung.execute(
        select(Geschichte.id, Geschichte.freigegeben_am)
        .where(Geschichte.zustand.in_(zustaende))
        .order_by(
            Geschichte.zustand == dienst.WARTET,
            Geschichte.freigegeben_am.asc().nulls_last(),
            Geschichte.angelegt,
        )
    )
    return [(zeile.id, zeile.freigegeben_am is not None) for zeile in ergebnis]


async def finde(
    sitzung: AsyncSession, geschichte_id: uuid.UUID, *, sperre: bool = False
) -> Geschichte | None:
    return await sitzung.get(Geschichte, geschichte_id, with_for_update=sperre or None)


async def hole(
    sitzung: AsyncSession, geschichte_id: uuid.UUID, *, sperre: bool = False
) -> Geschichte:
    geschichte = await finde(sitzung, geschichte_id, sperre=sperre)
    if geschichte is None:
        raise Unbekannt("Diese Geschichte gibt es nicht (mehr).")
    return geschichte


async def ton(sitzung: AsyncSession, geschichte_id: uuid.UUID) -> bytes:
    ergebnis = await sitzung.execute(select(Geschichte.ton).where(Geschichte.id == geschichte_id))
    daten = ergebnis.scalar_one_or_none()
    if daten is None:
        raise Unbekannt("Diese Geschichte ist noch nicht vertont.")
    return daten


async def vorleser(sitzung: AsyncSession) -> dict[uuid.UUID, list[str]]:
    """Je Geschichte, wer sie vorgelesen hat. Ohne den Ton."""
    ergebnis = await sitzung.execute(
        select(Lesung.geschichte_id, Lesung.vorleser).order_by(Lesung.angelegt)
    )
    namen: dict[uuid.UUID, list[str]] = {}
    for zeile in ergebnis:
        namen.setdefault(zeile.geschichte_id, []).append(zeile.vorleser)
    return {i: list(dict.fromkeys(n)) for i, n in namen.items()}


async def lesungen(sitzung: AsyncSession, geschichte_id: uuid.UUID) -> list[Lesung]:
    ergebnis = await sitzung.execute(
        select(Lesung).where(Lesung.geschichte_id == geschichte_id).order_by(Lesung.angelegt)
    )
    return list(ergebnis.scalars())


async def lesungston(
    sitzung: AsyncSession, geschichte_id: uuid.UUID, lesung_id: uuid.UUID
) -> bytes:
    daten = await sitzung.scalar(
        select(Lesung.ton).where(Lesung.id == lesung_id, Lesung.geschichte_id == geschichte_id)
    )
    if daten is None:
        raise Unbekannt("Diese Aufnahme gibt es nicht (mehr).")
    return daten


async def loesche_lesung(
    sitzung: AsyncSession, geschichte_id: uuid.UUID, lesung_id: uuid.UUID
) -> None:
    geloescht = await sitzung.scalar(
        delete(Lesung)
        .where(Lesung.id == lesung_id, Lesung.geschichte_id == geschichte_id)
        .returning(Lesung.id)
    )
    if geloescht is None:
        raise Unbekannt("Diese Aufnahme gibt es nicht (mehr).")


async def probe(sitzung: AsyncSession, stimme: str) -> bytes | None:
    return await sitzung.scalar(select(Stimmprobe.ton).where(Stimmprobe.google == stimme))


async def proben(sitzung: AsyncSession) -> dict[str, dt.datetime]:
    """Welche Stimmen schon eine Probe haben, und seit wann. Ohne den Ton."""
    ergebnis = await sitzung.execute(select(Stimmprobe.google, Stimmprobe.angelegt))
    return {zeile.google: zeile.angelegt for zeile in ergebnis}


async def speichere_probe(sitzung: AsyncSession, stimme: str, ton: bytes) -> None:
    await sitzung.execute(
        insert(Stimmprobe).values(google=stimme, ton=ton).on_conflict_do_nothing()
    )
