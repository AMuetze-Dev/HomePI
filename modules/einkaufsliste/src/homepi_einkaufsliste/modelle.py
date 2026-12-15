"""Tabellen dieses Artefakts.

Alle neu - ``homepi schema anlegen`` legt sie an, eine Migration braucht es
dafuer nicht.
"""

from __future__ import annotations

import uuid
from datetime import date, datetime
from decimal import Decimal

from homepi_core import Base, ZeitstempelMixin
from sqlalchemy import (
    JSON,
    Boolean,
    Date,
    DateTime,
    ForeignKey,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column


class Eintrag(Base, ZeitstempelMixin):
    """Eine Zeile der Liste.

    Je Feld ein ``*_stand``: wann es zuletzt geaendert wurde, nach der Uhr des
    Geraets. Damit entscheidet sich, welche Aenderung gilt, wenn ein Handy aus
    dem Funkloch nachtraeglich sendet - je Feld die juengste.
    """

    __tablename__ = "einkaufsliste_eintraege"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    text: Mapped[str] = mapped_column(String(100), nullable=False)
    anzahl: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    erledigt: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    text_stand: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    anzahl_stand: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    erledigt_stand: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class Begriff(Base, ZeitstempelMixin):
    """Ein Allgemeinbegriff mit Unterbegriffen und Ausschluessen.

    Entfernt wird nur markiert: sonst kaeme nach dem letzten geloeschten
    Begriff der Grundstock zurueck.
    """

    __tablename__ = "einkaufsliste_begriffe"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    name: Mapped[str] = mapped_column(String(60), nullable=False)
    schluessel: Mapped[str] = mapped_column(String(60), nullable=False, unique=True)
    unterbegriffe: Mapped[list[str]] = mapped_column(JSON, nullable=False, default=list)
    ausschluesse: Mapped[list[str]] = mapped_column(JSON, nullable=False, default=list)
    entfernt: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)


class Angebot(Base):
    """Ein Angebot aus dem Prospekt einer Kette, wie zuletzt abgerufen."""

    __tablename__ = "einkaufsliste_angebote"
    __table_args__ = (UniqueConstraint("kette", "kennung"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    kette: Mapped[str] = mapped_column(String(20), nullable=False, index=True)
    kennung: Mapped[str] = mapped_column(String(300), nullable=False)
    titel: Mapped[str] = mapped_column(String(300), nullable=False)
    marke: Mapped[str | None] = mapped_column(String(100))
    menge: Mapped[str] = mapped_column(String(300), nullable=False, default="")
    preis: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)
    streichpreis: Mapped[Decimal | None] = mapped_column(Numeric(10, 2))
    streichpreis_art: Mapped[str | None] = mapped_column(String(20))
    grundpreis: Mapped[Decimal | None] = mapped_column(Numeric(10, 2))
    grundeinheit: Mapped[str | None] = mapped_column(String(20))
    bedingung: Mapped[str | None] = mapped_column(String(40))
    gueltig_von: Mapped[date] = mapped_column(Date, nullable=False)
    gueltig_bis: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    bild: Mapped[str | None] = mapped_column(String(1000))
    link: Mapped[str | None] = mapped_column(String(1000))


class Abruf(Base):
    """Wie der letzte Abruf einer Kette ausging - eine Zeile je Kette."""

    __tablename__ = "einkaufsliste_abrufe"

    kette: Mapped[str] = mapped_column(String(20), primary_key=True)
    letzter_versuch: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    letzter_erfolg: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    anzahl: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    fehler: Mapped[str | None] = mapped_column(Text)


class Meldung(Base):
    """ "Dieses Angebot passt nicht zu diesem Begriff."

    Bis ein Verwalter bestaetigt, zaehlt die Zuordnung weiter. Danach ist das
    Paar (Begriff, Produkt) dauerhaft ausgeschlossen.
    """

    __tablename__ = "einkaufsliste_meldungen"
    __table_args__ = (UniqueConstraint("begriff_schluessel", "produkt_schluessel"),)

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    begriff: Mapped[str] = mapped_column(String(100), nullable=False)
    begriff_schluessel: Mapped[str] = mapped_column(String(100), nullable=False)
    produkt: Mapped[str] = mapped_column(String(300), nullable=False)
    produkt_schluessel: Mapped[str] = mapped_column(String(300), nullable=False)
    kette: Mapped[str] = mapped_column(String(20), nullable=False)
    #: offen, bestaetigt, abgelehnt
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="offen")
    gemeldet_von: Mapped[str] = mapped_column(String(100), nullable=False)
    gemeldet_am: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    entschieden_von: Mapped[str | None] = mapped_column(String(100))
    entschieden_am: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class AlexaArtikel(Base):
    """Ein Artikel der Alexa-Liste und der Eintrag, zu dem er gehoert.

    ``offen`` ist der Zustand beim letzten Abgleich: daran sieht der naechste,
    welche Seite sich geaendert hat.
    """

    __tablename__ = "einkaufsliste_alexa"

    uid: Mapped[str] = mapped_column(String(300), primary_key=True)
    #: Leer, wenn der Eintrag hier geloescht wurde - dann wird in Alexa abgehakt.
    eintrag_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("einkaufsliste_eintraege.id", ondelete="SET NULL"), index=True
    )
    offen: Mapped[bool] = mapped_column(Boolean, nullable=False)
    #: Gesendet, aber von Alexa noch nicht bestaetigt.
    gesendet: Mapped[bool | None] = mapped_column(Boolean)
    vermisst_seit: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class AlexaStand(Base):
    """Wie der letzte Abgleich ausging. Eine Zeile."""

    __tablename__ = "einkaufsliste_alexa_stand"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=False)
    letzter_versuch: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    letzter_erfolg: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    fehler: Mapped[str | None] = mapped_column(Text)
