"""Datenbankzugriff. Hier faellt I/O an, hier stehen keine Entscheidungen."""

from __future__ import annotations

import datetime as dt
import uuid

from homepi_core.fremddienste import speicher as fremddienste
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from .dienst import Unbekannt
from .modelle import (
    AuftragZeile,
    EigenesLebensmittel,
    EinstellungenZeile,
    PlanZeile,
    RezeptZeile,
    ZutatZeile,
)
from .naehrstoffe import Lebensmittel
from .schemas import Einstellungen
from .zugang import ERSATZ, SCHLUESSEL


async def schluessel(sitzung: AsyncSession) -> str:
    """Der eigene, sonst der der Geschichten. Jedes Mal frisch."""
    werte = await fremddienste.werte(sitzung, (SCHLUESSEL, ERSATZ))
    return (werte.get(SCHLUESSEL, "").strip() or werte.get(ERSATZ, "")).strip()


async def einstellungen(sitzung: AsyncSession) -> Einstellungen:
    zeile = await sitzung.get(EinstellungenZeile, 1)
    return Einstellungen.model_validate(zeile.werte if zeile is not None else {})


async def speichere_einstellungen(sitzung: AsyncSession, werte: Einstellungen) -> None:
    zeile = await sitzung.get(EinstellungenZeile, 1)
    if zeile is None:
        sitzung.add(EinstellungenZeile(id=1, werte=werte.model_dump(mode="json")))
    else:
        zeile.werte = werte.model_dump(mode="json")


# --- Lebensmittel und Zutaten ---------------------------------------------------------


async def eigene_lebensmittel(sitzung: AsyncSession) -> list[EigenesLebensmittel]:
    return list((await sitzung.execute(select(EigenesLebensmittel))).scalars())


async def speichere_lebensmittel(sitzung: AsyncSession, lm: Lebensmittel) -> None:
    werte = lm.naehrwerte
    assert werte is not None
    await sitzung.merge(
        EigenesLebensmittel(
            code=lm.code,
            name=lm.name[:200],
            kcal=werte.kcal,
            eiweiss=werte.eiweiss,
            fett=werte.fett,
            kh=werte.kh,
        )
    )


async def zutaten(sitzung: AsyncSession) -> list[ZutatZeile]:
    ergebnis = await sitzung.execute(select(ZutatZeile).order_by(ZutatZeile.name))
    return list(ergebnis.scalars())


async def zutat(sitzung: AsyncSession, zutat_id: uuid.UUID) -> ZutatZeile:
    zeile = await sitzung.get(ZutatZeile, zutat_id)
    if zeile is None:
        raise Unbekannt("Diese Zutat gibt es nicht mehr.")
    return zeile


async def zutat_nach_schluessel(sitzung: AsyncSession, schluessel_: str) -> ZutatZeile | None:
    ergebnis = await sitzung.execute(select(ZutatZeile).where(ZutatZeile.schluessel == schluessel_))
    return ergebnis.scalar_one_or_none()


# --- Rezepte -------------------------------------------------------------------------


async def rezepte(sitzung: AsyncSession) -> list[RezeptZeile]:
    ergebnis = await sitzung.execute(select(RezeptZeile).order_by(RezeptZeile.name))
    return list(ergebnis.scalars())


async def rezept(sitzung: AsyncSession, rezept_id: uuid.UUID) -> RezeptZeile:
    zeile = await sitzung.get(RezeptZeile, rezept_id)
    if zeile is None:
        raise Unbekannt("Dieses Rezept gibt es nicht mehr.")
    return zeile


# --- Plaene --------------------------------------------------------------------------


async def plaene(sitzung: AsyncSession, *, ab: dt.date) -> list[PlanZeile]:
    ergebnis = await sitzung.execute(
        select(PlanZeile).where(PlanZeile.kochtag >= ab).order_by(PlanZeile.kochtag.desc())
    )
    return list(ergebnis.scalars())


async def plan(sitzung: AsyncSession, plan_id: uuid.UUID) -> PlanZeile:
    zeile = await sitzung.get(PlanZeile, plan_id)
    if zeile is None:
        raise Unbekannt("Diese Woche gibt es nicht mehr.")
    return zeile


async def plan_am(sitzung: AsyncSession, kochtag: dt.date) -> PlanZeile | None:
    ergebnis = await sitzung.execute(select(PlanZeile).where(PlanZeile.kochtag == kochtag))
    return ergebnis.scalar_one_or_none()


async def plan_fuer(sitzung: AsyncSession, kochtag: dt.date) -> PlanZeile:
    """Die Woche dieses Kochtags; gibt es sie nicht, entsteht sie.

    Oeffnen zwei Telefone die Seite im selben Moment, wollen beide sie anlegen.
    ``ON CONFLICT DO NOTHING`` laesst den zweiten einfach die des ersten nehmen.
    """
    await sitzung.execute(
        insert(PlanZeile)
        .values(
            id=uuid.uuid4(),
            kochtag=kochtag,
            status="entwurf",
            zufall=1,
            ohne=[],
            gewogen={},
            schritt=0,
        )
        .on_conflict_do_nothing(index_elements=["kochtag"])
    )
    zeile = await plan_am(sitzung, kochtag)
    assert zeile is not None
    return zeile


# --- Auftraege -----------------------------------------------------------------------


async def auftraege(sitzung: AsyncSession, anzahl: int = 8) -> list[AuftragZeile]:
    ergebnis = await sitzung.execute(
        select(AuftragZeile).order_by(AuftragZeile.angelegt.desc()).limit(anzahl)
    )
    return list(ergebnis.scalars())


async def wartende(sitzung: AsyncSession) -> list[uuid.UUID]:
    ergebnis = await sitzung.execute(
        select(AuftragZeile.id)
        .where(AuftragZeile.zustand.in_(("wartet", "arbeitet")))
        .order_by(AuftragZeile.angelegt)
    )
    return list(ergebnis.scalars())


async def auftrag(sitzung: AsyncSession, auftrag_id: uuid.UUID) -> AuftragZeile | None:
    return await sitzung.get(AuftragZeile, auftrag_id)


async def selbst_seit(sitzung: AsyncSession, seit: dt.datetime) -> int:
    ergebnis = await sitzung.execute(
        select(AuftragZeile.id).where(AuftragZeile.selbst, AuftragZeile.angelegt >= seit)
    )
    return len(list(ergebnis.scalars()))


async def eingerichtet(sitzung: AsyncSession) -> bool:
    return await sitzung.get(EinstellungenZeile, 1) is not None
