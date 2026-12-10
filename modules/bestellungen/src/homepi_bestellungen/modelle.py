"""Tabellen dieses Artefakts.

Verkaeufer und Produkte werden nie geloescht, nur als entfernt markiert
(``entfernt_am``): sonst liesse sich eine alte Bestellung nicht mehr
nachvollziehen. Was bestellt wurde, steht ausserdem als Abschrift in der
Position - wird ein Produkt umbenannt, aendert das keine alte Bestellung.
"""

from __future__ import annotations

import datetime as dt
import uuid

from homepi_core import Base, ZeitstempelMixin
from sqlalchemy import (
    Boolean,
    Date,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    Text,
    text,
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .dienst import MAX_NAME, MAX_PACKUNG


class BestellVerkaeufer(Base, ZeitstempelMixin):
    __tablename__ = "bestellungen_verkaeufer"
    __table_args__ = (
        Index(
            "uq_bestellungen_verkaeufer_merkmal",
            "merkmal",
            unique=True,
            postgresql_where=text("entfernt_am IS NULL"),
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    name: Mapped[str] = mapped_column(String(MAX_NAME), nullable=False)
    #: Der Name ohne Gross/klein und Leerraum - so gibt es ihn nur einmal.
    merkmal: Mapped[str] = mapped_column(String(2 * MAX_NAME), nullable=False)
    reihenfolge: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    #: Kundennummer, Telefon und Zugangsdaten - nur verschluesselt.
    geheim: Mapped[str | None] = mapped_column(Text)
    entfernt_am: Mapped[dt.datetime | None] = mapped_column(DateTime(timezone=True))

    produkte: Mapped[list[BestellProdukt]] = relationship(
        order_by="BestellProdukt.reihenfolge", lazy="raise"
    )


class BestellProdukt(Base, ZeitstempelMixin):
    __tablename__ = "bestellungen_produkte"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    verkaeufer_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("bestellungen_verkaeufer.id"), nullable=False, index=True
    )
    name: Mapped[str] = mapped_column(String(MAX_NAME), nullable=False)
    packung: Mapped[str] = mapped_column(String(MAX_PACKUNG), nullable=False, default="")
    menge: Mapped[float] = mapped_column(Numeric(8, 2, asdecimal=False), nullable=False, default=0)
    reihenfolge: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    entfernt_am: Mapped[dt.datetime | None] = mapped_column(DateTime(timezone=True))


class Bestellung(Base, ZeitstempelMixin):
    """Entsteht mit dem PDF."""

    __tablename__ = "bestellungen_bestellungen"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    verkaeufer_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("bestellungen_verkaeufer.id"), nullable=False, index=True
    )
    verkaeufer_name: Mapped[str] = mapped_column(String(MAX_NAME), nullable=False)
    datum: Mapped[dt.date] = mapped_column(Date, nullable=False)
    #: Noch nicht zurueckgesetzt - ein weiteres PDF am selben Tag aendert sie.
    offen: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)

    positionen: Mapped[list[BestellPosition]] = relationship(
        order_by="BestellPosition.reihenfolge", cascade="all, delete-orphan", lazy="raise"
    )


class BestellPosition(Base):
    __tablename__ = "bestellungen_positionen"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    bestellung_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("bestellungen_bestellungen.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    produkt_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("bestellungen_produkte.id"), nullable=False
    )
    name: Mapped[str] = mapped_column(String(MAX_NAME), nullable=False)
    packung: Mapped[str] = mapped_column(String(MAX_PACKUNG), nullable=False)
    menge: Mapped[float] = mapped_column(Numeric(8, 2, asdecimal=False), nullable=False)
    reihenfolge: Mapped[int] = mapped_column(Integer, nullable=False)


class BestellEinfuehrung(Base):
    """Wer die Einfuehrung schon durchgeklickt hat."""

    __tablename__ = "bestellungen_einfuehrung"

    konto: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True)
    erledigt_am: Mapped[dt.datetime] = mapped_column(DateTime(timezone=True), nullable=False)
