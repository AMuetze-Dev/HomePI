"""Tabellen dieses Artefakts.

Alles gehoert einem Konto (`konto` = Benutzer-ID). Ein Trainer sieht nur
seinen Zugang, seine Mannschaften und deren Spiele - und eine Mannschaft ist
die Trennlinie darunter: wer zwei betreut, hat zwei Saetze hoeherer
Mannschaften, zwei Spiellisten, zwei Ergebnislisten.

Gespeichert wird von einer Aufstellung nur, was die Antwort braucht: Name,
Passnummer, Trikot, Startelf oder Bank. Vom Gegner nur, was ein Befund nennt.
Von der eigenen Spielerliste (Kaderplaner) auch das Geburtsdatum - ohne das
gibt es keine U23. Keine Fotos.
"""

from __future__ import annotations

import datetime as dt
import uuid
from typing import Any

from homepi_core import Base, ZeitstempelMixin
from sqlalchemy import Boolean, DateTime, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column


class SpielrechtZugang(Base, ZeitstempelMixin):
    """Der DFBnet-Zugang eines Trainers. Das Passwort nur verschluesselt."""

    __tablename__ = "spielrecht_zugaenge"

    konto: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True)
    benutzer: Mapped[str] = mapped_column(String(200), nullable=False)
    passwort: Mapped[str] = mapped_column(Text, nullable=False)


class SpielrechtMannschaft(Base, ZeitstempelMixin):
    """Eine Mannschaft, fuer die ein Trainer prueft."""

    __tablename__ = "spielrecht_mannschaften"
    __table_args__ = (UniqueConstraint("konto", "name"),)

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    konto: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False, index=True)
    #: So, wie DFBnet sie schreibt - daran wird sie im Spielbericht gefunden.
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    altersklasse: Mapped[str] = mapped_column(String(30), nullable=False, default="herren")
    #: Spieltage der Staffel - fuer die letzten vier nach § 68 (2) c).
    spieltage: Mapped[int | None] = mapped_column(Integer)
    #: Hoehere Mannschaften desselben Vereins, § 68.
    hoehere: Mapped[list[str]] = mapped_column(JSONB, nullable=False, default=list)
    #: Erst bestaetigt gelten sie. Vorher schliesst das Regelwerk aus Namen.
    hoehere_bestaetigt: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    #: Was der Pruefdienst aus den Einsaetzen der Spieler vorschlaegt.
    vorschlag: Mapped[list[str]] = mapped_column(JSONB, nullable=False, default=list)


class SpielrechtSpiel(Base, ZeitstempelMixin):
    """Ein Spiel einer Mannschaft, samt letzter Pruefung."""

    __tablename__ = "spielrecht_spiele"
    __table_args__ = (UniqueConstraint("mannschaft_id", "kennung"),)

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    konto: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False, index=True)
    mannschaft_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("spielrecht_mannschaften.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    #: DFBnet-Kennung des Spielberichts.
    kennung: Mapped[str] = mapped_column(String(60), nullable=False)
    #: heim, gast, datum, uhrzeit, spieltag, spielklasse, wettbewerb
    daten: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False, default=dict)
    #: Die letzte Pruefung, roh wie vom Pruefdienst. Ausgewertet wird beim Lesen.
    ergebnis: Mapped[dict[str, Any] | None] = mapped_column(JSONB)
    geprueft: Mapped[dt.datetime | None] = mapped_column(DateTime(timezone=True))


class SpielrechtGegner(Base, ZeitstempelMixin):
    """Die letzte Gegenpruefung zu einem Spiel: nur Befunde, keine Aufstellung.
    Es sind Spieler eines fremden Vereins - mit dem Spiel verschwinden sie."""

    __tablename__ = "spielrecht_gegner"

    spiel_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("spielrecht_spiele.id", ondelete="CASCADE"),
        primary_key=True,
    )
    konto: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False, index=True)
    ergebnis: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False)
    geprueft: Mapped[dt.datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class SpielrechtKader(Base, ZeitstempelMixin):
    """Die Spielberechtigungsliste einer Mannschaft samt Einsaetzen, fuer den
    Kaderplaner. Verschwindet mit der Mannschaft."""

    __tablename__ = "spielrecht_kader"

    mannschaft_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("spielrecht_mannschaften.id", ondelete="CASCADE"),
        primary_key=True,
    )
    konto: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False, index=True)
    #: Wie vom Pruefdienst: kennung, datum, wappen, spieler, spiele.
    daten: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False)
    geholt: Mapped[dt.datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class SpielrechtAuftrag(Base, ZeitstempelMixin):
    """Was der Pruefdienst tun soll: Spiele oder die Spielerliste holen, eine
    Aufstellung oder den Gegner pruefen, Einsaetze vorausrechnen."""

    __tablename__ = "spielrecht_auftraege"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    konto: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False, index=True)
    #: "spiele", "pruefung", "gegner", "kader" oder "simulation"
    art: Mapped[str] = mapped_column(String(20), nullable=False)
    mannschaft_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False)
    spiel_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True))
    #: Eingefroren beim Anlegen: was geprueft wird, aendert sich nicht mehr,
    #: wenn der Trainer waehrenddessen die Mannschaft bearbeitet.
    angaben: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False, default=dict)
    zustand: Mapped[str] = mapped_column(String(20), nullable=False, default="angefordert")
    schritt: Mapped[str] = mapped_column(String(200), nullable=False, default="")
    fortschritt: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    meldung: Mapped[str] = mapped_column(Text, nullable=False, default="")
