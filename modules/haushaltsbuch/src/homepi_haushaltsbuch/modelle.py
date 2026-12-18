"""Die Tabellen. Das Gateway legt sie beim Start an (DB_SCHEMA_ANLEGEN).

Vier Stueck, und jede steht fuer eine Frage, die der Haushalt stellt:
wer teilt (Person), wo liegt das Geld (Konto), wofuer geht es weg
(Kategorie), und was genau passiert jeden Monat (Posten).
"""

from __future__ import annotations

import datetime as dt
import uuid
from decimal import Decimal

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
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship


class Person(Base, ZeitstempelMixin):
    """Wer am Haushalt beteiligt ist.

    Bewusst nicht der angemeldete Benutzer: wer die Zahlen pflegt, und wer
    sich die Miete teilt, ist nicht dieselbe Frage. Ein Haushalt laesst sich
    sonst nicht fuehren, solange nicht beide ein Konto auf dem Pi haben.
    """

    __tablename__ = "haushaltsbuch_personen"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    name: Mapped[str] = mapped_column(String(80), nullable=False, unique=True)
    reihenfolge: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    # Was liegen bleibt, bevor angelegt wird. Ohne diesen Puffer raeumte ein
    # Anlageposten das Konto jeden Monat bis auf den Cent leer.
    sockel: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False, default=Decimal("0"))


class Kategorie(Base, ZeitstempelMixin):
    __tablename__ = "haushaltsbuch_kategorien"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    name: Mapped[str] = mapped_column(String(80), nullable=False, unique=True)
    # Trennt Ruecklage und Anlage vom Verbrauch. Ohne diese Spalte waere die
    # Sparquote nur zu raten.
    zaehlt_als_sparen: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    reihenfolge: Mapped[int] = mapped_column(Integer, nullable=False, default=0)


class Konto(Base, ZeitstempelMixin):
    __tablename__ = "haushaltsbuch_konten"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    name: Mapped[str] = mapped_column(String(80), nullable=False, unique=True)
    art: Mapped[str] = mapped_column(String(20), nullable=False, default="verbrauch")
    # NULL heisst gemeinschaftlich. Kein eigenes Kennzeichen daneben: zwei
    # Spalten fuer eine Aussage laufen irgendwann auseinander.
    #
    # RESTRICT statt CASCADE: wer eine Person loescht, soll ihre Konten
    # vorher sehen und entscheiden - nicht hinterher suchen.
    inhaber_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("haushaltsbuch_personen.id", ondelete="RESTRICT"),
        nullable=True,
        index=True,
    )
    notiz: Mapped[str] = mapped_column(String(200), nullable=False, default="")
    reihenfolge: Mapped[int] = mapped_column(Integer, nullable=False, default=0)


class Posten(Base, ZeitstempelMixin):
    """Eine wiederkehrende Buchung - Einnahme oder Ausgabe.

    ``betrag`` ist immer das, was die Bank abbucht. Was monatlich
    zurueckzulegen ist, steht nirgends: es wird gerechnet. Zwei Zahlen fuer
    denselben Sachverhalt waeren der sichere Weg, dass eine davon falsch ist.
    """

    __tablename__ = "haushaltsbuch_posten"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    name: Mapped[str] = mapped_column(String(80), nullable=False)
    art: Mapped[str] = mapped_column(String(10), nullable=False, default="ausgabe")
    # Numeric, nicht Float: 0,1 + 0,2 soll 0,3 sein.
    betrag: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False, default=Decimal("0"))
    intervall_monate: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    faelligkeitsmonat: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    abbuchungstag: Mapped[int | None] = mapped_column(Integer, nullable=True, default=None)
    konto_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("haushaltsbuch_konten.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    # SET NULL: eine geloeschte Kategorie darf keinen Posten mitnehmen. Er
    # steht dann unter "Ohne Kategorie" und faellt dort auf.
    kategorie_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("haushaltsbuch_kategorien.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    variabel: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    aktiv: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    # Gesetzt heisst: Dieser Posten hat keinen festen Betrag, sondern diesen
    # Anteil an dem, was seiner Person uebrig bleibt. `betrag` steht dann auf
    # null - die Zahl entsteht Monat fuer Monat neu (dienst.anlagebetraege).
    anlage_gewicht: Mapped[int | None] = mapped_column(Integer, nullable=True, default=None)

    # selectin, weil die Auswertung immer alle Anteile braucht: ohne sie
    # faellt je Posten eine eigene Abfrage an.
    anteile: Mapped[list[Anteil]] = relationship(
        cascade="all, delete-orphan", lazy="selectin", order_by="Anteil.person_id"
    )


class Anteil(Base):
    """Wie viel eines gemeinsamen Postens auf eine Person entfaellt.

    Gewicht statt Prozent - siehe schemas.Anteil.
    """

    __tablename__ = "haushaltsbuch_anteile"
    __table_args__ = (UniqueConstraint("posten_id", "person_id", name="uq_anteil_je_person"),)

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    posten_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("haushaltsbuch_posten.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    person_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("haushaltsbuch_personen.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    gewicht: Mapped[int] = mapped_column(Integer, nullable=False, default=1)


# ============================================================ Buchungen
#
# Fünf neue Tabellen, keine Änderung an den vier alten. `homepi schema
# anlegen` legt sie im Betrieb an; eine Migration ist dafür nicht nötig.


class Bankkonto(Base, ZeitstempelMixin):
    """Ein Konto, wie die Bank es kennt - mit IBAN und echtem Stand.

    Getrennt vom ``Konto`` des Plans: Der Plan kennt "Gemeinschaftskonto",
    die Bank kennt eine IBAN. Die Zuordnung ist eine Spalte, keine Annahme.
    """

    __tablename__ = "haushaltsbuch_bankkonten"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    name: Mapped[str] = mapped_column(String(80), nullable=False, unique=True)
    bank: Mapped[str] = mapped_column(String(40), nullable=False, default="")
    iban: Mapped[str] = mapped_column(String(34), nullable=False, default="", index=True)
    konto_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("haushaltsbuch_konten.id", ondelete="SET NULL"),
        nullable=True,
    )
    saldo: Mapped[Decimal | None] = mapped_column(Numeric(14, 2), nullable=True)
    saldo_am: Mapped[dt.date | None] = mapped_column(Date, nullable=True)


class Buchung(Base, ZeitstempelMixin):
    """Ein Umsatz, wie er auf dem Auszug steht. Wird nie geändert - nur zugeordnet."""

    __tablename__ = "haushaltsbuch_buchungen"
    __table_args__ = (
        # Derselbe Auszug zweimal eingelesen ergibt keine Dubletten.
        UniqueConstraint("bankkonto_id", "fingerabdruck", name="uq_buchung_je_konto"),
        Index("ix_buchung_konto_tag", "bankkonto_id", "tag"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    bankkonto_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("haushaltsbuch_bankkonten.id", ondelete="CASCADE"),
        nullable=False,
    )
    tag: Mapped[dt.date] = mapped_column(Date, nullable=False, index=True)
    betrag: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    name: Mapped[str] = mapped_column(String(140), nullable=False, default="")
    iban: Mapped[str] = mapped_column(String(34), nullable=False, default="")
    zweck: Mapped[str] = mapped_column(String(500), nullable=False, default="")
    glaeubiger_id: Mapped[str] = mapped_column(String(35), nullable=False, default="")
    mandat: Mapped[str] = mapped_column(String(35), nullable=False, default="")
    fingerabdruck: Mapped[str] = mapped_column(String(64), nullable=False)
    kategorie_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("haushaltsbuch_kategorien.id", ondelete="SET NULL"),
        nullable=True,
    )
    posten_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("haushaltsbuch_posten.id", ondelete="SET NULL"),
        nullable=True,
    )
    #: Warum sie dort steht - siehe schemas.Art.
    zuordnung: Mapped[str] = mapped_column(String(12), nullable=False, default="offen")
    #: datei heute, psd2 später.
    quelle: Mapped[str] = mapped_column(String(12), nullable=False, default="datei")


class Regel(Base, ZeitstempelMixin):
    __tablename__ = "haushaltsbuch_regeln"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    feld: Mapped[str] = mapped_column(String(12), nullable=False)
    muster: Mapped[str] = mapped_column(String(140), nullable=False)
    mandat: Mapped[str] = mapped_column(String(35), nullable=False, default="")
    # CASCADE: eine Regel auf einen gelöschten Posten hat nichts mehr zu sagen.
    kategorie_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("haushaltsbuch_kategorien.id", ondelete="CASCADE"),
        nullable=True,
    )
    posten_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("haushaltsbuch_posten.id", ondelete="CASCADE"),
        nullable=True,
    )


class Budget(Base, ZeitstempelMixin):
    """Was im Monat für eine Kategorie ausgegeben werden darf."""

    __tablename__ = "haushaltsbuch_budgets"

    kategorie_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("haushaltsbuch_kategorien.id", ondelete="CASCADE"),
        primary_key=True,
    )
    betrag: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)


class Ansicht(Base, ZeitstempelMixin):
    """Je Benutzer: einfach oder detailliert, mit oder ohne Zahlen.

    Am Benutzer und nicht am Gerät: Wer am Telefon "einfach" gewählt hat,
    will am Rechner nicht in der Statistik landen.
    """

    __tablename__ = "haushaltsbuch_ansichten"

    benutzer_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("benutzer.id", ondelete="CASCADE"), primary_key=True
    )
    ansicht: Mapped[str] = mapped_column(String(12), nullable=False, default="einfach")
    zahlen: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)


class IgnorierterVorschlag(Base, ZeitstempelMixin):
    """Ein Vorschlag, den jemand weggeklickt hat.

    Nur der Schlüssel - die Vorschläge selbst werden jedes Mal neu aus den
    Buchungen gerechnet. Ändert sich an den Belegen etwas Wesentliches,
    entsteht ein neuer Schlüssel, und der Vorschlag kommt wieder.
    """

    __tablename__ = "haushaltsbuch_vorschlaege_ignoriert"

    schluessel: Mapped[str] = mapped_column(String(40), primary_key=True)


# ============================================================ Bankabruf
#
# Drei neue Tabellen, wieder ohne Änderung an alten - `homepi schema anlegen`
# genügt. Die Zuordnung Bank-Konto -> Bankkonto steht deshalb in einer eigenen
# Tabelle statt als Spalte an ``Bankkonto``.


class BankApp(Base, ZeitstempelMixin):
    """Die Enable-Banking-App eines Benutzers.

    Je Person eine eigene: Enable Banking erlaubt den kostenlosen Zugang nur
    zu den eigenen Konten. Der private Schlüssel liegt verschlüsselt
    (HOMEPI_SCHLUESSEL aus der .env) und wird nie wieder ausgegeben.
    """

    __tablename__ = "haushaltsbuch_bankapps"

    benutzer_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("benutzer.id", ondelete="CASCADE"), primary_key=True
    )
    app_id: Mapped[str] = mapped_column(String(36), nullable=False)
    schluessel: Mapped[str] = mapped_column(Text, nullable=False)


class Bankzugang(Base, ZeitstempelMixin):
    """Eine Freigabe bei einer Bank - vom Anfragen bis zum Ablauf."""

    __tablename__ = "haushaltsbuch_bankzugaenge"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    #: Wer bei der Bank freigegeben hat. Nur dessen App kann abrufen.
    benutzer_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("benutzer.id", ondelete="CASCADE"), nullable=False
    )
    bank: Mapped[str] = mapped_column(String(80), nullable=False)
    land: Mapped[str] = mapped_column(String(2), nullable=False)
    #: Hash des ``state`` der offenen Anfrage; nach der Rückkehr leer.
    zustand_hash: Mapped[str | None] = mapped_column(String(64), nullable=True, index=True)
    angefragt: Mapped[dt.datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    sitzung_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    gueltig_bis: Mapped[dt.datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    letzter_abruf: Mapped[dt.datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    letzter_fehler: Mapped[str] = mapped_column(String(300), nullable=False, default="")


class Psd2Konto(Base, ZeitstempelMixin):
    """Ein Konto, wie Enable Banking es in einer Sitzung nennt (uid) - und wohin es gehört."""

    __tablename__ = "haushaltsbuch_psd2_konten"

    uid: Mapped[str] = mapped_column(String(64), primary_key=True)
    zugang_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("haushaltsbuch_bankzugaenge.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    bankkonto_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("haushaltsbuch_bankkonten.id", ondelete="CASCADE"),
        nullable=False,
    )
