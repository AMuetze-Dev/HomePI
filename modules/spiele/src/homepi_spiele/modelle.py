"""Tabellen der Spiele.

Fuenf Tabellen - ``homepi schema anlegen`` legt fehlende ohne Migration an
(vor dem Ausrollen auf dem Pi, siehe docs/05-workflow.md). Platz 3 und 4
(2 gegen 2) stehen in einer eigenen Tabelle, damit ``spiele_tische`` keine
neue Spalte braucht.
"""

from __future__ import annotations

import datetime as dt
import uuid
from typing import Any

from homepi_core import Base, ZeitstempelMixin
from sqlalchemy import (
    Date,
    DateTime,
    ForeignKey,
    SmallInteger,
    String,
    UniqueConstraint,
    func,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column


def _id() -> Mapped[uuid.UUID]:
    return mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)


class Tisch(Base, ZeitstempelMixin):
    """Ein Abend: Code, zwei Plaetze, hoechstens eine laufende Partie.

    Wer sitzt, hat ein Token im Cookie; hier steht nur sein Hash. Die Partie
    ist der Zustand des Spiels als JSON (``dienst.Partie``) - mit allem, was
    verdeckt ist. Sie verlaesst den Server nur als Sicht.
    """

    __tablename__ = "spiele_tische"

    id: Mapped[uuid.UUID] = _id()
    code: Mapped[str] = mapped_column(String(8), nullable=False, unique=True)
    name1: Mapped[str | None] = mapped_column(String(30), nullable=True)
    name2: Mapped[str | None] = mapped_column(String(30), nullable=True)
    token1: Mapped[str | None] = mapped_column(String(64), nullable=True)
    token2: Mapped[str | None] = mapped_column(String(64), nullable=True)
    gesehen1: Mapped[dt.datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    gesehen2: Mapped[dt.datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    partie: Mapped[dict[str, Any] | None] = mapped_column(JSONB, nullable=True)


class Platz(Base):
    """Platz 3 oder 4 eines Tisches - fuer Spiele zu viert. Platz 1 und 2
    stehen beim Tisch selbst."""

    __tablename__ = "spiele_plaetze"
    __table_args__ = (UniqueConstraint("tisch_id", "nummer"),)

    id: Mapped[uuid.UUID] = _id()
    tisch_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("spiele_tische.id", ondelete="CASCADE"), nullable=False, index=True
    )
    nummer: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    name: Mapped[str] = mapped_column(String(30), nullable=False)
    token: Mapped[str] = mapped_column(String(64), nullable=False)
    gesehen: Mapped[dt.datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class Ablage(Base):
    """Eine beendete Partie - fuer die Bilanz zwischen zwei Namen ueber alle
    Abende. Bleibt, wenn der Tisch aufgeraeumt wird."""

    __tablename__ = "spiele_partien"

    id: Mapped[uuid.UUID] = _id()
    tisch_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("spiele_tische.id", ondelete="SET NULL"), nullable=True
    )
    spiel: Mapped[str] = mapped_column(String(20), nullable=False)
    name1: Mapped[str] = mapped_column(String(30), nullable=False)
    name2: Mapped[str] = mapped_column(String(30), nullable=False)
    #: 1 oder 2; leer heisst unentschieden.
    gewinner: Mapped[int | None] = mapped_column(SmallInteger, nullable=True)
    grund: Mapped[str] = mapped_column(String(100), nullable=False, default="")
    beendet: Mapped[dt.datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class Tagesteil(Base):
    """Was jemand von einem Spiel des Tages gespielt hat - unter seinem Namen,
    damit er es mittags allein spielen und abends am Tisch vergleichen kann.
    Der Name steht kleingeschrieben: „Lisa" und „lisa" sind dieselbe."""

    __tablename__ = "spiele_tagesteile"

    datum: Mapped[dt.date] = mapped_column(Date, primary_key=True)
    spiel: Mapped[str] = mapped_column(String(20), primary_key=True)
    name: Mapped[str] = mapped_column(String(30), primary_key=True)
    teil: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False)
    geaendert: Mapped[dt.datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )


class Tagesfrage(Base):
    """Die Fragen für das Quiz eines Tages, von Gemini auf Vorrat erzeugt.

    Einmal im Monat wird für die nächsten Wochen nachgelegt; was hier fehlt,
    kommt beim Spielen aus dem eingebauten Vorrat.
    """

    __tablename__ = "spiele_tagesfragen"

    datum: Mapped[dt.date] = mapped_column(Date, primary_key=True)
    fragen: Mapped[list[dict[str, Any]]] = mapped_column(JSONB, nullable=False)
    erzeugt: Mapped[dt.datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
