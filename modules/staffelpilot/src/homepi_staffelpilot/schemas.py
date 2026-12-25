"""Der Vertrag nach aussen.

Was hier steht, landet im OpenAPI-Schema - und damit in der generischen
Ansicht des Frontends und in jedem erzeugten Client. Aenderungen hier sind
Aenderungen an der Schnittstelle.

Die Begriffe kommen aus der Spielordnung und bleiben deutsch: ein Staffelleiter
liest 'Befund' und 'abhaken', nicht 'finding' und 'acknowledge'.
"""

from __future__ import annotations

import datetime as dt
import uuid
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

# Ein Name aus Leerzeichen ist kein Name. min_length greift erst nach dem
# Trimmen - deshalb der Validator, nicht nur die Laengenangabe.
NameFeld = Annotated[str, Field(min_length=1, max_length=120)]
KurzFeld = Annotated[str, Field(max_length=120)]

#: Wie schwer ein Befund wiegt. Diese Reihenfolge ist auch die Sortierung in
#: der Oberflaeche - kritisch zuerst, weil ein Feldverweis nicht unter zwanzig
#: Hinweisen verschwinden darf.
Schwere = Literal["kritisch", "warnung", "hinweis"]

#: Was der Staffelleiter mit einem Befund gemacht hat. 'offen' blockiert das
#: Abhaken des Spiels - das ist die ganze Zusage dieses Artefakts.
Entscheidung = Literal["offen", "kenntnis", "verworfen"]

#: Altersklassen nach SpO SFV, soweit sie in einem Kreis vorkommen.
Altersklasse = Literal["maenner", "frauen", "ue32", "ue35", "ue40", "ue50"]

#: Wohin ein Befund fuehrt, wenn er stehen bleibt. Der Prueflauf sagt es beim
#: Einspielen - dieses Artefakt kennt die Spielordnung nicht und soll sie auch
#: nicht kennen. "kein" ist die Voreinstellung und der haeufigste Fall.
Weg = Literal["kein", "mahnung", "sportgericht"]

#: Die Art eines Vorgangs. Dieselben Woerter wie beim Weg, ohne "kein": ein
#: Vorgang ohne Weg waere ein Schreiben ohne Anlass.
VorgangArt = Literal["mahnung", "sportgericht"]

#: Wo ein Vorgang steht. "versandt" heisst: ein Mensch hat ihn abgeschickt.
#: Dieses Programm verschickt nichts.
VorgangZustand = Literal["entwurf", "versandt", "erledigt"]


def _getrimmt(wert: object) -> object:
    return wert.strip() if isinstance(wert, str) else wert


# ── Staffel ───────────────────────────────────────────────────────────────


class StaffelAnlegen(BaseModel):
    name: NameFeld
    altersklasse: Altersklasse
    spielklasse: NameFeld
    saison: Annotated[str, Field(max_length=10)] = ""
    #: 0 heisst *nicht bekannt*. Siehe `modelle.Staffel.spieltage`.
    spieltage: Annotated[int, Field(ge=0, le=99)] = 0
    #: Das zustaendige Sportgericht. Siehe `modelle.Staffel.sportgericht`.
    sportgericht: Annotated[str, Field(max_length=200)] = ""
    aktiv: bool = True

    @field_validator("name", "spielklasse", "saison", "sportgericht", mode="before")
    @classmethod
    def _trimmen(cls, wert: object) -> object:
        return _getrimmt(wert)


class StaffelAusDfbnet(BaseModel):
    """Eine Zeile aus der Liste "Eigene Staffeln".

    Sie kommt vom Pruefdienst und nicht aus einem Formular: hier wird nichts
    getrimmt und nichts erraten, sondern uebernommen, was dort stand.
    """

    #: Die Nummer, unter der DFBnet sie fuehrt. Ohne sie waere der Abgleich
    #: wieder der Name -- und der wechselt mit dem Sponsor.
    kennung: Annotated[str, Field(min_length=1, max_length=20)]
    name: NameFeld
    spielklasse: NameFeld
    altersklasse: Altersklasse
    saison: Annotated[str, Field(max_length=10)] = ""
    spieltage: Annotated[int, Field(ge=0, le=99)] = 0


class StaffelnAusDfbnet(BaseModel):
    """Die Liste als Ganzes.

    **Nichts wird geloescht.** Was nicht in der Liste steht, kann aus einer
    anderen Saison stammen oder von Hand angelegt sein -- und eine Staffel zu
    entfernen hiesse, ihre Spielberichte mitzunehmen.
    """

    staffeln: list[StaffelAusDfbnet]


class StaffelnUebernommen(BaseModel):
    angelegt: int = 0
    aktualisiert: int = 0
    #: Die Namen, wie sie jetzt im Artefakt stehen -- zum Nachlesen im Auftrag.
    namen: list[str] = Field(default_factory=list)


class StaffelAendern(BaseModel):
    """Alles, was sich an einer Staffel aendern laesst.

    Ausgelassene Felder bleiben stehen. Name und Spielklasse stehen auch in
    DFBnet - wer sie hier aendert, sollte wissen, dass der naechste Abgleich
    ueber den Namen sucht.
    """

    name: NameFeld | None = None
    altersklasse: Altersklasse | None = None
    spielklasse: NameFeld | None = None
    saison: Annotated[str, Field(max_length=10)] | None = None
    spieltage: Annotated[int, Field(ge=0, le=99)] | None = None
    sportgericht: Annotated[str, Field(max_length=200)] | None = None
    aktiv: bool | None = None

    @field_validator("name", "spielklasse", "saison", "sportgericht", mode="before")
    @classmethod
    def _trimmen(cls, wert: object) -> object:
        return _getrimmt(wert)


class StaffelAusgabe(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    altersklasse: Altersklasse
    spielklasse: str
    saison: str
    spieltage: int
    #: Das zustaendige Sportgericht, wortgleich mit der Auswahl in DFBnet.
    sportgericht: str
    #: Die Nummer, unter der DFBnet sie fuehrt. Leer bei Handarbeit.
    dfbnet_kennung: str = ""
    aktiv: bool


# ── Befund ────────────────────────────────────────────────────────────────


class BefundEingang(BaseModel):
    """Ein Befund, wie ihn ein Prueflauf einreicht."""

    regel: NameFeld
    schwere: Schwere
    titel: NameFeld
    text: Annotated[str, Field(max_length=2000)] = ""
    person: KurzFeld = ""
    mannschaft: KurzFeld = ""
    #: Wohin der Befund fuehrt. Der Prueflauf weiss es; hier wird es nur
    #: mitgefuehrt, damit die Oberflaeche den passenden Knopf anbietet.
    weg: Weg = "kein"
    #: Einzelheiten zum Verstoss -- Zeitstempel, Rollen, Passnummer. Sie
    #: stehen spaeter im Schreiben an den Verein, dort, wo die Vorlage einen
    #: Platzhalter hat. Was fehlt, laesst den Satzteil verschwinden.
    einzelheiten: dict[str, str] = Field(default_factory=dict)

    @field_validator("regel", "titel", "text", "person", "mannschaft", mode="before")
    @classmethod
    def _trimmen(cls, wert: object) -> object:
        return _getrimmt(wert)


class BefundAusgabe(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    regel: str
    schwere: Schwere
    titel: str
    text: str
    person: str
    mannschaft: str
    entscheidung: Entscheidung
    grund: str
    weg: Weg
    #: Die Kennung des Vorgangs, falls schon einer angelegt wurde. So sieht
    #: die Oberflaeche ohne zweiten Aufruf, ob der Knopf "Entwurf" noch
    #: anzubieten ist.
    vorgang_id: uuid.UUID | None = None


class EntscheidungSetzen(BaseModel):
    """'kenntnis' heisst: gesehen, mehr passiert nicht. 'verworfen' heisst:
    kein Verstoss - und das braucht eine Begruendung, weil es die einzige
    Entscheidung ist, die einen Befund aus der Bearbeitung nimmt."""

    art: Literal["kenntnis", "verworfen"]
    grund: Annotated[str, Field(max_length=500)] = ""

    @field_validator("grund", mode="before")
    @classmethod
    def _trimmen(cls, wert: object) -> object:
        return _getrimmt(wert)


# ── Spielbericht ──────────────────────────────────────────────────────────


class KarteEingang(BaseModel):
    """Eine Karte, wie sie ein Prueflauf einreicht.

    Sie wird **nicht umgedeutet**: `art` ist die Schreibweise von DFBnet. Was
    eine Gelb-Rote Karte auslaest, steht in den Regeln, nicht hier.
    """

    person: KurzFeld = ""
    pass_nr: Annotated[str, Field(max_length=40)] = ""
    art: KurzFeld = ""
    minute: Annotated[str, Field(max_length=10)] = ""
    mannschaft: KurzFeld = ""

    @field_validator("person", "pass_nr", "art", "minute", "mannschaft", mode="before")
    @classmethod
    def _trimmen(cls, wert: object) -> object:
        return _getrimmt(wert)


class KarteAusgabe(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    datum: dt.date
    wettbewerb: str
    person: str
    pass_nr: str
    art: str
    minute: str
    mannschaft: str
    #: Die Kennung des Spiels. Zwei Karten desselben Spiels gehoeren zusammen:
    #: nach § 58 (1) c) ist die gelbe Karte eines Spiels mit Gelb-Rot
    #: "verbraucht" und zaehlt nicht mit.
    spielbericht_id: uuid.UUID


class SpielEingang(BaseModel):
    """Ein geprueftes Spiel, wie es ein Prueflauf einreicht.

    `dfbnet_id` ist der Schluessel: derselbe Bericht darf mehrfach eingereicht
    werden, ohne sich zu verdoppeln.
    """

    dfbnet_id: NameFeld
    datum: dt.date
    heim: NameFeld
    gast: NameFeld
    ergebnis: KurzFeld = ""
    befunde: list[BefundEingang] = Field(default_factory=list)
    #: Die Karten dieses Spiels. Sie sind keine Befunde, sondern das
    #: Gedaechtnis fuer § 58: die fuenfte Verwarnung sperrt.
    karten: list[KarteEingang] = Field(default_factory=list)
    #: Ob DFBnet den Bericht schon als "Prüferfreigabe" fuehrt. Nur beim
    #: Nachholen der Karten von Belang: ein dabei neu angelegtes Spiel kommt
    #: dann abgehakt herein und steht nicht als Arbeit in der Spielpruefung.
    freigegeben: bool = False
    #: Der Wettbewerb dieses Spiels, wie DFBnet ihn nennt. Pokal und
    #: Meisterschaft werden nach § 58 (2) getrennt gezaehlt.
    wettbewerb: KurzFeld = ""
    #: Was das Mahnungsformular verlangt. Leer heisst: nicht bekannt.
    spielnummer: Annotated[str, Field(max_length=40)] = ""
    anstoss: Annotated[str, Field(max_length=10)] = ""
    spielort: Annotated[str, Field(max_length=200)] = ""
    spieltag: Annotated[str, Field(max_length=10)] = ""
    mannschaftsart: Annotated[str, Field(max_length=60)] = ""

    @field_validator(
        "dfbnet_id",
        "heim",
        "gast",
        "ergebnis",
        "wettbewerb",
        "spielnummer",
        "anstoss",
        "spielort",
        "spieltag",
        "mannschaftsart",
        mode="before",
    )
    @classmethod
    def _trimmen(cls, wert: object) -> object:
        return _getrimmt(wert)


class ImportAuftrag(BaseModel):
    """Der Weg, auf dem Daten hereinkommen.

    Bewusst ein eigener Endpunkt und kein interner Aufruf: die
    DFBnet-Automation faehrt minutenlang einen Browser und gehoert deshalb in
    einen eigenen Dienst (docs/06-artefakte.md). Sie schiebt dann hier herein,
    ohne dass sich an diesem Artefakt etwas aendert.
    """

    staffel_id: uuid.UUID
    spiele: list[SpielEingang]
    #: Nur die Karten: Befunde, Entscheidungen und Haken bleiben, wie sie
    #: sind. Fuer "Karten nachholen" -- wer mitten in der Saison umsteigt oder
    #: einen Tag Ausfall hatte, verlor sonst die Karten davor (30.11.2026).
    nur_karten: bool = False


class ImportErgebnis(BaseModel):
    angelegt: int
    aktualisiert: int
    befunde: int


class SpielAusgabe(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    staffel_id: uuid.UUID
    dfbnet_id: str
    datum: dt.date
    heim: str
    gast: str
    ergebnis: str
    #: Die Kopfdaten fuer das Mahnungsformular. Leer heisst: nicht bekannt.
    spielnummer: str = ""
    anstoss: str = ""
    spielort: str = ""
    spieltag: str = ""
    mannschaftsart: str = ""
    wettbewerb: str = ""
    abgehakt: bool
    abgehakt_am: dt.datetime | None
    befunde: list[BefundAusgabe]


class SpielZeile(BaseModel):
    """Eine Zeile der Warteschlange, ohne die Befunde selbst.

    Dreissig Spiele mit je zehn Befunden waeren ein Vielfaches an Daten fuer
    eine Ansicht, die nur Zaehler zeigt.
    """

    id: uuid.UUID
    dfbnet_id: str
    datum: dt.date
    heim: str
    gast: str
    ergebnis: str
    abgehakt: bool
    offene_befunde: int
    kritische_befunde: int
    #: Ob das Spiel im Pruefzeitraum liegt. Berechnet, nicht gespeichert -
    #: sonst waere der Wert am Tag nach dem Schreiben falsch.
    faellig: bool


class Zusammenfassung(BaseModel):
    """Was auf der Kachel und im Seitenkopf steht."""

    spiele: int
    offen: int
    abgehakt: int
    befunde_offen: int
    befunde_kritisch: int
    staffeln_aktiv: int
    #: Entwuerfe, die noch niemand abgeschickt hat. Sie sind der Teil der
    #: Arbeit, den man am leichtesten liegen laesst.
    vorgaenge_entwurf: int = 0


# ── Einstellungen ─────────────────────────────────────────────────────────


#: Um welche der beiden Mannschaften eines Spiels es geht.
Seite = Literal["heim", "gast"]


class EinsatzuebersichtAusgabe(BaseModel):
    """Dass es ein Blatt gibt, und von wann. Das PDF selbst hat seine Adresse."""

    seite: Seite
    mannschaft: str
    erstellt: dt.datetime


class Ansichten(BaseModel):
    """Welche Abbilder es zu einem Auftrag gibt.

    Damit die Oberflaeche nicht auf zwei Adressen raten muss, von denen eine
    404 gibt -- ein Fehler im Protokoll des Browsers, den niemand bestellt hat.
    """

    arten: list[str] = Field(default_factory=list)
    #: Je Art, wann das Bild zuletzt ersetzt wurde. Daran merkt die Oberflaeche,
    #: ob es ein NEUES gibt - statt alle zwei Sekunden dasselbe neu zu laden.
    stand: dict[str, str] = Field(default_factory=dict)


class Beispieldatenstand(BaseModel):
    """Wie viele erfundene Spiele in den Listen stehen -- oder weg sind.

    Zwei Felder und kein gemeinsames: "noch da" und "gerade entfernt" sind
    verschiedene Aussagen, und eine Null bedeutet in beiden etwas anderes.
    """

    anzahl: int = 0
    entfernt: int = 0


class EinstellungenAusgabe(BaseModel):
    """Was ein Staffelleiter fuer sich eingestellt hat.

    Die Voreinstellungen stehen in `dienst.Einstellungen` und nicht hier:
    sonst gaebe es zwei Stellen, an denen 30 Tage steht, und irgendwann zwei
    verschiedene Zahlen.
    """

    staffelleiter: str
    verband: str
    absender: str
    pruefzeitraum_tage: int
    frist_tage: int
    uebertragung_pausiert: bool
    browser_sichtbar: bool
    beispieldaten: bool
    einrichtung_erledigt: bool
    folgesatz: str
    #: Was ohne eigenen gilt. Die Oberflaeche zeigt es als Platzhalter.
    vorgabe_folgesatz: str = ""


class EinstellungenSetzen(BaseModel):
    """Nur die Felder, die gesetzt werden sollen.

    Ein ausgelassenes Feld bleibt, wie es war. Ein Dialog, der offen stand,
    waehrend woanders etwas geschrieben wurde, schreibt sonst einen alten Wert
    zurueck.
    """

    staffelleiter: KurzFeld | None = None
    verband: KurzFeld | None = None
    absender: Annotated[str, Field(max_length=200)] | None = None
    pruefzeitraum_tage: Annotated[int, Field(ge=1, le=365)] | None = None
    frist_tage: Annotated[int, Field(ge=1, le=90)] | None = None
    uebertragung_pausiert: bool | None = None
    #: Beim Pruefen zusehen. Siehe `dienst.Einstellungen.browser_sichtbar`.
    browser_sichtbar: bool | None = None
    #: Erfundene Spiele annehmen. Siehe `dienst.Einstellungen.beispieldaten`.
    beispieldaten: bool | None = None
    #: Die Einrichtung abhaken -- oder wieder aufmachen, um sie erneut zu
    #: durchlaufen. Siehe `dienst.Einstellungen.einrichtung_erledigt`.
    einrichtung_erledigt: bool | None = None
    #: Der Satz unter jeder Mahnung. Leer heisst: der mitgelieferte.
    folgesatz: Annotated[str, Field(max_length=2000)] | None = None

    @field_validator("staffelleiter", "verband", "absender", "folgesatz", mode="before")
    @classmethod
    def _trimmen(cls, wert: object) -> object:
        return _getrimmt(wert)


# ── Mannschaften ──────────────────────────────────────────────────────────


class MannschaftEingang(BaseModel):
    """Eine Mannschaft, wie sie aus DFBnet kommt oder von Hand berichtigt wird."""

    name: NameFeld
    verein: KurzFeld = ""
    nummer: Annotated[int, Field(ge=0, le=99)] = 0
    ist_sg: bool = False
    #: Leer heisst nicht "keine hoeheren", sondern "noch nicht gesagt": beim
    #: Einspielen wird dann geraten. Wer ausdruecklich keine will, setzt
    #: zusaetzlich `bestaetigt`.
    hoehere: list[KurzFeld] = Field(default_factory=list)
    #: `None`: wer `hoehere` mitschickt, bestaetigt sie. `False` ausdruecklich:
    #: so mitgeschickt, wie sie geraten war -- die Oberflaeche speichert die
    #: ganze Staffel, und eine unberuehrte Mannschaft bleibt geraten.
    bestaetigt: bool | None = None

    @field_validator("name", "verein", mode="before")
    @classmethod
    def _trimmen(cls, wert: object) -> object:
        return _getrimmt(wert)


class MannschaftAusgabe(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    verein: str
    nummer: int
    ist_sg: bool
    hoehere: list[str]
    bestaetigt: bool
    #: Berechnet, nicht gespeichert: ob die geratene Zuordnung einen zweiten
    #: Blick wert ist. Eine gespeicherte Spalte waere nach jeder Aenderung an
    #: der Regel falsch.
    unsicher: bool
    #: Aus dem Namen abgeleitete hoeherklassige Mannschaften -- Vorschlaege,
    #: keine Zuordnung. Bei einer Spielgemeinschaft leer: dort raet der Name
    #: falsch, und dafuer gibt es das Textfeld.
    vorschlaege: list[str] = Field(default_factory=list)


class MannschaftenSetzen(BaseModel):
    """Die vollstaendige Liste einer Staffel.

    Vollstaendig und nicht als Aenderung: DFBnet liefert die Meldung als
    Ganzes, und eine Mannschaft, die darin fehlt, ist zurueckgezogen worden.
    """

    mannschaften: list[MannschaftEingang]


# ── Vorgaenge ─────────────────────────────────────────────────────────────


class VorgangAnlegen(BaseModel):
    """Was der Staffelleiter beisteuert, bevor der Entwurf entsteht.

    Alles ist freiwillig: fehlt der Verein, wird die Mannschaft des Befundes
    genommen, fehlt der Grund, der Titel. Ein Entwurf, der an einem leeren
    Feld scheitert, waere ein Entwurf, den niemand anfaengt.
    """

    verein: KurzFeld = ""
    betroffener: KurzFeld = ""
    grund: Annotated[str, Field(max_length=500)] = ""
    empfaenger: Annotated[str, Field(max_length=200)] = ""

    @field_validator("verein", "betroffener", "grund", "empfaenger", mode="before")
    @classmethod
    def _trimmen(cls, wert: object) -> object:
        return _getrimmt(wert)


class VorgangAendern(BaseModel):
    """Der Text gehoert dem Staffelleiter.

    Die Vorlage liefert einen Anfang, kein Ergebnis. Wer den Text hier
    ueberschreibt, behaelt ihn: ein spaeteres Neuerzeugen gibt es bewusst
    nicht, es wuerde stillschweigend eine Formulierung loeschen, die jemand
    sich ueberlegt hat.
    """

    empfaenger: Annotated[str, Field(max_length=200)] | None = None
    betreff: Annotated[str, Field(max_length=200)] | None = None
    text: str | None = None
    #: Wer die Mahnung bekommt, und bei einem Sportgerichtsfall: gegen wen er
    #: geht. Beides steht im Schreiben und darf sich korrigieren lassen.
    verein: Annotated[str, Field(max_length=120)] | None = None
    betroffener: Annotated[str, Field(max_length=120)] | None = None
    #: Das Aktenzeichen aus DFBnet -- von Hand, wenn es auf der Seite nicht
    #: stand. Ohne diesen Weg waere ein angelegter Fall unbrauchbar: die Mail
    #: an den Sportrichter beruft sich darauf.
    dfbnet_aktenzeichen: Annotated[str, Field(max_length=60)] | None = None
    #: Beilagen und Schlusssatz der Mail an den Sportrichter. Siehe
    #: `sportrichtermail.Fall`.
    anlagen: Annotated[str, Field(max_length=300)] | None = None
    hinweis: Annotated[str, Field(max_length=500)] | None = None

    @field_validator(
        "verein", "betroffener", "dfbnet_aktenzeichen", "anlagen", "hinweis", mode="before"
    )
    @classmethod
    def _getrimmt_lassen(cls, wert: object) -> object:
        return _getrimmt(wert)

    @field_validator("empfaenger", "betreff", mode="before")
    @classmethod
    def _trimmen(cls, wert: object) -> object:
        return _getrimmt(wert)


class ZustandSetzen(BaseModel):
    zustand: VorgangZustand


class VorgangAusgabe(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    befund_id: uuid.UUID
    #: Das Spiel, aus dem er kommt.
    #:
    #: Er haengt am Befund, der Befund am Spiel -- ohne diese Zeile muesste
    #: jeder Aufrufer den Umweg selbst gehen. Der Pruefdienst braucht sie fuer
    #: Spielnummer und Staffel: beide stehen am Spiel und nicht am Vorgang,
    #: und auf den Vorgang kopiert waeren sie zweimal da und irgendwann
    #: verschieden.
    spiel_id: uuid.UUID | None = None
    art: VorgangArt
    aktenzeichen: str
    #: Die Nummer aus DFBnet. Leer, solange der Fall nicht angelegt ist.
    dfbnet_aktenzeichen: str = ""
    anlagen: str = ""
    hinweis: str = ""
    verein: str
    betroffener: str
    grund: str
    empfaenger: str
    betreff: str
    text: str
    zustand: VorgangZustand
    versandt_am: dt.datetime | None


class VorgangZeile(BaseModel):
    """Die Liste. Ohne den Text - der ist lang und wird erst beim Oeffnen
    gebraucht."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    befund_id: uuid.UUID
    art: VorgangArt
    #: Das des Sportgerichts. Leer, solange es keines vergeben hat.
    dfbnet_aktenzeichen: str = ""
    verein: str
    betroffener: str
    betreff: str
    zustand: VorgangZustand


# ── Regelkatalog ──────────────────────────────────────────────────────────


#: Was ein Parameter einer Regel sein kann. Die Uhrzeit ist Text ("18:00"),
#: alles andere eine ganze Zahl in der Einheit, die die Art nennt.
ParameterArt = Literal["uhrzeit", "minuten", "stunden", "zahl"]


class ParameterEingang(BaseModel):
    """Was eine Regel einstellbar macht -- vom Prüfdienst mitgemeldet."""

    schluessel: Annotated[str, Field(pattern=r"^[a-z][a-z0-9_]*$", max_length=60)]
    name: NameFeld
    art: ParameterArt
    vorgabe: int | str
    kleinst: int | None = None
    groesst: int | None = None
    #: Ein Satz, was der Wert bewirkt. Steht in der Oberfläche unter dem Feld.
    erklaerung: Annotated[str, Field(max_length=500)] = ""


class ParameterAusgabe(ParameterEingang):
    #: Der eigene Wert des Aufrufers. `None` heisst: die Vorgabe gilt.
    wert: int | str | None = None


class RegelEingang(BaseModel):
    """Eine Regel, wie sie der Prüfdienst meldet."""

    schluessel: NameFeld
    name: NameFeld
    beschreibung: Annotated[str, Field(max_length=1000)] = ""
    schwere: Schwere = "hinweis"
    weg: Weg = "kein"
    #: Leer bei einem Prüfdienst, der noch keine Parameter kennt.
    parameter: list[ParameterEingang] = Field(default_factory=list)

    @field_validator("schluessel", "name", "beschreibung", mode="before")
    @classmethod
    def _trimmen(cls, wert: object) -> object:
        return _getrimmt(wert)


class RegelkatalogSetzen(BaseModel):
    """Der Katalog als Ganzes.

    Vollstaendig und nicht als Aenderung: eine Regel, die der Pruefdienst
    nicht mehr kennt, gibt es nicht mehr, und sie in der Liste stehen zu
    lassen hiesse, einen Schalter anzubieten, der nichts mehr schaltet.
    """

    regeln: list[RegelEingang]


#: Wie eine Regeldatei heissen darf.
#:
#: Nur Ziffern, Buchstaben, Unterstrich und das `.py` am Ende -- der Name wird
#: zu einem Pfad im Ordner des Pruefdienstes. Ein "../" darin waere ein Weg
#: aus dem Ordner heraus, und ein Leerzeichen eine Datei, die der Lader
#: uebersieht.
REGELDATEI_MUSTER = r"^[0-9A-Za-z_]+\.py$"


class RegeldateiAusgabe(BaseModel):
    """Eine Regeldatei ohne ihren Inhalt -- fuer die Liste."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    aktiv: bool
    #: Wie viele Zeilen sie hat. Der Inhalt selbst kommt erst beim Oeffnen:
    #: dreissig Dateien mit je zweihundert Zeilen waeren eine Antwort von
    #: einem Viertelmegabyte fuer eine Liste.
    zeilen: int = 0
    geaendert: dt.datetime | None = None


class RegeldateiInhalt(RegeldateiAusgabe):
    """Eine Regeldatei mit ihrem Quelltext."""

    inhalt: str = ""


class RegeldateiSetzen(BaseModel):
    """Eine Regeldatei anlegen oder ueberschreiben.

    **Das ist ausfuehrbarer Code.** Er laeuft im Pruefdienst; schreiben darf
    das nur ein Verwalter.
    """

    name: Annotated[str, Field(pattern=REGELDATEI_MUSTER, max_length=120)]
    inhalt: Annotated[str, Field(max_length=200_000)]
    aktiv: bool = True


class Einrichtungsstand(BaseModel):
    """Wo die Einrichtung steht -- in einer Antwort statt in dreien.

    Die Oberflaeche fragt das beim Betreten des Artefakts. Drei Abrufe dafuer
    (Zugang, Staffeln, Einstellungen) waeren drei Gelegenheiten, auf halbem
    Weg stehenzubleiben und etwas anzuzeigen, das nur zur Haelfte stimmt.
    """

    #: "zugang", "staffeln" oder "fertig". Siehe `dienst.einrichtung_schritt`.
    schritt: str
    #: Ob ein DFBnet-Zugang hinterlegt ist. Das Passwort kommt nie zurueck.
    zugang: bool
    #: Wie viele aktive Staffeln gefuehrt werden.
    staffeln: int
    #: Ob jemand die Einrichtung abgehakt oder uebersprungen hat.
    erledigt: bool
    #: Ohne Schluessel in der Umgebung laesst sich kein Passwort ablegen --
    #: dann hilft der ganze Weg nichts, und das muss dastehen.
    schluessel_vorhanden: bool


class Vorlage(BaseModel):
    """Eine mitgelieferte Regeldatei, wie der Pruefdienst sie anbietet.

    Derselbe Namensmuster wie beim Hochladen: dass hier ein Dienst schickt
    und kein Mensch, macht den Namen nicht vertrauenswuerdiger.
    """

    name: Annotated[str, Field(pattern=REGELDATEI_MUSTER, max_length=120)]
    inhalt: Annotated[str, Field(max_length=200_000)]


class VorlagenUebergeben(BaseModel):
    """Was der Pruefdienst mitbringt.

    Die Obergrenze ist keine Schikane: neun sind es heute, und eine Liste mit
    tausend Eintraegen zu je zweihundert Kilobyte waere ein Weg, die Datenbank
    in einem Aufruf vollzuschreiben.
    """

    vorlagen: Annotated[list[Vorlage], Field(max_length=100)]


class VorlagenStand(BaseModel):
    """Was die Uebergabe ergeben hat.

    Drei Antworten statt einer Zahl: der Dienst soll protokollieren koennen,
    *warum* nichts ankam -- schon geschehen ist etwas anderes als
    uebergangen.
    """

    #: Neu angelegt.
    uebernommen: list[str] = []
    #: Lag schon da und wurde deshalb nicht angefasst.
    uebergangen: list[str] = []
    #: Die Uebergabe hat frueher schon stattgefunden; es wird nichts mehr
    #: angeboten. Danach fuehrt das Artefakt die Regeln allein.
    schon_geschehen: bool = False


class RegeldateiAendern(BaseModel):
    """Nur die mitgeschickten Felder."""

    inhalt: Annotated[str, Field(max_length=200_000)] | None = None
    aktiv: bool | None = None


class RegelAusgabe(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    schluessel: str
    name: str
    beschreibung: str
    schwere: Schwere
    weg: Weg
    aktiv: bool
    #: Die Saetze fuer das Schreiben. Leer heisst: die mitgelieferten.
    sachverhalt: str = ""
    hinweis: str = ""
    #: Was dann gilt. Die Oberflaeche zeigt es als Platzhalter an, damit
    #: sichtbar ist, was ein leeres Feld bedeutet.
    vorgabe_sachverhalt: str = ""
    vorgabe_hinweis: str = ""
    #: Die einstellbaren Werte, mit Vorgabe und eigenem Wert.
    parameter: list[ParameterAusgabe] = Field(default_factory=list)
    #: Ob der Aufrufer an dieser Regel etwas anders hat als die Vorgabe.
    angepasst: bool = False


class RegelAendern(BaseModel):
    """Was am Katalogeintrag dem Staffelleiter gehoert.

    Alles einzeln und alles freiwillig: ein Umschalten soll die Saetze nicht
    mitschreiben, und ein Satz nicht den Schalter.
    """

    aktiv: bool | None = None
    sachverhalt: Annotated[str, Field(max_length=2000)] | None = None
    hinweis: Annotated[str, Field(max_length=2000)] | None = None
    #: Die eigenen Werte **als Ganzes**: was fehlt oder leer ist, gilt mit
    #: der Vorgabe. `{}` setzt alle zurueck.
    werte: dict[str, int | str | None] | None = None


class RegelsatzAusgabe(BaseModel):
    """Womit ein Staffelleiter prueft: was aus ist, welche Werte gelten.

    Die Werte stehen **vollstaendig** da, mit den Vorgaben aufgefuellt. Der
    Prüfdienst soll nicht wissen muessen, was hier als Vorgabe gilt.
    """

    staffelleiter: str = ""
    aus: list[str] = Field(default_factory=list)
    werte: dict[str, dict[str, int | str]] = Field(default_factory=dict)


class MailEntwurf(BaseModel):
    """Was in ein Mailfenster gehoert -- und nichts, was es abschickt.

    Der Empfaenger ist ein **Vorschlag**: er steht am Vorgang, wenn dort einer
    eingetragen wurde, und sonst leer. Wer die Mail bekommt, entscheidet der
    Staffelleiter.
    """

    empfaenger: str
    betreff: str
    text: str
    #: Wo das gefuellte Formular liegt. Leer bei einem Vorgang, zu dem es
    #: keines gibt -- ein Sportgerichtsfall laeuft ueber das Verbandspostfach.
    anhang: str
    #: Felder des Formulars, die niemand kennt. Sie stehen hier, damit die
    #: Oberflaeche sie nennen kann, bevor jemand das Schreiben abschickt --
    #: ein Vordruck mit Luecken ist besser als einer mit erfundenen Angaben,
    #: aber nur, wenn die Luecken auffallen.
    fehlende_felder: list[str] = Field(default_factory=list)


# ── Alle Befunde auf einmal ───────────────────────────────────────────────


class BefundZeile(BaseModel):
    """Ein Befund mit dem Spiel, zu dem er gehoert.

    Die Warteschlange fragt Spiel fuer Spiel; diese Liste beantwortet die
    andere Frage: "was ist in dieser Saison alles aufgelaufen". Dafuer muss
    das Spiel mit an der Zeile stehen, sonst ist eine Zeile nicht zuzuordnen.
    """

    id: uuid.UUID
    spiel_id: uuid.UUID
    staffel_id: uuid.UUID
    dfbnet_id: str
    datum: dt.date
    heim: str
    gast: str
    regel: str
    schwere: Schwere
    titel: str
    person: str
    mannschaft: str
    entscheidung: Entscheidung
    grund: str
    weg: Weg
    vorgang_id: uuid.UUID | None = None


# ── Aufträge ──────────────────────────────────────────────────────────────

#: Was ein Auftrag tut. `pruflauf` prüft Spielberichte, `initialisierung`
#: holt die Saisondaten einer Staffel aus DFBnet, `staffeln` die eigenen
#: Staffeln, und `anmeldeprobe` meldet sich an und sonst nichts.
#:
#: Die Probe ist der kürzeste Auftrag von allen und trotzdem ein eigener: ein
#: falsches Passwort soll als falsches Passwort dastehen und nicht als
#: "Staffeln ließen sich nicht holen". Wer sie weglässt, lässt den
#: Staffelleiter raten, woran es lag.
AuftragArt = Literal[
    "pruflauf",
    "initialisierung",
    "staffeln",
    "anmeldeprobe",
    # Dieselben Schritte wie die Fallanlage, bis vor das Speichern. Ein
    # Aktenzeichen ist dauerhaft -- wer die Anlage ausprobieren will, legt
    # sonst ein Verfahren gegen eine benannte Person an.
    "fallprobe",
    # Nur die Karten der Saison nachlesen, auch aus freigegebenen Berichten.
    # Keine Befunde, kein Haken -- siehe `ImportAuftrag.nur_karten`.
    "karten",
    # Das Blatt mit den Einsätzen einer Mannschaft. `referenz` sagt, welcher:
    # "<Spiel>:heim" oder "<Spiel>:gast".
    "einsaetze",
]

#: Wo er steht. Nur vorwärts — ein beendeter Lauf wird neu angefordert, nicht
#: fortgesetzt.
AuftragZustand = Literal["angefordert", "laeuft", "fertig", "abgebrochen", "gescheitert"]


#: Ob ein wartender Auftrag abgeholt wird. "fehlt": kein Pruefdienst benannt,
#: es holt nie jemand ab. "still": benannt, aber seit einer Weile nicht
#: gesehen. Entschieden in `dienst.pruefdienst_lage`.
PruefdienstLage = Literal["bereit", "still", "fehlt"]


class AuftragAnfordern(BaseModel):
    """Ohne `staffel_id` gilt der Auftrag für alle aktiven Staffeln."""

    art: AuftragArt = "pruflauf"
    staffel_id: uuid.UUID | None = None
    #: Worauf er sich sonst bezieht -- bei der Fallprobe der Vorgang. Die
    #: Route dafuer setzt ihn selbst; von aussen wird er nicht gebraucht.
    referenz: Annotated[str, Field(max_length=120)] = ""


class Protokollzeile(BaseModel):
    zeit: str
    text: str


class AuftragAusgabe(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    art: AuftragArt
    staffel_id: uuid.UUID | None
    #: Bei der Fallprobe die Kennung des Vorgangs, bei der Einsatzübersicht
    #: Spiel und Seite, sonst leer.
    referenz: str = ""
    zustand: AuftragZustand
    schritt: str
    fortschritt: int
    gepruefte: int
    befunde: int
    meldung: str
    protokoll: list[Protokollzeile]
    gestartet_am: dt.datetime | None
    beendet_am: dt.datetime | None
    angelegt: dt.datetime
    #: Wer ihn angefordert hat. Der Prüfdienst arbeitet mit dessen Zugang.
    konto: uuid.UUID | None = None
    #: Wie viele Aufträge anderer vorher drankommen. Wessen, steht hier nicht.
    vor_dir: int = 0
    #: Ob ihn jemand abholt. Nur bei einem offenen Auftrag aussagekraeftig;
    #: ein beendeter braucht niemanden mehr.
    pruefdienst: PruefdienstLage = "bereit"


class AuftragZeile(BaseModel):
    """Die Liste. Ohne Protokoll — das ist lang und erst beim Öffnen nötig."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    art: AuftragArt
    staffel_id: uuid.UUID | None
    referenz: str = ""
    zustand: AuftragZustand
    schritt: str
    fortschritt: int
    gepruefte: int
    befunde: int
    meldung: str
    gestartet_am: dt.datetime | None
    beendet_am: dt.datetime | None
    angelegt: dt.datetime


class Fortschritt(BaseModel):
    """Was der Prüfdienst meldet, während er läuft.

    Alles freiwillig: ein Dienst, der nur den Schritt weiterschreibt, soll
    nicht auch noch Zahlen mitschicken müssen, die sich nicht geändert haben.
    """

    schritt: KurzFeld | None = None
    fortschritt: int | None = None
    gepruefte: Annotated[int, Field(ge=0)] | None = None
    befunde: Annotated[int, Field(ge=0)] | None = None
    #: Eine Zeile fürs Protokoll. Angehängt, nie ersetzt.
    zeile: Annotated[str, Field(max_length=500)] | None = None

    @field_validator("schritt", "zeile", mode="before")
    @classmethod
    def _trimmen(cls, wert: object) -> object:
        return _getrimmt(wert)


class Abschluss(BaseModel):
    """Wie ein Auftrag endet. `gescheitert` braucht eine Meldung."""

    zustand: Literal["fertig", "gescheitert", "abgebrochen"]
    meldung: Annotated[str, Field(max_length=1000)] = ""

    @field_validator("meldung", mode="before")
    @classmethod
    def _trimmen(cls, wert: object) -> object:
        return _getrimmt(wert)


# ── Übertragung nach DFBnet ───────────────────────────────────────────────

#: Was in DFBnet einzutragen wäre. `prueferfreigabe` gibt einen geprüften
#: Bericht frei, `fallanlage` legt einen Sportgerichtsfall an.
#:
#: **Kein Mailversand.** Die alte Software kannte dafür einen fünften
#: Auftragstyp; hier gibt es ihn nicht. Schreiben werden vorbereitet und von
#: einem Menschen abgeschickt — siehe `Vorgang`.
UebertragungAktion = Literal["prueferfreigabe", "fallanlage"]

#: `selbst`: gescheitert, und der Staffelleiter hat es in DFBnet selbst geregelt.
UebertragungZustand = Literal["offen", "laeuft", "fertig", "fehler", "selbst"]


class UebertragungEinreihen(BaseModel):
    """Idempotent über `(aktion, referenz)`.

    Abhaken, Haken entfernen und wieder abhaken darf keine zwei Freigaben
    erzeugen. Eine gescheiterte Zeile wird dabei zurückgesetzt — das zweite
    Abhaken ist der Staffelleiter, der es noch einmal versucht.
    """

    aktion: UebertragungAktion
    #: Die Kennung des Spielberichts, bei der Fallanlage die des Vorgangs.
    referenz: NameFeld

    @field_validator("referenz", mode="before")
    @classmethod
    def _trimmen(cls, wert: object) -> object:
        return _getrimmt(wert)


class UebertragungAusgabe(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    aktion: UebertragungAktion
    referenz: str
    spiel_id: uuid.UUID | None
    zustand: UebertragungZustand
    versuche: int
    letzter_fehler: str
    erledigt_am: dt.datetime | None
    angelegt: dt.datetime
    #: Wem die Staffel gehoert -- mit dessen Zugang geht sie hinaus. Nur in der
    #: Antwort an den Prüfdienst gefuellt.
    konto: uuid.UUID | None = None


class GescheiterteUebertragung(UebertragungAusgabe):
    """Mit dem Spiel dazu: eine Kennung sagt niemandem, worum es geht."""

    heim: str
    gast: str
    datum: dt.date
    staffel: str
    #: Die erste Zeile von `letzter_fehler`, und der Rest davon.
    grund: str
    einzelheiten: str
    dfbnet_adresse: str


class UebertragungStand(BaseModel):
    """Was die Warteschlange tut — für den Streifen über der Liste."""

    pausiert: bool
    offen: int
    laeuft: int
    fertig: int
    fehler: int
    #: Vom Staffelleiter in DFBnet selbst geregelt.
    selbst: int
    #: Ob der Pruefdienst in DFBnet eintragen darf -- der zweite Schalter,
    #: `PRUEFDIENST_DARF_SCHREIBEN` in seiner Umgebung. `None`: unbekannt.
    darf_schreiben: bool | None = None
    #: Nur die gescheiterten, ausgeschrieben. Sie sind das Einzige, wozu
    #: jemand etwas tun muss.
    fehlerhafte: list[GescheiterteUebertragung]


class UebertragungAbschluss(BaseModel):
    zustand: Literal["fertig", "fehler"]
    meldung: Annotated[str, Field(max_length=1000)] = ""
    #: Das Aktenzeichen, das DFBnet dem Fall gegeben hat.
    #:
    #: Nur bei der Fallanlage und nur, wenn es auf der Seite stand. Es landet
    #: am Vorgang, denn aus ihm entsteht die Mail an den Sportrichter -- bis
    #: hierher endete es in einer Meldungszeile, und das Schreiben liess sich
    #: danach nicht vorbereiten.
    aktenzeichen: Annotated[str, Field(max_length=60)] = ""

    @field_validator("meldung", "aktenzeichen", mode="before")
    @classmethod
    def _trimmen(cls, wert: object) -> object:
        return _getrimmt(wert)


class Pause(BaseModel):
    pausiert: bool


# ── DFBnet-Zugang ─────────────────────────────────────────────────────────


class ZugangSetzen(BaseModel):
    """Was der Staffelleiter einträgt. Das Passwort kommt nie zurück."""

    benutzer: NameFeld
    passwort: Annotated[str, Field(min_length=1, max_length=200)]

    @field_validator("benutzer", mode="before")
    @classmethod
    def _trimmen(cls, wert: object) -> object:
        return _getrimmt(wert)


class ZugangStand(BaseModel):
    """Ob etwas hinterlegt ist, und für wen — mehr verrät diese Antwort nicht."""

    gespeichert: bool
    benutzer: str
    #: Ob ein Schlüssel in der Umgebung steht. Ohne ihn lässt sich nichts
    #: ablegen, und das soll die Oberfläche sagen können, bevor jemand tippt.
    schluessel_vorhanden: bool


class ZugangGeheim(BaseModel):
    """Die Antwort für den Prüfdienst — und nur für ihn.

    Der einzige Ort, an dem das Passwort wieder herauskommt. Der Endpunkt
    dazu antwortet nur dem Konto des Prüfdienstes.
    """

    benutzer: str
    passwort: str


# ── Ergebnisse: die Auswertung ────────────────────────────────────────────


class Posten(BaseModel):
    """Eine Zeile der Auswertung."""

    name: str
    anzahl: int
    offen: int


class SpielerKartenAusgabe(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    person: str
    pass_nr: str
    gelb: int
    gelbrot: int
    rot: int
    #: Verwarnungen in der Meisterschaft seit der letzten Sperre (§ 58 SpO).
    verwarnungen: int
    #: Die naechste Gelbe sperrt.
    vorwarnung: bool


class MannschaftKartenAusgabe(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    mannschaft: str
    gelb: int
    gelbrot: int
    rot: int
    #: Gespielte Spiele dieser Mannschaft -- ausgefallene zaehlen nicht.
    spiele: int
    #: Gelb 1, Gelb-Rot 3, Rot 5. Weniger ist fairer.
    fairness: int
    spieler: list[SpielerKartenAusgabe]


class KartenzahlAusgabe(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    gelb: int
    gelbrot: int
    rot: int


class PartieAusgabe(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    datum: dt.date
    heim: str
    gast: str
    ergebnis: str


class MonatAusgabe(KartenzahlAusgabe):
    #: "2026-09"
    monat: str
    spiele: int
    mit_ergebnis: int
    tore: int


class SpielabschnittAusgabe(KartenzahlAusgabe):
    wort: str


class MannschaftToreAusgabe(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    mannschaft: str
    spiele: int
    tore: int
    gegentore: int


class StaffelZahlenAusgabe(KartenzahlAusgabe):
    staffel: str
    spiele: int
    mit_ergebnis: int
    tore: int
    befunde: int


class SaisonAusgabe(KartenzahlAusgabe):
    """Die gespielten Spiele in Zahlen.

    `mit_ergebnis` steht neben `spiele`, weil die beiden auseinanderfallen
    koennen: ein abgebrochenes Spiel hat Karten, aber kein Ergebnis. Tore je
    Spiel rechnen mit dem einen, Karten je Spiel mit dem anderen.
    """

    spiele: int
    mit_ergebnis: int
    tore: int
    heimsiege: int
    remis: int
    auswaertssiege: int
    ohne_karte: int
    torreichstes: PartieAusgabe | None
    hoechster_sieg: PartieAusgabe | None
    monate: list[MonatAusgabe]
    abschnitte: list[SpielabschnittAusgabe]
    mannschaften: list[MannschaftToreAusgabe]
    staffeln: list[StaffelZahlenAusgabe]


class Auswertung(BaseModel):
    """Was in dieser Saison aufgelaufen ist, gruppiert.

    Die drei Schweren stehen immer alle da, auch mit null: „keine
    kritischen" ist eine Aussage, eine fehlende Zeile nicht.
    """

    befunde: int
    offen: int
    spiele: int
    abgehakt: int
    #: Spiele, bei denen kein Befund auffiel.
    ohne_befund: int
    vorgaenge: int
    nach_schwere: list[Posten]
    nach_regel: list[Posten]
    nach_mannschaft: list[Posten]
    nach_monat: list[Posten]
