"""Datenbankzugriff. Hier faellt I/O an, hier stehen keine Entscheidungen.

Jede Funktion, die Daten eines Trainers liest, verlangt sein Konto: wer es
vergisst, scheitert am Typpruefer und sieht nicht aus Versehen die Spiele
eines anderen. Nur der Pruefdienst fragt mit `None` - und nur nach Auftraegen.
"""

from __future__ import annotations

import datetime as dt
import os
import uuid
from typing import Any

from sqlalchemy import delete, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from . import dienst
from .modelle import (
    SpielrechtAuftrag,
    SpielrechtGegner,
    SpielrechtKader,
    SpielrechtMannschaft,
    SpielrechtSpiel,
    SpielrechtZugang,
)

# ── Zugang ────────────────────────────────────────────────────────────────


async def zugang(sitzung: AsyncSession, konto: uuid.UUID) -> SpielrechtZugang | None:
    return await sitzung.get(SpielrechtZugang, konto)


async def zugang_setzen(
    sitzung: AsyncSession, konto: uuid.UUID, benutzer: str, passwort_geheim: str
) -> None:
    vorhanden = await sitzung.get(SpielrechtZugang, konto)
    if vorhanden is None:
        sitzung.add(SpielrechtZugang(konto=konto, benutzer=benutzer, passwort=passwort_geheim))
    else:
        vorhanden.benutzer = benutzer
        vorhanden.passwort = passwort_geheim
    await sitzung.flush()


async def zugang_loeschen(sitzung: AsyncSession, konto: uuid.UUID) -> None:
    await sitzung.execute(delete(SpielrechtZugang).where(SpielrechtZugang.konto == konto))


# ── Mannschaften ──────────────────────────────────────────────────────────


async def mannschaften(sitzung: AsyncSession, konto: uuid.UUID) -> list[SpielrechtMannschaft]:
    ergebnis = await sitzung.execute(
        select(SpielrechtMannschaft)
        .where(SpielrechtMannschaft.konto == konto)
        .order_by(SpielrechtMannschaft.name)
    )
    return list(ergebnis.scalars())


async def mannschaft(
    sitzung: AsyncSession, konto: uuid.UUID, mannschaft_id: uuid.UUID
) -> SpielrechtMannschaft:
    gefunden = await sitzung.get(SpielrechtMannschaft, mannschaft_id)
    if gefunden is None or gefunden.konto != konto:
        raise dienst.MannschaftUnbekannt("Diese Mannschaft gibt es nicht (mehr).")
    return gefunden


async def mannschaft_anlegen(
    sitzung: AsyncSession, konto: uuid.UUID, felder: dict[str, Any]
) -> SpielrechtMannschaft:
    neu = SpielrechtMannschaft(konto=konto, hoehere=[], vorschlag=[], **felder)
    sitzung.add(neu)
    await _flush_eindeutig(sitzung, felder.get("name", ""))
    await sitzung.refresh(neu)
    return neu


async def mannschaft_aendern(
    sitzung: AsyncSession, gefunden: SpielrechtMannschaft, felder: dict[str, Any]
) -> SpielrechtMannschaft:
    for feld, wert in felder.items():
        setattr(gefunden, feld, wert)
    await _flush_eindeutig(sitzung, gefunden.name)
    await sitzung.refresh(gefunden)
    return gefunden


async def _flush_eindeutig(sitzung: AsyncSession, name: str) -> None:
    try:
        async with sitzung.begin_nested():
            await sitzung.flush()
    except IntegrityError as fehler:
        raise dienst.MannschaftDoppelt(f"„{name}“ ist schon angelegt.") from fehler


async def mannschaft_loeschen(sitzung: AsyncSession, gefunden: SpielrechtMannschaft) -> None:
    await sitzung.execute(
        delete(SpielrechtSpiel).where(SpielrechtSpiel.mannschaft_id == gefunden.id)
    )
    await sitzung.delete(gefunden)
    await sitzung.flush()


# ── Spiele ────────────────────────────────────────────────────────────────


async def spiele(sitzung: AsyncSession, konto: uuid.UUID) -> list[SpielrechtSpiel]:
    ergebnis = await sitzung.execute(select(SpielrechtSpiel).where(SpielrechtSpiel.konto == konto))
    return list(ergebnis.scalars())


async def spiel(sitzung: AsyncSession, konto: uuid.UUID, spiel_id: uuid.UUID) -> SpielrechtSpiel:
    gefunden = await sitzung.get(SpielrechtSpiel, spiel_id)
    if gefunden is None or gefunden.konto != konto:
        raise dienst.SpielUnbekannt("Dieses Spiel gibt es nicht (mehr).")
    return gefunden


async def spiel_nach_kennung(
    sitzung: AsyncSession, mannschaft_id: uuid.UUID, kennung: str
) -> SpielrechtSpiel | None:
    ergebnis = await sitzung.execute(
        select(SpielrechtSpiel).where(
            SpielrechtSpiel.mannschaft_id == mannschaft_id, SpielrechtSpiel.kennung == kennung
        )
    )
    return ergebnis.scalar_one_or_none()


async def spiel_anlegen(
    sitzung: AsyncSession,
    konto: uuid.UUID,
    mannschaft_id: uuid.UUID,
    kennung: str,
    daten: dict[str, Any],
) -> SpielrechtSpiel:
    neu = SpielrechtSpiel(konto=konto, mannschaft_id=mannschaft_id, kennung=kennung, daten=daten)
    sitzung.add(neu)
    await sitzung.flush()
    await sitzung.refresh(neu)
    return neu


async def spiele_zusammenfuehren(
    sitzung: AsyncSession, konto: uuid.UUID, mannschaft_id: uuid.UUID, neue: list[dict[str, Any]]
) -> None:
    """Neue dazu, bekannte auffrischen - geloescht wird nichts. Ein Spiel, das
    von Hand dazukam oder schon geprueft wurde, soll nicht verschwinden, nur
    weil DFBnet es heute nicht mehr listet."""
    for daten in neue:
        kennung = str(daten["kennung"])
        vorhanden = await spiel_nach_kennung(sitzung, mannschaft_id, kennung)
        if vorhanden is None:
            sitzung.add(
                SpielrechtSpiel(
                    konto=konto, mannschaft_id=mannschaft_id, kennung=kennung, daten=daten
                )
            )
        else:
            vorhanden.daten = {**vorhanden.daten, **daten}
    await sitzung.flush()


async def ergebnis_speichern(
    sitzung: AsyncSession, gefunden: SpielrechtSpiel, daten: dict[str, Any], roh: dict[str, Any]
) -> None:
    gefunden.daten = {**gefunden.daten, **daten}
    gefunden.ergebnis = roh
    gefunden.geprueft = dt.datetime.now(dt.UTC)
    await sitzung.flush()


async def gegner(sitzung: AsyncSession, konto: uuid.UUID) -> dict[uuid.UUID, SpielrechtGegner]:
    """Die Gegenpruefungen eines Kontos, je Spiel."""
    ergebnis = await sitzung.execute(
        select(SpielrechtGegner).where(SpielrechtGegner.konto == konto)
    )
    return {g.spiel_id: g for g in ergebnis.scalars()}


async def gegner_speichern(
    sitzung: AsyncSession, spiel: SpielrechtSpiel, roh: dict[str, Any]
) -> None:
    await sitzung.merge(
        SpielrechtGegner(
            spiel_id=spiel.id, konto=spiel.konto, ergebnis=roh, geprueft=dt.datetime.now(dt.UTC)
        )
    )
    await sitzung.flush()


async def spiel_loeschen(sitzung: AsyncSession, gefunden: SpielrechtSpiel) -> None:
    await sitzung.delete(gefunden)
    await sitzung.flush()


# ── Auftraege ─────────────────────────────────────────────────────────────


async def offener_auftrag(
    sitzung: AsyncSession, konto: uuid.UUID | None
) -> SpielrechtAuftrag | None:
    """Der aelteste offene Auftrag der Pruefung eines Kontos - oder, fuer den
    Pruefdienst, jeder."""
    abfrage = select(SpielrechtAuftrag).where(SpielrechtAuftrag.zustand.in_(dienst.OFFEN))
    if konto is not None:
        abfrage = abfrage.where(
            SpielrechtAuftrag.konto == konto,
            SpielrechtAuftrag.art.not_in(dienst.ARTEN_DES_PLANERS),
        )
    ergebnis = await sitzung.execute(abfrage.order_by(SpielrechtAuftrag.angelegt).limit(1))
    return ergebnis.scalar_one_or_none()


async def letzter_auftrag(sitzung: AsyncSession, konto: uuid.UUID) -> SpielrechtAuftrag | None:
    ergebnis = await sitzung.execute(
        select(SpielrechtAuftrag)
        .where(
            SpielrechtAuftrag.konto == konto,
            SpielrechtAuftrag.art.not_in(dienst.ARTEN_DES_PLANERS),
        )
        .order_by(SpielrechtAuftrag.angelegt.desc())
        .limit(1)
    )
    return ergebnis.scalar_one_or_none()


async def auftrag_anlegen(
    sitzung: AsyncSession,
    konto: uuid.UUID,
    art: str,
    mannschaft_id: uuid.UUID,
    spiel_id: uuid.UUID | None,
    angaben: dict[str, Any],
) -> SpielrechtAuftrag:
    auftrag = SpielrechtAuftrag(
        konto=konto,
        art=art,
        mannschaft_id=mannschaft_id,
        spiel_id=spiel_id,
        angaben=angaben,
        zustand="angefordert",
        schritt="Wartet auf den Prüfdienst",
    )
    sitzung.add(auftrag)
    await sitzung.flush()
    await sitzung.refresh(auftrag)
    return auftrag


async def auftrag(
    sitzung: AsyncSession, konto: uuid.UUID | None, auftrag_id: uuid.UUID
) -> SpielrechtAuftrag:
    gefunden = await sitzung.get(SpielrechtAuftrag, auftrag_id)
    if gefunden is None or (konto is not None and gefunden.konto != konto):
        raise dienst.AuftragUnbekannt("Diesen Auftrag gibt es nicht.")
    return gefunden


async def kader_auftraege(
    sitzung: AsyncSession, konto: uuid.UUID
) -> dict[uuid.UUID, SpielrechtAuftrag]:
    """Je Mannschaft der letzte Abruf ihrer Spielerliste."""
    ergebnis = await sitzung.execute(
        select(SpielrechtAuftrag)
        .where(SpielrechtAuftrag.konto == konto, SpielrechtAuftrag.art == "kader")
        .order_by(SpielrechtAuftrag.angelegt)
    )
    return {a.mannschaft_id: a for a in ergebnis.scalars()}


async def simulationen_loeschen(
    sitzung: AsyncSession, konto: uuid.UUID, auftrag_id: uuid.UUID | None = None
) -> None:
    """Eine - oder alle eines Kontos."""
    abfrage = delete(SpielrechtAuftrag).where(
        SpielrechtAuftrag.konto == konto, SpielrechtAuftrag.art == "simulation"
    )
    if auftrag_id is not None:
        abfrage = abfrage.where(SpielrechtAuftrag.id == auftrag_id)
    geloescht = await sitzung.execute(abfrage.returning(SpielrechtAuftrag.id))
    for id_ in geloescht.scalars():
        SIMULATIONEN.pop(id_, None)


async def speichern(sitzung: AsyncSession, objekt: Any) -> None:
    await sitzung.flush()
    await sitzung.refresh(objekt)


# ── Kaderplaner ───────────────────────────────────────────────────────────

#: Was beim Vorausrechnen herauskam, bis die Seite es abgeholt hat. Nur im
#: Speicher des Prozesses: gespeichert wird eine Simulation nicht.
SIMULATIONEN: dict[uuid.UUID, dict[str, Any]] = {}


async def kader(sitzung: AsyncSession, konto: uuid.UUID) -> dict[uuid.UUID, SpielrechtKader]:
    """Die Spielerlisten eines Kontos, je Mannschaft."""
    ergebnis = await sitzung.execute(select(SpielrechtKader).where(SpielrechtKader.konto == konto))
    return {k.mannschaft_id: k for k in ergebnis.scalars()}


async def kader_speichern(
    sitzung: AsyncSession, gefunden: SpielrechtMannschaft, daten: dict[str, Any]
) -> None:
    await sitzung.merge(
        SpielrechtKader(
            mannschaft_id=gefunden.id,
            konto=gefunden.konto,
            daten=daten,
            geholt=dt.datetime.now(dt.UTC),
        )
    )
    await sitzung.flush()


# ── Umgebung und Pruefdienst ──────────────────────────────────────────────


def dienstkonto() -> str:
    return dienst.dienstkonto_aus(os.environ)


def schluessel() -> bytes:
    return dienst.schluessel_aus(os.environ)


class _Pruefdienst:
    """Wann er zuletzt da war und ob er gerade auf Arbeit wartet. Im Speicher
    des Prozesses - das Gateway laeuft mit einem Worker."""

    def __init__(self) -> None:
        self.zuletzt: dt.datetime | None = None
        self.wartet = 0
        #: Beim Start ja: was vor einem Neustart angefordert wurde, soll nicht
        #: erst nach dem Warten kommen.
        self.vielleicht_arbeit = True


PRUEFDIENST = _Pruefdienst()


def pruefdienst_gesehen() -> None:
    PRUEFDIENST.zuletzt = dt.datetime.now(dt.UTC)


def arbeit_da() -> None:
    PRUEFDIENST.vielleicht_arbeit = True
