"""Tabellen der Spiele.

Zwei Tabellen, beide neu - ``homepi schema anlegen`` legt sie ohne Migration an
(vor dem Ausrollen auf dem Pi, siehe docs/05-workflow.md).
"""

from __future__ import annotations

import datetime as dt
import uuid
from typing import Any

from homepi_core import Base, ZeitstempelMixin
from sqlalchemy import DateTime, ForeignKey, SmallInteger, String, func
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
