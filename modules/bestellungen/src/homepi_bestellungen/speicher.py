"""Datenbankzugriff. Hier faellt I/O an, hier stehen keine Entscheidungen."""

from __future__ import annotations

import datetime as dt
import os
import uuid
from collections.abc import Iterable, Mapping

from sqlalchemy import func, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from . import dienst
from .dienst import Ware
from .modelle import (
    BestellEinfuehrung,
    BestellPosition,
    BestellProdukt,
    Bestellung,
    BestellVerkaeufer,
)


def schluessel() -> bytes:
    return dienst.schluessel_aus(os.environ)


def jetzt() -> dt.datetime:
    return dt.datetime.now(dt.UTC)


# ── Verkaeufer ────────────────────────────────────────────────────────────


async def alle_verkaeufer(
    sitzung: AsyncSession, *, auch_entfernte: bool = False
) -> list[BestellVerkaeufer]:
    abfrage = (
        select(BestellVerkaeufer)
        .options(selectinload(BestellVerkaeufer.produkte))
        .order_by(BestellVerkaeufer.reihenfolge, BestellVerkaeufer.name)
        .execution_options(populate_existing=True)
    )
    if not auch_entfernte:
        abfrage = abfrage.where(BestellVerkaeufer.entfernt_am.is_(None))
    return list((await sitzung.execute(abfrage)).scalars())


async def verkaeufer(sitzung: AsyncSession, verkaeufer_id: uuid.UUID) -> BestellVerkaeufer:
    gefunden = await sitzung.get(
        BestellVerkaeufer,
        verkaeufer_id,
        options=[selectinload(BestellVerkaeufer.produkte)],
        populate_existing=True,
    )
    if gefunden is None:
        raise dienst.VerkaeuferUnbekannt("Diesen Verkäufer gibt es nicht.")
    return gefunden


async def verkaeufer_anlegen(
    sitzung: AsyncSession, name: str, geheim: str | None
) -> BestellVerkaeufer:
    letzte = await sitzung.scalar(select(func.max(BestellVerkaeufer.reihenfolge)))
    neu = BestellVerkaeufer(
        name=name,
        merkmal=dienst.vergleich(name),
        geheim=geheim,
        reihenfolge=(letzte or 0) + 1,
        produkte=[],
    )
    sitzung.add(neu)
    await _flush_eindeutig(sitzung, name)
    return neu


async def verkaeufer_umbenennen(sitzung: AsyncSession, v: BestellVerkaeufer, name: str) -> None:
    v.name = name
    v.merkmal = dienst.vergleich(name)
    await _flush_eindeutig(sitzung, name)


async def verkaeufer_entfernen(sitzung: AsyncSession, v: BestellVerkaeufer) -> None:
    v.entfernt_am = jetzt()
    await sitzung.flush()


async def verkaeufer_zurueckholen(sitzung: AsyncSession, v: BestellVerkaeufer) -> None:
    name = v.name
    v.entfernt_am = None
    await _flush_eindeutig(sitzung, name)


async def geheim_setzen(sitzung: AsyncSession, v: BestellVerkaeufer, geheim: str | None) -> None:
    v.geheim = geheim
    await sitzung.flush()


async def _flush_eindeutig(sitzung: AsyncSession, name: str) -> None:
    """Die Datenbank ist die einzige Stelle, die das zuverlaessig weiss."""
    try:
        async with sitzung.begin_nested():
            await sitzung.flush()
    except IntegrityError as fehler:
        raise dienst.NameVergeben(f"Den Verkäufer „{name}“ gibt es schon.") from fehler


# ── Produkte ──────────────────────────────────────────────────────────────


async def produkt(sitzung: AsyncSession, produkt_id: uuid.UUID) -> BestellProdukt:
    gefunden = await sitzung.get(BestellProdukt, produkt_id)
    if gefunden is None:
        raise dienst.ProduktUnbekannt("Dieses Produkt gibt es nicht.")
    return gefunden


async def produkte_anlegen(
    sitzung: AsyncSession, verkaeufer_id: uuid.UUID, waren: Iterable[Ware]
) -> list[BestellProdukt]:
    letzte = await sitzung.scalar(
        select(func.max(BestellProdukt.reihenfolge)).where(
            BestellProdukt.verkaeufer_id == verkaeufer_id
        )
    )
    neue = [
        BestellProdukt(
            verkaeufer_id=verkaeufer_id, name=w.name, packung=w.packung, menge=0, reihenfolge=i
        )
        for i, w in enumerate(waren, (letzte or 0) + 1)
    ]
    sitzung.add_all(neue)
    await sitzung.flush()
    return neue


async def produkt_aendern(sitzung: AsyncSession, p: BestellProdukt, ware: Ware) -> None:
    p.name = ware.name
    p.packung = ware.packung
    await sitzung.flush()


async def produkt_entfernen(sitzung: AsyncSession, p: BestellProdukt) -> None:
    p.entfernt_am = jetzt()
    await sitzung.flush()


async def produkt_zurueckholen(sitzung: AsyncSession, p: BestellProdukt) -> None:
    p.entfernt_am = None
    await sitzung.flush()


async def produkte_wieder_aufnehmen(sitzung: AsyncSession, ids: Iterable[uuid.UUID]) -> None:
    await sitzung.execute(
        update(BestellProdukt)
        .where(BestellProdukt.id.in_(list(ids)))
        .values(entfernt_am=None, menge=0)
    )


# ── Mengen ────────────────────────────────────────────────────────────────


async def menge_setzen(sitzung: AsyncSession, p: BestellProdukt, menge: float) -> None:
    p.menge = menge
    await sitzung.flush()


async def mengen_setzen(
    sitzung: AsyncSession, v: BestellVerkaeufer, mengen: Mapping[uuid.UUID, float]
) -> None:
    for p in v.produkte:
        p.menge = mengen.get(p.id, p.menge)
    await sitzung.flush()


# ── Bestellungen ──────────────────────────────────────────────────────────

_MIT_POSITIONEN = selectinload(Bestellung.positionen)


async def bestellungen(
    sitzung: AsyncSession, verkaeufer_id: uuid.UUID | None, *, hoechstens: int = 100
) -> list[Bestellung]:
    abfrage = select(Bestellung).options(_MIT_POSITIONEN)
    if verkaeufer_id is not None:
        abfrage = abfrage.where(Bestellung.verkaeufer_id == verkaeufer_id)
    ergebnis = await sitzung.execute(
        abfrage.order_by(Bestellung.datum.desc(), Bestellung.angelegt.desc()).limit(hoechstens)
    )
    return list(ergebnis.scalars())


async def bestellung(sitzung: AsyncSession, bestellung_id: uuid.UUID) -> Bestellung:
    gefunden = await sitzung.get(
        Bestellung, bestellung_id, options=[_MIT_POSITIONEN], populate_existing=True
    )
    if gefunden is None:
        raise dienst.BestellungUnbekannt("Diese Bestellung gibt es nicht.")
    return gefunden


async def bestellung_anlegen(
    sitzung: AsyncSession, v: BestellVerkaeufer, datum: dt.date
) -> Bestellung:
    neu = Bestellung(
        verkaeufer_id=v.id, verkaeufer_name=v.name, datum=datum, offen=True, positionen=[]
    )
    sitzung.add(neu)
    await sitzung.flush()
    return neu


async def positionen_setzen(
    sitzung: AsyncSession, b: Bestellung, produkte: Iterable[BestellProdukt]
) -> None:
    b.positionen = [
        BestellPosition(
            produkt_id=p.id, name=p.name, packung=p.packung, menge=p.menge, reihenfolge=i
        )
        for i, p in enumerate(produkte)
    ]
    await sitzung.flush()


async def wieder_oeffnen(sitzung: AsyncSession, b: Bestellung) -> None:
    b.offen = True
    await sitzung.flush()


async def offene_schliessen(sitzung: AsyncSession, verkaeufer_id: uuid.UUID) -> None:
    await sitzung.execute(
        update(Bestellung)
        .where(Bestellung.verkaeufer_id == verkaeufer_id, Bestellung.offen)
        .values(offen=False)
    )


# ── Einfuehrung ───────────────────────────────────────────────────────────


async def ist_eingefuehrt(sitzung: AsyncSession, konto: uuid.UUID) -> bool:
    return await sitzung.get(BestellEinfuehrung, konto) is not None


async def eingefuehrt_merken(sitzung: AsyncSession, konto: uuid.UUID) -> None:
    await sitzung.merge(BestellEinfuehrung(konto=konto, erledigt_am=jetzt()))
    await sitzung.flush()
