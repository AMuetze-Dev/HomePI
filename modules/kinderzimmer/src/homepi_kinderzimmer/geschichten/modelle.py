"""Tabellen der Geschichten."""

from __future__ import annotations

import datetime as dt
import uuid
from typing import Any

from homepi_core import Base, ZeitstempelMixin
from sqlalchemy import Boolean, DateTime, ForeignKey, Integer, LargeBinary, String, Text
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, deferred, mapped_column


class Geschichte(Base, ZeitstempelMixin):
    __tablename__ = "kinderzimmer_geschichten"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)

    # Der Auftrag. Das Alter steht fest, sobald er erteilt ist: Eine
    # Geschichte fuer sechs Monate bleibt eine fuer sechs Monate.
    thema: Mapped[str] = mapped_column(String(80), nullable=False)
    art: Mapped[str] = mapped_column(String(20), nullable=False)
    laenge_min: Mapped[int] = mapped_column(Integer, nullable=False)
    alter_monate: Mapped[int] = mapped_column(Integer, nullable=False)
    stimme: Mapped[str] = mapped_column(String(1), nullable=False)

    titel: Mapped[str | None] = mapped_column(String(120))
    text: Mapped[str | None] = mapped_column(Text)
    botschaft: Mapped[str | None] = mapped_column(Text)
    tatsachen: Mapped[list[str]] = mapped_column(JSONB, nullable=False, default=list)

    zustand: Mapped[str] = mapped_column(String(20), nullable=False)
    fehler: Mapped[str | None] = mapped_column(Text)
    berichte: Mapped[list[dict[str, Any]]] = mapped_column(JSONB, nullable=False, default=list)
    geprueft: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    ueberarbeitungen: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    von_hand: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    freigegeben_am: Mapped[dt.datetime | None] = mapped_column(DateTime(timezone=True))

    # deferred: Listen brauchen den Ton nicht - siehe Aufnahme.daten.
    ton: Mapped[bytes | None] = deferred(mapped_column(LargeBinary))
    dauer_ms: Mapped[int | None] = mapped_column(Integer)


class Lesung(Base, ZeitstempelMixin):
    """Jemand aus der Familie hat die Geschichte vorgelesen."""

    __tablename__ = "kinderzimmer_geschichten_lesungen"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    geschichte_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("kinderzimmer_geschichten.id", ondelete="CASCADE"), nullable=False, index=True
    )
    vorleser: Mapped[str] = mapped_column(String(40), nullable=False)
    dauer_ms: Mapped[int] = mapped_column(Integer, nullable=False)
    ton: Mapped[bytes] = deferred(mapped_column(LargeBinary, nullable=False))


class GeschichteneinstellungenZeile(Base, ZeitstempelMixin):
    """Genau eine Zeile: das Geburtsdatum.

    Nicht in ``kinderzimmer_einstellungen``: Die gehen ans Geraet, und das
    Geburtsdatum hat dort nichts zu suchen.
    """

    __tablename__ = "kinderzimmer_geschichten_einstellungen"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, default=1)
    werte: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False)


class Stimmprobe(Base, ZeitstempelMixin):
    """Eine Google-Stimme mit dem Probesatz, einmal geholt."""

    __tablename__ = "kinderzimmer_stimmproben"

    google: Mapped[str] = mapped_column(String(40), primary_key=True)
    ton: Mapped[bytes] = mapped_column(LargeBinary, nullable=False)


class Abend(Base, ZeitstempelMixin):
    """Die Geschichte fuer heute Abend: Sie spielt die Figur "Gute Nacht".

    Genau eine Zeile. Geht die Geschichte oder die gewaehlte Lesung, geht die
    Auswahl mit. Pruefsumme und Groesse stehen hier, damit nicht jedes Manifest
    einige Megabyte Ton durchrechnen muss - stimmt die Groesse nicht mehr,
    wurde neu vertont, und es wird neu gerechnet.
    """

    __tablename__ = "kinderzimmer_abend"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, default=1)
    geschichte_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("kinderzimmer_geschichten.id", ondelete="CASCADE"), nullable=False
    )
    #: Leer: die KI-Stimme liest.
    lesung_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("kinderzimmer_geschichten_lesungen.id", ondelete="CASCADE")
    )
    sha256: Mapped[str | None] = mapped_column(String(64))
    groesse: Mapped[int | None] = mapped_column("bytes", Integer)
