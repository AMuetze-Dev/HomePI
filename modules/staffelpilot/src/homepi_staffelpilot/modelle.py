"""Die Tabellen. Das Gateway legt sie beim Start an (DB_SCHEMA_ANLEGEN)."""

from __future__ import annotations

import datetime as dt
import uuid

from homepi_core import Base, ZeitstempelMixin
from sqlalchemy import (
    Boolean,
    Date,
    DateTime,
    ForeignKey,
    Integer,
    LargeBinary,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship


class Staffel(Base, ZeitstempelMixin):
    __tablename__ = "staffelpilot_staffeln"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    # Nicht eindeutig: jeder hat seine eigenen Staffeln, und zwei duerfen
    # gleich heissen. Dass jemand denselben Namen nicht zweimal vergibt, prueft
    # `speicher.staffel_anlegen`.
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    altersklasse: Mapped[str] = mapped_column(String(20), nullable=False)
    # Die Spielklasse, wie sie in DFBnet heisst -- "1.Kreisklasse". Sie ist
    # nicht eindeutig: dieselbe Klasse gibt es fuer Herren und fuer Ue35.
    spielklasse: Mapped[str] = mapped_column(String(120), nullable=False)
    saison: Mapped[str] = mapped_column(String(10), nullable=False, default="")
    # Wie viele Spieltage die Saison hat. 0 heisst *nicht bekannt* und nicht
    # "keine": an den letzten vier Spieltagen faellt die U23-Ausnahme nach
    # Paragraf 68 (2) c) weg, und ohne diese Zahl laesst sie sich nicht
    # aufheben. Die Regel sagt das dann selbst, statt still weiterzurechnen.
    spieltage: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    # Welches Sportgericht fuer diese Staffel zustaendig ist -- **wortgleich
    # mit der Auswahl in DFBnet**, denn genau dort wird es als Beschriftung
    # gewaehlt ("Sportgericht Stadtverband Fussball Dresden e.V.").
    #
    # An der Staffel und nicht in den Einstellungen: ein Staffelleiter kann
    # Staffeln in zwei Gebieten fuehren, und dann ist es nicht dasselbe
    # Gericht. Leer heisst: kein Fall anlegbar -- und das sagt die
    # Fallanlage, statt vor einem falschen Gericht eines zu eroeffnen.
    sportgericht: Mapped[str] = mapped_column(String(200), nullable=False, default="")
    # Die Nummer, unter der DFBnet diese Staffel fuehrt ("633203").
    #
    # Das einzig Stabile an einer Staffel: die Bezeichnung traegt einen
    # Sponsornamen und wechselt mit ihm, die Spielklasse heisst in zwei Masken
    # verschieden. Ueber die Kennung findet ein zweiter Abgleich dieselbe
    # Staffel wieder, statt eine zweite anzulegen.
    #
    # Leer bei allem, was von Hand angelegt wurde -- deshalb nicht `unique`:
    # zwei leere waeren sonst ein Konflikt.
    dfbnet_kennung: Mapped[str] = mapped_column(String(20), nullable=False, default="", index=True)
    aktiv: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)

    spiele: Mapped[list[Spielbericht]] = relationship(
        back_populates="staffel", cascade="all, delete-orphan"
    )


class Spielbericht(Base, ZeitstempelMixin):
    __tablename__ = "staffelpilot_spielberichte"
    # Dieselbe DFBnet-Kennung darf in zwei Staffeln vorkommen, in einer nicht
    # zweimal. Geprueft von der Datenbank, nicht vom Code: eine Vorabpruefung
    # waere ein Rennen zwischen zwei gleichzeitigen Importen.
    __table_args__ = (UniqueConstraint("staffel_id", "dfbnet_id", name="uq_spiel_je_staffel"),)

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    staffel_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("staffelpilot_staffeln.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    dfbnet_id: Mapped[str] = mapped_column(String(120), nullable=False)
    datum: Mapped[dt.date] = mapped_column(Date, nullable=False, index=True)
    heim: Mapped[str] = mapped_column(String(120), nullable=False)
    gast: Mapped[str] = mapped_column(String(120), nullable=False)
    ergebnis: Mapped[str] = mapped_column(String(120), nullable=False, default="")

    # ── Was auf dem Mahnungsformular steht ────────────────────────────────
    #
    # Der Vordruck des Verbandes verlangt mehr als Datum und Paarung:
    # Spielnummer, Anstoss, Spielort, Spieltag, Mannschaftsart, Wettkampftyp.
    # Sie stehen im Spielbericht bei DFBnet und nirgends sonst -- ohne sie
    # muesste der Staffelleiter sie von Hand nachtragen, auf einem Schreiben,
    # das an einen Verein geht.
    #
    # Leer heisst: nicht bekannt. Das Formular nennt die fehlenden Felder,
    # statt sie mit einem Platzhalter zu fuellen -- ein Schriftstueck mit
    # erfundenen Angaben ist schlimmer als eine Luecke.

    #: Die Nummer, unter der DFBnet das Spiel fuehrt ("633203177"). Nicht
    #: dieselbe wie `dfbnet_id`: die ist die Kennung des Verweises.
    spielnummer: Mapped[str] = mapped_column(String(40), nullable=False, default="")
    anstoss: Mapped[str] = mapped_column(String(10), nullable=False, default="")
    spielort: Mapped[str] = mapped_column(String(200), nullable=False, default="")
    spieltag: Mapped[str] = mapped_column(String(10), nullable=False, default="")
    mannschaftsart: Mapped[str] = mapped_column(String(60), nullable=False, default="")
    #: "Meisterschaft", "Kreispokal Herren" -- wie DFBnet ihn nennt.
    wettbewerb: Mapped[str] = mapped_column(String(120), nullable=False, default="")

    abgehakt: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    abgehakt_am: Mapped[dt.datetime | None] = mapped_column(DateTime(timezone=True), default=None)

    staffel: Mapped[Staffel] = relationship(back_populates="spiele")
    befunde: Mapped[list[Befund]] = relationship(
        back_populates="spiel", cascade="all, delete-orphan", lazy="selectin"
    )
    # Ohne `back_populates`: eine Karte zeigt auf ihr Spiel ueber die
    # Fremdschluesselspalte und braucht keinen Rueckweg. Mit `delete-orphan`,
    # damit ein erneuter Import die Karten desselben Spiels ersetzt statt sie
    # zu verdoppeln.
    karten: Mapped[list[Karte]] = relationship(cascade="all, delete-orphan")


class Karte(Base, ZeitstempelMixin):
    """Eine Karte aus einem Spielbericht.

    Gespeichert, obwohl sie kein Befund ist: § 58 SpO rechnet ueber die
    Saison -- die fuenfte Verwarnung sperrt, und nach jeder Sperre faengt der
    Zaehler von vorn an. Nichts davon steht im einzelnen Spielbericht.

    Ohne diese Tabelle meldet die Regel "Verwarnungszaehler nicht verfuegbar"
    -- einmal je Karte. Am ersten echten Lauf waren das 78 von 108 Befunden,
    und die Warteschlange war nicht mehr zu lesen.
    """

    __tablename__ = "staffelpilot_karten"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    staffel_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("staffelpilot_staffeln.id", ondelete="CASCADE"), index=True
    )
    spielbericht_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("staffelpilot_spielberichte.id", ondelete="CASCADE"),
        index=True,
    )
    #: Der Spieltag. Danach wird gezaehlt: "seit der letzten Sperre".
    datum: Mapped[dt.date] = mapped_column(Date, nullable=False)
    #: Der Wettbewerb, wie DFBnet ihn nennt. Pokal und Meisterschaft werden
    #: nach § 58 (2) **getrennt** gezaehlt -- deshalb steht er an der Karte
    #: und nicht nur am Spiel.
    wettbewerb: Mapped[str] = mapped_column(String(120), nullable=False, default="")
    person: Mapped[str] = mapped_column(String(120), nullable=False, default="")
    #: Die Passnummer ist der Schluessel ueber Vereine und Mannschaften
    #: hinweg. Fehlt sie, laesst sich nichts zaehlen -- dann sagt die Regel
    #: das auch.
    pass_nr: Mapped[str] = mapped_column(String(40), nullable=False, default="", index=True)
    #: "Gelbe Karte", "Gelb-Rote Karte", "Rote Karte" -- die Schreibweise von
    #: DFBnet, nicht umgedeutet.
    art: Mapped[str] = mapped_column(String(40), nullable=False, default="")
    minute: Mapped[str] = mapped_column(String(10), nullable=False, default="")
    mannschaft: Mapped[str] = mapped_column(String(120), nullable=False, default="")


class Befund(Base, ZeitstempelMixin):
    __tablename__ = "staffelpilot_befunde"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    spiel_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("staffelpilot_spielberichte.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    regel: Mapped[str] = mapped_column(String(120), nullable=False)
    schwere: Mapped[str] = mapped_column(String(20), nullable=False)
    titel: Mapped[str] = mapped_column(String(120), nullable=False)
    text: Mapped[str] = mapped_column(String(2000), nullable=False, default="")
    person: Mapped[str] = mapped_column(String(120), nullable=False, default="")
    mannschaft: Mapped[str] = mapped_column(String(120), nullable=False, default="")
    # Wohin der Befund fuehrt, wenn er stehen bleibt. Kommt vom Prueflauf:
    # dieses Artefakt kennt die Spielordnung nicht.
    weg: Mapped[str] = mapped_column(String(20), nullable=False, default="kein")
    # Zeitstempel, Rollen, Passnummer -- was im Schreiben an den Verein an der
    # Stelle eines Platzhalters steht. Nicht abgefragt, nur eingesetzt:
    # deshalb JSONB und keine zwoelf Spalten, von denen elf leer sind.
    einzelheiten: Mapped[dict[str, str]] = mapped_column(JSONB, nullable=False, default=dict)
    entscheidung: Mapped[str] = mapped_column(String(20), nullable=False, default="offen")
    grund: Mapped[str] = mapped_column(String(500), nullable=False, default="")
    entschieden_am: Mapped[dt.datetime | None] = mapped_column(
        DateTime(timezone=True), default=None
    )
    # Die Reihenfolge, in der der Prueflauf sie gemeldet hat. Ohne sie ist die
    # Reihenfolge innerhalb einer Schwere zufaellig und springt bei jedem Laden.
    rang: Mapped[int] = mapped_column(Integer, nullable=False, default=0)

    spiel: Mapped[Spielbericht] = relationship(back_populates="befunde")


class Einstellung(Base, ZeitstempelMixin):
    """Was fuer die ganze Installation gilt, als Schluessel und Wert.

    Nur noch Vermerke des Programms (``_vorlagen_uebernommen``). Was ein
    Staffelleiter einstellt, steht in :class:`Kontoeinstellung`.
    """

    __tablename__ = "staffelpilot_einstellungen"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    schluessel: Mapped[str] = mapped_column(String(60), nullable=False, unique=True)
    wert: Mapped[str] = mapped_column(String(500), nullable=False, default="")


class Kontoeinstellung(Base, ZeitstempelMixin):
    """Was ein Staffelleiter fuer sich einstellt: Name, Verband, Zeitraeume.

    Mit Unterstrich vorn ist es ein Vermerk des Programms: die letzte Nummer
    einer Saison (`dienst.zaehlerschluessel`).

    Eine Zeile je Schluessel und keine Tabelle mit festen Spalten: eine
    Einstellung dazuzunehmen soll keine Wanderung der Datenbank kosten.
    Gelesen wird sie ueber `dienst.einstellungen_aus`, das aus den rohen
    Zeichenketten geprueft Werte macht -- die Pruefung steht damit an einer
    Stelle und nicht bei jedem Aufrufer.

    `wert` ist `Text`: ein Folgesatz darf 2000 Zeichen haben.
    """

    __tablename__ = "staffelpilot_kontoeinstellungen"
    __table_args__ = (UniqueConstraint("benutzer_id", "schluessel", name="uq_kontoeinstellung"),)

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    benutzer_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("benutzer.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    schluessel: Mapped[str] = mapped_column(String(60), nullable=False)
    wert: Mapped[str] = mapped_column(Text, nullable=False, default="")


class Mannschaft(Base, ZeitstempelMixin):
    """Eine Mannschaft einer Staffel, mit den hoeherklassigen dahinter.

    Welche Mannschaft eines Vereins ueber welcher steht, liefert DFBnet nicht
    mit -- es wird aus dem Namenszusatz geraten. Ein falscher Schluss faellt
    nicht laut auf: er aendert still, wessen Einsaetze als Stammspieler
    zaehlen. Deshalb steht die Zuordnung hier und ist von Hand korrigierbar.
    """

    __tablename__ = "staffelpilot_mannschaften"
    __table_args__ = (UniqueConstraint("staffel_id", "name", name="uq_mannschaft_je_staffel"),)

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    staffel_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("staffelpilot_staffeln.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    verein: Mapped[str] = mapped_column(String(120), nullable=False, default="")
    nummer: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    ist_sg: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    #: Namen der hoeherklassigen Mannschaften desselben Vereins.
    hoehere: Mapped[list[str]] = mapped_column(JSONB, nullable=False, default=list)
    #: True, sobald jemand die Zuordnung von Hand bestaetigt oder geaendert
    #: hat. Danach ueberschreibt kein Ratevorgang sie mehr.
    bestaetigt: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)


class Vorgang(Base, ZeitstempelMixin):
    """Was aus einem Befund nach aussen geht: Mahnung oder Sportgerichtsfall.

    **Hier wird nichts versendet.** Der Vorgang ist ein Entwurf mit einem
    Text, der aus einer Vorlage entsteht -- Wort fuer Wort vorhersagbar, ohne
    erzeugte Sprache. Wer ihn abschickt, ist ein Mensch, und er tut es in
    seinem Mailprogramm.
    """

    __tablename__ = "staffelpilot_vorgaenge"
    # Ein Befund traegt genau einen Vorgang. Zwei Mahnungen zu demselben
    # Vorfall waeren fuer den Verein nicht unterscheidbar.
    __table_args__ = (UniqueConstraint("befund_id", name="uq_vorgang_je_befund"),)

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    befund_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("staffelpilot_befunde.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    art: Mapped[str] = mapped_column(String(20), nullable=False)
    #: Fortlaufend je Saison und Konto, vergeben beim Anlegen. Eine **innere**
    #: Nummer: sie sortiert die Liste und steht auf keinem Schreiben. Nicht
    #: eindeutig: jeder Staffelleiter zaehlt fuer sich.
    aktenzeichen: Mapped[str] = mapped_column(String(40), nullable=False)
    #: Die Nummer, die **DFBnet** dem Sportgerichtsfall gibt -- eine andere
    #: Sache als das eigene Aktenzeichen oben.
    #:
    #: Leer, bis der Fall wirklich angelegt wurde. Aus ihr entsteht die Mail
    #: an den Sportrichter; ohne sie gibt es keine Akte, auf die man sich
    #: beruft. Nicht eindeutig gestellt: DFBnet vergibt sie, und zwei Zeilen
    #: mit derselben Nummer waeren ein Fehler dort und kein Grund, hier eine
    #: Eingabe abzuweisen.
    dfbnet_aktenzeichen: Mapped[str] = mapped_column(String(60), nullable=False, default="")
    #: Was der Mail an den Sportrichter beiliegt, in Worten: "Sonderbericht
    #: des Schiedsrichters". Leer laesst die Zeile weg -- eine leere
    #: Anlagenzeile liest sich wie "ich habe es vergessen".
    anlagen: Mapped[str] = mapped_column(String(300), nullable=False, default="")
    #: Der Satz am Ende, meistens "Ich habe bisher keine Stellungnahmen
    #: angefordert." Leer erlaubt: das entscheidet der Staffelleiter je Fall.
    hinweis: Mapped[str] = mapped_column(String(500), nullable=False, default="")
    verein: Mapped[str] = mapped_column(String(120), nullable=False, default="")
    betroffener: Mapped[str] = mapped_column(String(120), nullable=False, default="")
    grund: Mapped[str] = mapped_column(String(500), nullable=False, default="")
    empfaenger: Mapped[str] = mapped_column(String(200), nullable=False, default="")
    betreff: Mapped[str] = mapped_column(String(200), nullable=False, default="")
    text: Mapped[str] = mapped_column(Text, nullable=False, default="")
    zustand: Mapped[str] = mapped_column(String(20), nullable=False, default="entwurf")
    #: Wann ein Mensch gesagt hat, dass er es abgeschickt hat. Nicht, wann das
    #: Programm etwas gesendet haette -- das tut es nie.
    versandt_am: Mapped[dt.datetime | None] = mapped_column(DateTime(timezone=True), default=None)

    befund: Mapped[Befund] = relationship()


class Regel(Base, ZeitstempelMixin):
    """Was der Pruefdienst prueft, und ob der Staffelleiter das will.

    Der Katalog kommt von aussen: dieses Artefakt kennt die Spielordnung
    nicht. Was es haelt, ist die eine Entscheidung, die dem Staffelleiter
    gehoert -- `aktiv`. Ein erneutes Einspielen des Katalogs laesst sie
    stehen, sonst waere jedes Abschalten bis zum naechsten Start haltbar.

    Die Saetze fuer das Schreiben stehen in `Kontotext` und nicht hier: sie
    duerfen nicht mit einer Regel verschwinden.
    """

    __tablename__ = "staffelpilot_regeln"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    #: Die technische Kennung, wie sie auch am Befund steht.
    schluessel: Mapped[str] = mapped_column(String(120), nullable=False, unique=True)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    beschreibung: Mapped[str] = mapped_column(String(1000), nullable=False, default="")
    schwere: Mapped[str] = mapped_column(String(20), nullable=False, default="hinweis")
    weg: Mapped[str] = mapped_column(String(20), nullable=False, default="kein")
    aktiv: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)


class Regelparameter(Base, ZeitstempelMixin):
    """Was eine Regel einstellbar macht -- die Frist am Spieltag, die Kulanz.

    Gemeldet vom Pruefdienst mit dem Katalog, und mit ihm ersetzt. Eine eigene
    Tabelle und keine Spalte an `Regel`: eine neue Spalte in einer bestehenden
    Tabelle haelt das Gateway an, solange es keine Migrationen gibt.
    """

    __tablename__ = "staffelpilot_regelparameter"
    __table_args__ = (UniqueConstraint("regel", "schluessel", name="uq_parameter_je_regel"),)

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    regel: Mapped[str] = mapped_column(String(120), nullable=False, index=True)
    schluessel: Mapped[str] = mapped_column(String(60), nullable=False)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    art: Mapped[str] = mapped_column(String(20), nullable=False)
    #: "18:00" oder eine Zahl -- deshalb JSON und nicht Text.
    vorgabe: Mapped[int | str] = mapped_column(JSONB, nullable=False)
    kleinst: Mapped[int | None] = mapped_column(Integer, nullable=True, default=None)
    groesst: Mapped[int | None] = mapped_column(Integer, nullable=True, default=None)
    erklaerung: Mapped[str] = mapped_column(String(500), nullable=False, default="")
    #: In der Reihenfolge, in der die Regel sie meldet.
    reihenfolge: Mapped[int] = mapped_column(Integer, nullable=False, default=0)


class Regelwahl(Base, ZeitstempelMixin):
    """Der Regelsatz eines Staffelleiters: was er anders haben will als die Vorgabe.

    **Nur Abweichungen.** `aktiv` ist `None`, solange er wie die Vorgabe
    schaltet; `werte` enthaelt nur, was er geaendert hat. Sonst hielte das
    erste Speichern den heutigen Stand fest.

    Am Schluessel der Regel und nicht an ihrer Zeile: der Katalog wird als
    Ganzes ersetzt, und eine Regel, die ein Lauf einmal nicht gemeldet hat,
    nahme sonst die Einstellung mit.
    """

    __tablename__ = "staffelpilot_regelwahl"
    __table_args__ = (UniqueConstraint("benutzer_id", "regel", name="uq_regelwahl_je_konto"),)

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    benutzer_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("benutzer.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    regel: Mapped[str] = mapped_column(String(120), nullable=False)
    aktiv: Mapped[bool | None] = mapped_column(Boolean, nullable=True, default=None)
    werte: Mapped[dict[str, int | str]] = mapped_column(JSONB, nullable=False, default=dict)


class Staffelkonto(Base, ZeitstempelMixin):
    """Wem eine Staffel gehoert.

    Wie eine Einstellung: jeder legt seine eigenen an, und niemand sonst sieht
    sie. Fuehren zwei dieselbe Staffel in DFBnet, hat jeder seine -- mit
    eigenen Berichten, eigenem Regelsatz und eigenen Entscheidungen. Wer wie
    viele hat, ist StaffelPilot egal.

    Eine eigene Tabelle statt einer Spalte an `Staffel`, weil es keine
    Migrationen gibt.
    """

    __tablename__ = "staffelpilot_staffelkonten"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    staffel_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("staffelpilot_staffeln.id", ondelete="CASCADE"),
        nullable=False,
        unique=True,
    )
    benutzer_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("benutzer.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )


class Regeldatei(Base, ZeitstempelMixin):
    """Eine Regeldatei des Staffelleiters -- der Quelltext, nicht das Ergebnis.

    Bisher lagen die dreissig Pruefungen der Spielordnung nur in einem Band am
    Pruefdienst. Wer sie aendern wollte, brauchte eine Konsole auf dem Pi.

    **Hier ist der Quelltext die Wahrheit, das Band die Kopie.** Der
    Pruefdienst schreibt sich die Dateien vor jedem Lauf in seinen Ordner --
    damit liegen sie in derselben Sicherung wie alles andere, und eine
    geaenderte Regel ist eine Zeile in der Datenbank statt eines Handgriffs
    per SSH.

    **Das ist ausfuehrbarer Code.** Er laeuft im Pruefdienst, in dessen
    Container, mit dessen Rechten. Schreiben darf das nur ein Verwalter -- die
    Routen sagen das, und es ist kein Zufall, sondern die ganze Begruendung
    dafuer, dass hier kein Nutzer herankommt.
    """

    __tablename__ = "staffelpilot_regeldateien"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    #: Der Dateiname, unter dem sie im Ordner landet ("20_stammspieler.py").
    #: Die Zahl davor bestimmt die Reihenfolge beim Laden.
    name: Mapped[str] = mapped_column(String(120), nullable=False, unique=True)
    inhalt: Mapped[str] = mapped_column(Text, nullable=False)
    #: Ob sie in den Ordner geschrieben wird. Aus heisst: liegt hier, laeuft
    #: nicht -- besser als geloescht, wenn jemand sie nur vorruebergehend
    #: stilllegen will.
    aktiv: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)


class Kontotext(Base, ZeitstempelMixin):
    """Die Saetze, mit denen ein Staffelleiter aus einem Befund ein Schreiben macht.

    **Eine eigene Tabelle und keine Spalten an `Regel`.** Der Katalog wird als
    Ganzes eingespielt: was der Prueflauf nicht meldet, verschwindet. Ein Lauf
    mit einer halben Regelliste -- eine eigene Regeldatei mit einem
    Tippfehler genuegt -- loeschte damit Saetze, an denen jemand eine
    Viertelstunde gesessen hat. Diese Zeilen stehen daneben und ueberleben
    das.

    Leer heisst immer: der mitgelieferte Satz aus `vordrucke/texte.yaml` gilt.
    Eine Kopie der Vorgabe waere schlimmer als nichts -- sie hielte den
    heutigen Wortlaut fest, samt Paragraf, und eine spaetere Korrektur kaeme
    nie an.
    """

    __tablename__ = "staffelpilot_kontotexte"
    __table_args__ = (UniqueConstraint("benutzer_id", "schluessel", name="uq_kontotext"),)

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    benutzer_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("benutzer.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    #: Die technische Kennung der Regel, wie sie am Befund steht.
    schluessel: Mapped[str] = mapped_column(String(120), nullable=False)
    sachverhalt: Mapped[str] = mapped_column(Text, nullable=False, default="")
    hinweis: Mapped[str] = mapped_column(Text, nullable=False, default="")


class Auftrag(Base, ZeitstempelMixin):
    """Ein langlaufender Browservorgang - als Datensatz, nicht als Thread.

    Der Prueflauf faehrt minutenlang einen echten Browser. Er laeuft deshalb
    in einem eigenen Dienst (docs/06-artefakte.md), und was hier steht, ist
    der Auftrag dafuer: wer ihn angefordert hat, wie weit er ist, was
    herausgekommen ist.

    Ein Datensatz und kein laufender Prozess - das ist der ganze Punkt: das
    Gateway darf neu starten, ohne dass der Staffelleiter vor einer Anzeige
    steht, die nie wieder weiterzaehlt.
    """

    __tablename__ = "staffelpilot_auftraege"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    art: Mapped[str] = mapped_column(String(20), nullable=False)
    #: Leer heisst: alle aktiven Staffeln.
    staffel_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("staffelpilot_staffeln.id", ondelete="CASCADE"),
        nullable=True,
        index=True,
    )
    zustand: Mapped[str] = mapped_column(
        String(20), nullable=False, default="angefordert", index=True
    )
    #: Worauf er sich bezieht, wenn es nicht die Staffel ist -- bei der
    #: Fallprobe die Kennung des Vorgangs.
    #:
    #: Als Text und ohne Fremdschluessel: ein Auftrag ist ein Protokoll und
    #: soll stehenbleiben, auch wenn der Vorgang spaeter verschwindet. Eine
    #: Zeile "Probe zu einem Vorgang, den es nicht mehr gibt" ist eine
    #: Auskunft; ein geloeschter Auftrag ist keine.
    referenz: Mapped[str] = mapped_column(String(120), nullable=False, default="")
    #: Was er gerade tut, in einem Satz. Ein Wartekreisel sagt nichts.
    schritt: Mapped[str] = mapped_column(String(200), nullable=False, default="")
    fortschritt: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    gepruefte: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    befunde: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    #: Woran er gescheitert ist. Leer, solange nichts schiefging.
    meldung: Mapped[str] = mapped_column(String(1000), nullable=False, default="")
    #: Was er mitgeschrieben hat: [{"zeit": ..., "text": ...}].
    protokoll: Mapped[list[dict[str, str]]] = mapped_column(JSONB, nullable=False, default=list)
    gestartet_am: Mapped[dt.datetime | None] = mapped_column(DateTime(timezone=True), default=None)
    beendet_am: Mapped[dt.datetime | None] = mapped_column(DateTime(timezone=True), default=None)


class Auftraggeber(Base, ZeitstempelMixin):
    """Wer einen Auftrag angefordert hat.

    Er sieht ihn, und mit seinem DFBnet-Zugang, seinen Einstellungen und
    seinem Regelsatz wird er abgearbeitet. Eine eigene Tabelle statt einer
    Spalte, weil es keine Migrationen gibt.
    """

    __tablename__ = "staffelpilot_auftraggeber"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    auftrag_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("staffelpilot_auftraege.id", ondelete="CASCADE"),
        nullable=False,
        unique=True,
    )
    benutzer_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("benutzer.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )


class Ansicht(Base, ZeitstempelMixin):
    """Ein Abbild der Seite, die der Pruefdienst gerade vor sich hat.

    **Warum ein Bild und kein HTML.** Gemessen am 22.10.2026: das Abbild der
    Spielberichtssuche wiegt als JPEG 85 KiB, ihr rohes HTML 203 KiB -- und
    das HTML waere in unserer Oberflaeche trotzdem unbrauchbar. DFBnets CSS
    und Bilder liegen hinter derselben Sitzung, relative Verweise zeigen ins
    Leere, und fremdes HTML in die eigene Seite zu haengen ist ein XSS-Loch.
    Vor allem: die Comboboxen sind JS-getrieben. Genau das, was man sehen
    will, stuende im rohen DOM nicht drin -- im Abbild dagegen schon, samt
    aufgeklappter Liste.

    **Hoechstens zwei Zeilen je Auftrag**, und die werden ersetzt statt
    angehaeuft: die laufende Ansicht und die vom Augenblick des Scheiterns.
    Ein Band aus Bildern waere nach drei Prueflaeufen groesser als die ganze
    uebrige Datenbank, und die mittleren schaut niemand an.
    """

    __tablename__ = "staffelpilot_ansichten"
    __table_args__ = (UniqueConstraint("auftrag_id", "art", name="uq_ansicht_je_auftrag"),)

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    auftrag_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("staffelpilot_auftraege.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    #: "aktuell" oder "fehler". Zwei verschiedene Aussagen: die eine veraltet
    #: im Sekundentakt, die andere ist der Beweis.
    art: Mapped[str] = mapped_column(String(10), nullable=False)
    #: Das JPEG selbst. In der Datenbank und nicht im Dateisystem: ein Band
    #: mehr waere eine Stelle mehr, an der Rechte nicht stimmen -- genau daran
    #: ist der Regelordner am 21.10.2026 gescheitert.
    bild: Mapped[bytes] = mapped_column(LargeBinary, nullable=False)
    #: Wobei es entstand. Ohne das ist ein Bild nur ein Bild.
    schritt: Mapped[str] = mapped_column(String(200), nullable=False, default="")


class Einsatzuebersicht(Base, ZeitstempelMixin):
    """Das gedruckte Blatt mit den Einsätzen einer Mannschaft zu einem Spiel.

    Erstellt vom Prüfdienst, angesehen vom Staffelleiter — und von ihm
    weitergegeben, wenn das Sportgericht oder eine Mannschaft danach fragt.

    **Höchstens zwei je Spiel**, je Mannschaft eines; ein neues ersetzt das
    alte. Das Blatt trägt Geburtsdaten: es hängt am Spiel und geht mit ihm.
    """

    __tablename__ = "staffelpilot_einsatzuebersichten"
    __table_args__ = (UniqueConstraint("spiel_id", "seite", name="uq_einsatzuebersicht"),)

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    spiel_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("staffelpilot_spielberichte.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    #: "heim" oder "gast".
    seite: Mapped[str] = mapped_column(String(4), nullable=False)
    pdf: Mapped[bytes] = mapped_column(LargeBinary, nullable=False)


class Uebertragung(Base, ZeitstempelMixin):
    """Was nach DFBnet hinaus soll - eine Zeile je Vorgang.

    Getrennt von :class:`Auftrag`, weil es eine andere Sache ist: ein Auftrag
    ist ein langer Lauf mit Fortschritt, eine Uebertragung ist ein kurzer
    Handgriff, der klappt oder scheitert und dann wiederholt wird.

    **Hier wird nichts uebertragen.** Die Zeile sagt nur, was zu tun waere.
    Getan wird es vom DFBnet-Dienst, und der laeuft nur, wenn die Uebertragung
    nicht pausiert ist -- und auf einer frischen Installation ist sie das.
    """

    __tablename__ = "staffelpilot_uebertragungen"
    # Idempotent ueber den natuerlichen Schluessel: abhaken, Haken entfernen
    # und wieder abhaken darf keine zwei Freigaben erzeugen.
    __table_args__ = (UniqueConstraint("aktion", "referenz", name="uq_uebertragung"),)

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    aktion: Mapped[str] = mapped_column(String(30), nullable=False)
    #: Worauf sie sich bezieht - die Kennung des Spielberichts oder des
    #: Vorgangs, als Text. Zwei Vorgaenge an einem Bericht sind zwei Zeilen.
    referenz: Mapped[str] = mapped_column(String(120), nullable=False)
    spiel_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("staffelpilot_spielberichte.id", ondelete="CASCADE"),
        nullable=True,
        index=True,
    )
    zustand: Mapped[str] = mapped_column(String(20), nullable=False, default="offen", index=True)
    versuche: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    letzter_fehler: Mapped[str] = mapped_column(String(1000), nullable=False, default="")
    erledigt_am: Mapped[dt.datetime | None] = mapped_column(DateTime(timezone=True), default=None)


class Kontozugang(Base, ZeitstempelMixin):
    """Die DFBnet-Anmeldedaten eines Staffelleiters.

    Der Benutzername steht im Klartext -- er steht ohnehin in jedem Protokoll
    des Pruefdienstes. Das Passwort liegt **verschluesselt**, mit einem
    Schluessel, der nicht in der Datenbank steht, sondern in der Umgebung
    (``STAFFELPILOT_SCHLUESSEL``). Ein Datenbankabzug allein ist damit
    wertlos.

    Der Preis dafuer steht in der README: wer den Schluessel verliert, muss
    die Zugangsdaten neu eintragen. Das ist der richtige Preis -- die
    Alternative waere ein Passwort, das jeder lesen kann, der einmal an eine
    Sicherung kommt.
    """

    __tablename__ = "staffelpilot_kontozugang"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    benutzer_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("benutzer.id", ondelete="CASCADE"),
        nullable=False,
        unique=True,
    )
    benutzer: Mapped[str] = mapped_column(String(120), nullable=False)
    #: Der Fernet-Token. Nie im Klartext, nie in einer Antwort.
    geheimnis: Mapped[str] = mapped_column(Text, nullable=False)
