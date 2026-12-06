"""Tabellen dieses Artefakts.

Alles gehoert einem Konto (`konto` = Benutzer-ID): jeder Schiedsrichter hat
seinen eigenen DFBnet-Zugang und sieht nur seine eigenen Spiele.

Quittungen werden **nicht** gespeichert - sie gehen als PDF hinaus und sonst
nirgends hin. Gespeichert ist nur, was aus DFBnet kam, und die
Strecken, damit dieselbe Route nicht jedes Mal neu gerechnet wird.
"""

from __future__ import annotations

import datetime as dt
import uuid
from typing import Any

from homepi_core import Base, ZeitstempelMixin
from sqlalchemy import DateTime, Integer, String, Text, UniqueConstraint
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column


class SchiriZugang(Base, ZeitstempelMixin):
    """Der DFBnet-Zugang eines Schiedsrichters. Das Passwort nur
    verschluesselt (Fernet, Schluessel aus der Umgebung des Gateways)."""

    __tablename__ = "schiedsrichter_zugaenge"

    konto: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True)
    benutzer: Mapped[str] = mapped_column(String(200), nullable=False)
    passwort: Mapped[str] = mapped_column(Text, nullable=False)
    #: Wann die Spielliste zuletzt vollstaendig aus DFBnet kam.
    spiele_geholt: Mapped[dt.datetime | None] = mapped_column(DateTime(timezone=True))


class SchiriAuftrag(Base, ZeitstempelMixin):
    """Was der Pruefdienst fuer ein Konto tun soll. Sein Gedaechtnis: stirbt
    der Container mitten im Lauf, steht hier, wie weit er kam."""

    __tablename__ = "schiedsrichter_auftraege"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    konto: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False, index=True)
    art: Mapped[str] = mapped_column(String(30), nullable=False, default="spiele")
    zustand: Mapped[str] = mapped_column(String(20), nullable=False, default="angefordert")
    schritt: Mapped[str] = mapped_column(String(200), nullable=False, default="")
    fortschritt: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    meldung: Mapped[str] = mapped_column(Text, nullable=False, default="")


class SchiriSpiel(Base, ZeitstempelMixin):
    """Ein Spiel aus "Eigene Daten", wie der Pruefdienst es gelesen hat."""

    __tablename__ = "schiedsrichter_spiele"
    __table_args__ = (UniqueConstraint("konto", "kennung"),)

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    konto: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False, index=True)
    kennung: Mapped[str] = mapped_column(String(100), nullable=False)
    daten: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False, default=dict)


class SchiriStrecke(Base, ZeitstempelMixin):
    """Eine gerechnete Strecke (Kfz-km, OePNV-Dauer und -Zonen) zwischen zwei
    Adressen."""

    __tablename__ = "schiedsrichter_strecken"
    __table_args__ = (UniqueConstraint("konto", "start", "ziel"),)

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    konto: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False, index=True)
    start: Mapped[str] = mapped_column(String(300), nullable=False)
    ziel: Mapped[str] = mapped_column(String(300), nullable=False)
    ergebnis: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False, default=dict)
