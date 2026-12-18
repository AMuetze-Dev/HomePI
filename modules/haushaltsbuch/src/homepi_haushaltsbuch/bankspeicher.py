"""Datenbankzugriff für Enable-Banking-Apps, Freigaben und deren Konten.

I/O, keine Entscheidungen.
"""

from __future__ import annotations

import datetime as dt
import uuid

from homepi_core import ServiceError
from homepi_core.auth.modelle import Benutzer
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from .modelle import BankApp, Bankzugang, Psd2Konto


class ZugangUnbekannt(ServiceError):
    status = 404
    title = "Bankverbindung nicht gefunden"


# --------------------------------------------------------------------- App


async def app(sitzung: AsyncSession, benutzer_id: uuid.UUID) -> BankApp | None:
    return await sitzung.get(BankApp, benutzer_id)


async def app_setzen(
    sitzung: AsyncSession, benutzer_id: uuid.UUID, app_id: str, verschluesselt: str
) -> None:
    await sitzung.merge(BankApp(benutzer_id=benutzer_id, app_id=app_id, schluessel=verschluesselt))
    await sitzung.flush()


async def app_loeschen(sitzung: AsyncSession, benutzer_id: uuid.UUID) -> None:
    await sitzung.execute(delete(BankApp).where(BankApp.benutzer_id == benutzer_id))


# ----------------------------------------------------------------- Zugänge


async def zugaenge(sitzung: AsyncSession) -> list[tuple[Bankzugang, str]]:
    """Alle Freigaben mit dem Anzeigenamen dessen, der sie erteilt hat."""
    ergebnis = await sitzung.execute(
        select(Bankzugang, Benutzer.anzeigename)
        .join(Benutzer, Benutzer.id == Bankzugang.benutzer_id)
        .order_by(Bankzugang.bank, Bankzugang.angefragt)
    )
    return [(z, name) for z, name in ergebnis.all()]


async def zugang(sitzung: AsyncSession, zugang_id: uuid.UUID) -> Bankzugang:
    zeile = await sitzung.get(Bankzugang, zugang_id)
    if zeile is None:
        raise ZugangUnbekannt("Diese Bankverbindung gibt es nicht mehr.")
    return zeile


async def zugang_anlegen(
    sitzung: AsyncSession,
    benutzer_id: uuid.UUID,
    bank: str,
    land: str,
    zustand_hash: str,
    jetzt: dt.datetime,
) -> Bankzugang:
    zeile = Bankzugang(
        benutzer_id=benutzer_id, bank=bank, land=land, zustand_hash=zustand_hash, angefragt=jetzt
    )
    sitzung.add(zeile)
    await sitzung.flush()
    return zeile


async def offene_entfernen(sitzung: AsyncSession, benutzer_id: uuid.UUID, vor: dt.datetime) -> None:
    """Anfragen, von denen nie jemand zurückkam."""
    await sitzung.execute(
        delete(Bankzugang).where(
            Bankzugang.benutzer_id == benutzer_id,
            Bankzugang.sitzung_id.is_(None),
            Bankzugang.angefragt < vor,
        )
    )


async def zum_zustand(sitzung: AsyncSession, zustand_hash: str) -> Bankzugang | None:
    """Die offene Anfrage - gesperrt bis zum Ende der Transaktion.

    Eine zweite, gleichzeitige Rückkehr wartet so, bis die erste fertig ist,
    und findet die Anfrage dann nicht mehr: Der Hash ist da schon gelöscht.
    """
    ergebnis = await sitzung.execute(
        select(Bankzugang).where(Bankzugang.zustand_hash == zustand_hash).with_for_update()
    )
    return ergebnis.scalar_one_or_none()


async def zugang_loeschen(sitzung: AsyncSession, zeile: Bankzugang) -> None:
    await sitzung.delete(zeile)
    await sitzung.flush()


async def ohne_konten(
    sitzung: AsyncSession, benutzer_id: uuid.UUID, bank: str, ausser: uuid.UUID
) -> list[Bankzugang]:
    """Ältere Freigaben derselben Bank, deren Konten inzwischen eine neue hat."""
    mit_konten = select(Psd2Konto.zugang_id)
    ergebnis = await sitzung.execute(
        select(Bankzugang).where(
            Bankzugang.benutzer_id == benutzer_id,
            Bankzugang.bank == bank,
            Bankzugang.id != ausser,
            Bankzugang.sitzung_id.is_not(None),
            Bankzugang.id.not_in(mit_konten),
        )
    )
    return list(ergebnis.scalars())


# ------------------------------------------------------------------ Konten


async def konten(sitzung: AsyncSession) -> list[Psd2Konto]:
    ergebnis = await sitzung.execute(select(Psd2Konto))
    return list(ergebnis.scalars())


async def konto_verknuepfen(
    sitzung: AsyncSession, uid: str, zugang_id: uuid.UUID, bankkonto_id: uuid.UUID
) -> None:
    """Ein Bankkonto hängt an genau einer Freigabe - eine neue löst die alte ab."""
    await sitzung.execute(delete(Psd2Konto).where(Psd2Konto.bankkonto_id == bankkonto_id))
    await sitzung.merge(Psd2Konto(uid=uid, zugang_id=zugang_id, bankkonto_id=bankkonto_id))
    await sitzung.flush()
