"""Datenbankzugriff. Hier faellt I/O an, hier stehen keine Entscheidungen.

Jede Funktion verlangt das Konto: wer es vergisst, scheitert am Typpruefer
und sieht nicht aus Versehen die Spiele eines anderen.
"""

from __future__ import annotations

import datetime as dt
import os
import uuid
from typing import Any

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from . import dienst
from .modelle import SchiriAuftrag, SchiriSpiel, SchiriStrecke, SchiriZugang

# ── Zugang ────────────────────────────────────────────────────────────────


async def zugang(sitzung: AsyncSession, konto: uuid.UUID) -> SchiriZugang | None:
    return await sitzung.get(SchiriZugang, konto)


async def zugang_setzen(
    sitzung: AsyncSession, konto: uuid.UUID, benutzer: str, passwort_geheim: str
) -> SchiriZugang:
    vorhanden = await sitzung.get(SchiriZugang, konto)
    if vorhanden is None:
        vorhanden = SchiriZugang(konto=konto, benutzer=benutzer, passwort=passwort_geheim)
        sitzung.add(vorhanden)
    else:
        vorhanden.benutzer = benutzer
        vorhanden.passwort = passwort_geheim
    await sitzung.flush()
    return vorhanden


async def zugang_loeschen(sitzung: AsyncSession, konto: uuid.UUID) -> None:
    await sitzung.execute(delete(SchiriZugang).where(SchiriZugang.konto == konto))
    await sitzung.execute(delete(SchiriSpiel).where(SchiriSpiel.konto == konto))
    await sitzung.execute(delete(SchiriStrecke).where(SchiriStrecke.konto == konto))


# ── Auftraege ─────────────────────────────────────────────────────────────


async def offener_auftrag(sitzung: AsyncSession, konto: uuid.UUID | None) -> SchiriAuftrag | None:
    """Der aelteste offene Auftrag - eines Kontos oder, fuer den
    Pruefdienst, aller."""
    abfrage = select(SchiriAuftrag).where(SchiriAuftrag.zustand.in_(dienst.OFFEN))
    if konto is not None:
        abfrage = abfrage.where(SchiriAuftrag.konto == konto)
    ergebnis = await sitzung.execute(abfrage.order_by(SchiriAuftrag.angelegt).limit(1))
    return ergebnis.scalar_one_or_none()


async def letzter_auftrag(sitzung: AsyncSession, konto: uuid.UUID) -> SchiriAuftrag | None:
    ergebnis = await sitzung.execute(
        select(SchiriAuftrag)
        .where(SchiriAuftrag.konto == konto)
        .order_by(SchiriAuftrag.angelegt.desc())
        .limit(1)
    )
    return ergebnis.scalar_one_or_none()


async def auftrag_anlegen(sitzung: AsyncSession, konto: uuid.UUID, art: str) -> SchiriAuftrag:
    auftrag = SchiriAuftrag(
        konto=konto, art=art, zustand="angefordert", schritt="Wartet auf den Prüfdienst"
    )
    sitzung.add(auftrag)
    await sitzung.flush()
    await sitzung.refresh(auftrag)
    return auftrag


async def auftrag(
    sitzung: AsyncSession, konto: uuid.UUID | None, auftrag_id: uuid.UUID
) -> SchiriAuftrag:
    gefunden = await sitzung.get(SchiriAuftrag, auftrag_id)
    if gefunden is None or (konto is not None and gefunden.konto != konto):
        raise dienst.AuftragUnbekannt("Diesen Auftrag gibt es nicht.")
    return gefunden


async def speichern(sitzung: AsyncSession, objekt: Any) -> None:
    await sitzung.flush()
    await sitzung.refresh(objekt)


# ── Spiele ────────────────────────────────────────────────────────────────


async def spiele(sitzung: AsyncSession, konto: uuid.UUID) -> list[SchiriSpiel]:
    ergebnis = await sitzung.execute(select(SchiriSpiel).where(SchiriSpiel.konto == konto))
    return list(ergebnis.scalars())


async def spiel(sitzung: AsyncSession, konto: uuid.UUID, spiel_id: uuid.UUID) -> SchiriSpiel:
    gefunden = await sitzung.get(SchiriSpiel, spiel_id)
    if gefunden is None or gefunden.konto != konto:
        raise dienst.SpielUnbekannt("Dieses Spiel gibt es nicht (mehr). Liste neu laden.")
    return gefunden


async def spiele_ersetzen(
    sitzung: AsyncSession, konto: uuid.UUID, neue: list[dict[str, Any]]
) -> None:
    """Die Liste ist, was DFBnet gerade fuehrt. Bekannte Spiele behalten ihre
    ID - eine offene Quittung in der Oberflaeche zeigt sonst ins Leere."""
    alte = {s.kennung: s for s in await spiele(sitzung, konto)}
    for daten in neue:
        kennung = str(daten["kennung"])
        vorhanden = alte.pop(kennung, None)
        if vorhanden is None:
            sitzung.add(SchiriSpiel(konto=konto, kennung=kennung, daten=daten))
        else:
            vorhanden.daten = daten
    for weg in alte.values():
        await sitzung.delete(weg)
    gefunden = await sitzung.get(SchiriZugang, konto)
    if gefunden is not None:
        gefunden.spiele_geholt = dt.datetime.now(dt.UTC)
    await sitzung.flush()


# ── Strecken ──────────────────────────────────────────────────────────────


async def strecke(
    sitzung: AsyncSession, konto: uuid.UUID, start: str, ziel: str
) -> dict[str, Any] | None:
    ergebnis = await sitzung.execute(
        select(SchiriStrecke.ergebnis).where(
            SchiriStrecke.konto == konto, SchiriStrecke.start == start, SchiriStrecke.ziel == ziel
        )
    )
    return ergebnis.scalar_one_or_none()


async def strecke_merken(
    sitzung: AsyncSession, konto: uuid.UUID, start: str, ziel: str, ergebnis: dict[str, Any]
) -> None:
    await sitzung.execute(
        delete(SchiriStrecke).where(
            SchiriStrecke.konto == konto, SchiriStrecke.start == start, SchiriStrecke.ziel == ziel
        )
    )
    sitzung.add(SchiriStrecke(konto=konto, start=start, ziel=ziel, ergebnis=ergebnis))
    await sitzung.flush()


# ── Umgebung und Pruefdienst ──────────────────────────────────────────────


def dienstkonto() -> str:
    return dienst.dienstkonto_aus(os.environ)


def schluessel() -> bytes:
    return dienst.schluessel_aus(os.environ)


class _Pruefdienst:
    """Wann er zuletzt da war, und ob er gerade auf Arbeit wartet. Im
    Speicher des Prozesses - das Gateway laeuft mit einem Worker."""

    def __init__(self) -> None:
        self.zuletzt: dt.datetime | None = None
        self.wartet = 0
        #: Ob vielleicht ein Auftrag offen ist. Beim Start ja: was vor einem
        #: Neustart angefordert wurde, soll nicht erst nach dem Warten kommen.
        self.vielleicht_arbeit = True


PRUEFDIENST = _Pruefdienst()


def pruefdienst_gesehen() -> None:
    PRUEFDIENST.zuletzt = dt.datetime.now(dt.UTC)


def arbeit_da() -> None:
    PRUEFDIENST.vielleicht_arbeit = True
