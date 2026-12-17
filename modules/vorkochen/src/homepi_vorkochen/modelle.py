"""Tabellen des Vorkochens.

Naehrwerte aus dem BLS stehen nicht hier, sondern liegen dem Modul bei
(``naehrstoffe.bls``). Hier stehen nur eigene: von Open Food Facts oder von
der Packung abgetippt.

Rezepte halten Zutaten und Schritte als JSON: Sie werden immer ganz gelesen
und ganz geschrieben, und niemand fragt nach "allen Rezepten mit 200 g Reis".
"""

from __future__ import annotations

import datetime as dt
import uuid
from decimal import Decimal
from typing import Any

from homepi_core import Base, ZeitstempelMixin
from sqlalchemy import JSON, Boolean, Date, DateTime, Float, Integer, Numeric, String, Text
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column


class EigenesLebensmittel(Base, ZeitstempelMixin):
    __tablename__ = "vorkochen_lebensmittel"

    #: "off:<EAN>" oder "hand:<uuid>". BLS-Codes stehen nie hier.
    code: Mapped[str] = mapped_column(String(40), primary_key=True)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    kcal: Mapped[float] = mapped_column(Float, nullable=False)
    eiweiss: Mapped[float] = mapped_column(Float, nullable=False)
    fett: Mapped[float] = mapped_column(Float, nullable=False)
    kh: Mapped[float] = mapped_column(Float, nullable=False)


class ZutatZeile(Base, ZeitstempelMixin):
    __tablename__ = "vorkochen_zutaten"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    name: Mapped[str] = mapped_column(String(80), nullable=False)
    #: ``naehrstoffe.schluessel(name)`` - so findet die KI eine Zutat wieder.
    schluessel: Mapped[str] = mapped_column(String(80), nullable=False, unique=True)
    lebensmittel: Mapped[str | None] = mapped_column(String(40))
    #: Von Hand bestaetigt? Sonst ist die Zuordnung eine Schaetzung.
    geprueft: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    packung_g: Mapped[int | None] = mapped_column(Integer)
    packung_preis: Mapped[Decimal | None] = mapped_column(Numeric(10, 2))
    preis_netto: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    vorrat: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)


class RezeptZeile(Base, ZeitstempelMixin):
    __tablename__ = "vorkochen_rezepte"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    art: Mapped[str] = mapped_column(String(20), nullable=False)
    kueche: Mapped[str] = mapped_column(String(40), nullable=False, default="gemischt")
    beschreibung: Mapped[str] = mapped_column(Text, nullable=False, default="")
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="neu")
    portionen: Mapped[int] = mapped_column(Integer, nullable=False)
    ertrag_faktor: Mapped[float] = mapped_column(Float, nullable=False, default=1.0)
    #: [{"zutat": uuid, "gramm": float}]
    zutaten: Mapped[list[dict[str, Any]]] = mapped_column(JSON, nullable=False, default=list)
    #: [{"text", "geraet", "aktiv_min", "passiv_min", "temperatur"}]
    schritte: Mapped[list[dict[str, Any]]] = mapped_column(JSON, nullable=False, default=list)
    #: "ki" oder "hand"
    herkunft: Mapped[str] = mapped_column(String(10), nullable=False, default="hand")
    #: [{"gut": bool, "von": str, "am": iso}]
    bewertungen: Mapped[list[dict[str, Any]]] = mapped_column(JSON, nullable=False, default=list)


class PlanZeile(Base, ZeitstempelMixin):
    """Eine Woche, benannt nach ihrem Kochtag."""

    __tablename__ = "vorkochen_plaene"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    kochtag: Mapped[dt.date] = mapped_column(Date, nullable=False, unique=True)
    #: "entwurf", "eingekauft", "gekocht"
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="entwurf")
    zufall: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    #: Weggetauschte Rezepte.
    ohne: Mapped[list[str]] = mapped_column(JSON, nullable=False, default=list)
    #: Der Plan, wie er auf die Einkaufsliste ging. Davor wird er jedes Mal neu
    #: gerechnet; danach gilt er fest, auch wenn sich die Bibliothek aendert.
    inhalt: Mapped[dict[str, Any] | None] = mapped_column(JSON)
    #: Rezept -> gewogenes Gewicht in Gramm, nach dem Kochen.
    gewogen: Mapped[dict[str, float]] = mapped_column(JSON, nullable=False, default=dict)
    #: Wo die Kochanzeige stand, fuer alle Geraete gleich.
    schritt: Mapped[int] = mapped_column(Integer, nullable=False, default=0)


class AuftragZeile(Base, ZeitstempelMixin):
    """Neue Ideen von Gemini, eine nach der anderen."""

    __tablename__ = "vorkochen_auftraege"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    #: [{"art": str, "anzahl": int}]
    wuensche: Mapped[list[dict[str, Any]]] = mapped_column(JSON, nullable=False)
    freitext: Mapped[str] = mapped_column(Text, nullable=False, default="")
    #: "wartet", "arbeitet", "fertig", "gescheitert"
    zustand: Mapped[str] = mapped_column(String(20), nullable=False, default="wartet")
    fehler: Mapped[str | None] = mapped_column(Text)
    #: Von selbst angelegt, damit immer etwas zum Probieren da ist.
    selbst: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    ergebnis: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    fertig_am: Mapped[dt.datetime | None] = mapped_column(DateTime(timezone=True))


class EinstellungenZeile(Base, ZeitstempelMixin):
    __tablename__ = "vorkochen_einstellungen"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, default=1)
    werte: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)
