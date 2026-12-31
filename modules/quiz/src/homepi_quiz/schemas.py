"""Der Vertrag nach aussen.

Was hier steht, landet im OpenAPI-Schema - und damit in der generischen
Ansicht des Frontends und in jedem erzeugten Client. Aenderungen hier sind
Aenderungen an der Schnittstelle.

Zwei Sorten Ausgabe, und der Unterschied ist der Kern dieses Artefakts:

* ``Steuerung`` und ``FrageAusgabe`` gehen nur an die Leitung (mit Konto) und
  enthalten die Loesungen.
* ``Rundenstand`` geht an jeden, der den Code kennt - Spieler und
  Anzeigetafel. Er enthaelt die Loesung erst, wenn die Frage aufgeloest ist,
  und von den Mitspielern nur Name und Punkte.
"""

from __future__ import annotations

import datetime as dt
import uuid
from typing import Annotated, Literal, Self

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

# ------------------------------------------------------------- Bausteine


def _trimmen(wert: object) -> object:
    return " ".join(wert.split()) if isinstance(wert, str) else wert


Kurztext = Annotated[str, Field(min_length=1, max_length=200)]

Fragetyp = Literal[
    "freitext",
    "zahl",
    "schaetzung",
    "auswahl",
    "buzzer",
    "bild",
    "hotspot",
    "sortieren",
    "zuordnen",
    "bildauswahl",
]
Rundenstatus = Literal["lobby", "laeuft", "beendet"]
Phase = Literal["keine", "bereit", "offen", "gesperrt", "aufgeloest"]


class _Getrimmt(BaseModel):
    """Trimmt jeden Text, bevor die Laenge geprueft wird - sonst ginge eine
    Antwort aus drei Leerzeichen als Text durch."""

    @model_validator(mode="before")
    @classmethod
    def _texte_trimmen(cls, werte: object) -> object:
        # Als Modell-Validator und nicht je Feld: ein Feld-Validator auf "*"
        # erfasste auch ``typ``, und das verbietet Pydantic fuer das Feld, an
        # dem es die Fragetypen unterscheidet.
        if not isinstance(werte, dict):
            return werte
        return {
            schluessel: (
                [_trimmen(eintrag) for eintrag in wert]
                if isinstance(wert, list)
                else _trimmen(wert)
            )
            for schluessel, wert in werte.items()
        }


# --------------------------------------------------------- Fragedaten
#
# Je Typ ein eigenes Modell mit dem Feld ``typ`` als Unterscheidung. Damit
# meldet ein falsches Feld eine 422 mit Namen, statt still ignoriert zu werden.


class FreitextDaten(_Getrimmt):
    """Freie Eingabe. Richtig ist, was einer der Loesungen gleicht - ohne
    Ruecksicht auf Gross- und Kleinschreibung und Leerzeichen."""

    typ: Literal["freitext"] = "freitext"
    #: Leer: die Leitung bewertet von Hand - so kommen Battle.Net-Fragen
    #: ohne hinterlegte Loesung herein.
    loesungen: list[Kurztext] = Field(default_factory=list, max_length=20)


class ZahlDaten(_Getrimmt):
    typ: Literal["zahl"] = "zahl"
    loesung: float = Field(allow_inf_nan=False)
    toleranz: float = Field(default=0, ge=0, allow_inf_nan=False)
    einheit: str = Field(default="", max_length=20)


class SchaetzDaten(_Getrimmt):
    """Schaetzfrage mit Schieberegler. Wer am naechsten liegt, gewinnt."""

    typ: Literal["schaetzung"] = "schaetzung"
    # Endlich: ein Regler bis "unendlich" laesst sich nicht schieben.
    minimum: float = Field(allow_inf_nan=False)
    maximum: float = Field(allow_inf_nan=False)
    schritt: float = Field(default=1, gt=0, allow_inf_nan=False)
    loesung: float = Field(allow_inf_nan=False)
    einheit: str = Field(default="", max_length=20)

    @model_validator(mode="after")
    def _bereich(self) -> SchaetzDaten:
        if self.minimum >= self.maximum:
            raise ValueError("Das Minimum muss kleiner als das Maximum sein")
        if not self.minimum <= self.loesung <= self.maximum:
            raise ValueError("Die Lösung muss zwischen Minimum und Maximum liegen")
        return self


class Option(_Getrimmt):
    text: Kurztext
    richtig: bool = False


class AuswahlDaten(_Getrimmt):
    """Eine oder mehrere richtige Optionen. Bei mehreren kreuzen die Spieler
    mehrere an, sonst genau eine."""

    typ: Literal["auswahl"] = "auswahl"
    optionen: list[Option] = Field(min_length=2, max_length=8)

    @model_validator(mode="after")
    def _eine_richtig(self) -> AuswahlDaten:
        if not any(option.richtig for option in self.optionen):
            raise ValueError("Mindestens eine Option muss richtig sein")
        return self


class BuzzerDaten(_Getrimmt):
    """Wer zuerst drueckt, antwortet muendlich. Die Loesung steht nur als
    Hilfe fuer die Leitung da - bewertet wird von Hand."""

    typ: Literal["buzzer"] = "buzzer"
    loesung: str = Field(default="", max_length=200)


class BildDaten(_Getrimmt):
    """Bildfrage: ein Bild, eine freie Antwort. Ohne Loesungen bewertet die
    Leitung von Hand."""

    typ: Literal["bild"] = "bild"
    loesungen: list[Kurztext] = Field(default_factory=list, max_length=20)


class Ziel(BaseModel):
    """Kreis auf dem Bild, in Prozent von Breite und Hoehe."""

    x: float = Field(ge=0, le=100)
    y: float = Field(ge=0, le=100)
    radius: float = Field(default=8, gt=0, le=50)


class HotspotDaten(BaseModel):
    typ: Literal["hotspot"] = "hotspot"
    ziele: list[Ziel] = Field(min_length=1, max_length=10)


class SortierDaten(_Getrimmt):
    """Die Elemente in der richtigen Reihenfolge. Die Spieler bekommen sie
    gemischt."""

    typ: Literal["sortieren"] = "sortieren"
    elemente: list[Kurztext] = Field(min_length=2, max_length=8)


class Paar(_Getrimmt):
    links: Kurztext
    rechts: Kurztext


class ZuordnenDaten(_Getrimmt):
    """Jedem Begriff links das passende Gegenstueck rechts zuordnen. Die
    rechte Seite bekommen die Spieler gemischt."""

    typ: Literal["zuordnen"] = "zuordnen"
    paare: list[Paar] = Field(min_length=2, max_length=8)

    @model_validator(mode="after")
    def _eindeutig(self) -> ZuordnenDaten:
        for seite in ("links", "rechts"):
            werte = [getattr(paar, seite).casefold() for paar in self.paare]
            if len(set(werte)) != len(werte):
                raise ValueError(f"Jeder Eintrag {seite} darf nur einmal vorkommen")
        return self


class BildOption(_Getrimmt):
    """Eine Antwort als Bild. Das Bild selbst liegt als Medium ``option-<n>``
    an der Frage; hier steht nur, ob sie richtig ist, und ein Alternativtext."""

    text: str = Field(default="", max_length=80)
    richtig: bool = False


class BildauswahlDaten(_Getrimmt):
    """Wie die Auswahl, nur dass die Antworten Bilder sind."""

    typ: Literal["bildauswahl"] = "bildauswahl"
    optionen: list[BildOption] = Field(min_length=2, max_length=6)

    @model_validator(mode="after")
    def _eine_richtig(self) -> BildauswahlDaten:
        if not any(option.richtig for option in self.optionen):
            raise ValueError("Mindestens ein Bild muss richtig sein")
        return self


FrageDaten = Annotated[
    FreitextDaten
    | ZahlDaten
    | SchaetzDaten
    | AuswahlDaten
    | BuzzerDaten
    | BildDaten
    | HotspotDaten
    | SortierDaten
    | ZuordnenDaten
    | BildauswahlDaten,
    Field(discriminator="typ"),
]


# ------------------------------------------------------------- Kataloge


class KatalogEingabe(_Getrimmt):
    titel: Annotated[str, Field(min_length=1, max_length=120)]
    beschreibung: str = Field(default="", max_length=500)


class KatalogAusgabe(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    titel: str
    beschreibung: str
    anzahl_fragen: int = 0
    geaendert: dt.datetime
    #: Jeder darf daraus ohne Konto eine Runde starten.
    freigegeben: bool = False


class FrageEingabe(_Getrimmt):
    text: Annotated[str, Field(min_length=1, max_length=500)]
    kategorie: str = Field(default="", max_length=60)
    punkte: int = Field(default=1, ge=1, le=100)
    #: Sekunden. Ohne Zeitlimit laeuft die Frage, bis die Leitung sperrt.
    zeitlimit: int | None = Field(default=None, ge=5, le=600)
    daten: FrageDaten


class VerweisQuelle(BaseModel):
    """Woher eine verlinkte Frage kommt - dort wird sie bearbeitet."""

    katalog_id: uuid.UUID
    titel: str


class Herkunftsangabe(BaseModel):
    """Eine Kopie, deren Quelle geloescht wurde."""

    quelle: str
    seit: dt.datetime


class VerweiseEingabe(BaseModel):
    fragen: list[uuid.UUID] = Field(min_length=1, max_length=300)


class FrageAusgabe(BaseModel):
    """Eine Frage samt Loesung - nur fuer die Leitung."""

    id: uuid.UUID
    position: int
    text: str
    kategorie: str
    punkte: int
    zeitlimit: int | None
    hat_bild: bool
    #: Weitere Medien an der Frage: ``ton`` und ``option-<n>`` (Bildauswahl).
    medien: list[str] = Field(default_factory=list)
    daten: FrageDaten
    #: Verlinkt aus einem anderen Katalog - None bei eigenen Fragen.
    verlinkt_aus: VerweisQuelle | None = None
    #: Aus einem Verweis entstanden, als die Quelle geloescht wurde.
    herkunft: Herkunftsangabe | None = None
    #: Zuletzt in einer (anderen) Runde aufgeloest - None, wenn nie.
    gespielt: dt.datetime | None = None


class KatalogDetail(KatalogAusgabe):
    fragen: list[FrageAusgabe] = Field(default_factory=list)


class Reihenfolge(BaseModel):
    fragen: list[uuid.UUID] = Field(min_length=1)


class FreierKatalog(BaseModel):
    """Was jemand ohne Konto von einem Katalog sieht: nicht die Fragen."""

    id: uuid.UUID
    titel: str
    beschreibung: str
    anzahl_fragen: int


class Freigabe(BaseModel):
    frei: bool


class ImportErgebnis(BaseModel):
    """Was beim Uebernehmen passiert ist - auch, was nicht ging."""

    katalog: KatalogDetail
    hinweise: list[str]


# ---------------------------------------------------------- Runden (Leitung)


class RundeAnlegen(BaseModel):
    katalog_id: uuid.UUID


class RundeAusgabe(BaseModel):
    id: uuid.UUID
    code: str
    katalog_id: uuid.UUID
    katalog_titel: str
    status: Rundenstatus
    anzahl_spieler: int
    angelegt: dt.datetime
    beitritt_offen: bool = True


class OhneLeitungSchalter(BaseModel):
    an: bool


class Weiter(BaseModel):
    """``nach``: die Nummer der Frage, nach der es weitergehen soll, vor der
    ersten leer. Ein doppelter Druck ueberspringt so keine Frage."""

    nach: int | None = None


class RundeStarten(BaseModel):
    katalog_id: uuid.UUID


class RundeGestartet(BaseModel):
    """Der Moderatorcode steht hier genau einmal."""

    runde: RundeAusgabe
    moderatorcode: str
    hinweise: list[str] = Field(default_factory=list)


class Zugang(BaseModel):
    code: str = Field(min_length=1, max_length=40)


class FrageWaehlen(BaseModel):
    frage_id: uuid.UUID


class Zeigen(BaseModel):
    #: Mit Zeitlimit der Frage starten. Ohne bleibt sie offen, bis gesperrt wird.
    timer: bool = True
    #: Die Zeit, die die Leitung fuer diese Runde gewaehlt hat. Geht dem
    #: Zeitlimit des Katalogs vor - und gilt auch, wo der Katalog keines hat.
    sekunden: int | None = Field(default=None, ge=5, le=600)


class BildSichtbar(BaseModel):
    sichtbar: bool


class BeitrittOffen(BaseModel):
    offen: bool


class TeamAnlegen(_Getrimmt):
    name: Annotated[str, Field(min_length=1, max_length=30)]


class TeamZuweisen(BaseModel):
    team_id: uuid.UUID | None


class BuzzerUrteil(BaseModel):
    richtig: bool


class BuzzerDruck(BaseModel):
    """Was das Handy beim Druck mitschickt."""

    #: Vom Anzeigen des Buzzers bis zum Druck, auf dem Handy gemessen. Ohne
    #: Netz - deshalb fair. Der Server glaubt es nur in Grenzen.
    reaktion_ms: int | None = Field(default=None, ge=0, le=600_000, strict=True)


class Vorratsteil(BaseModel):
    """Ein Bild, das ein Handy vorab verschluesselt laden darf."""

    #: Die Nummer der Frage, wie sie in ``OeffentlicheFrage.nummer`` steht.
    frage: int
    teil: str
    #: Was nach dem Entschluesseln darin steckt.
    mime: str
    #: Neues Bild, neue Version - und damit eine neue Adresse.
    version: str


class Handwertung(BaseModel):
    """Eine Antwort von Hand werten: als richtig oder falsch - dann rechnet der
    Dienst die Punkte samt Jokern aus - oder mit einer eigenen Punktzahl."""

    richtig: bool | None = None
    punkte: int | None = Field(default=None, ge=-1000, le=1000)

    @model_validator(mode="after")
    def _genau_eins(self) -> Self:
        if (self.richtig is None) == (self.punkte is None):
            raise ValueError("Entweder richtig/falsch oder Punkte angeben")
        return self


class Korrektur(_Getrimmt):
    punkte: int = Field(ge=-100, le=100)
    grund: str = Field(default="", max_length=120)

    @field_validator("punkte")
    @classmethod
    def _nicht_null(cls, wert: int) -> int:
        if wert == 0:
            raise ValueError("Null Punkte ändern nichts")
        return wert


class AntwortSicht(BaseModel):
    """Eine Antwort, wie die Leitung sie sieht: im Klartext und mit Bewertung."""

    id: uuid.UUID
    spieler_id: uuid.UUID
    spieler: str
    anzeige: str
    eingeloggt: bool
    punkte: int | None
    richtig: bool | None
    #: Rohwert fuer die Darstellung, etwa der Klickpunkt beim Hotspot.
    wert: dict[str, object]
    #: Bild antippen: Pixel bis zur Mitte des naechsten Ziels.
    abweichung: int | None = None


class BuzzerSicht(BaseModel):
    spieler_id: uuid.UUID
    spieler: str
    position: int
    urteil: Literal["wartet", "richtig", "falsch"]
    #: Die Zeit, nach der der Druck zaehlt. None: vor dieser Regel gedrueckt.
    reaktion_ms: int | None = None
    #: So viel Netz wurde ihm gutgeschrieben.
    ausgleich_ms: int | None = None


class SpielerSicht(BaseModel):
    id: uuid.UUID
    name: str
    punkte: int
    rang: int
    zuletzt_gesehen: dt.datetime
    #: In der letzten Dreiviertelminute gesehen - das Handy ist noch dabei.
    verbunden: bool
    team_id: uuid.UUID | None = None


class TeamPlatz(BaseModel):
    """Ein Team in der Rangliste: die Summe seiner Mitglieder."""

    id: uuid.UUID
    name: str
    punkte: int
    rang: int
    mitglieder: int


class JokerEintrag(BaseModel):
    """Ein Joker im Katalog - Name und Erklaerung fuer Leitung und Handy."""

    kennung: str
    name: str
    beschreibung: str
    gruppe: str
    ziel: bool
    einsatz: bool


class JokerWahl(BaseModel):
    #: Bekommt jeder zu Beginn.
    joker: list[str] = Field(default_factory=list, max_length=40)
    #: Gibt es nur, wenn die Leitung ihn schenkt - verdient im Lauf der Runde.
    verdienen: list[str] = Field(default_factory=list, max_length=40)


class JokerSchenken(BaseModel):
    joker: str = Field(min_length=1, max_length=20)
    spieler_id: uuid.UUID


class JokerGabeSicht(BaseModel):
    id: uuid.UUID
    joker: str
    #: Wer ihn bekommen hat - mit Team der Teamname.
    an: str
    angelegt: dt.datetime


class JokerEinsetzen(BaseModel):
    joker: str = Field(min_length=1, max_length=20)
    #: Name des Mitspielers, den der Joker trifft (Klau, Duell, Zeitdruck, Telefon).
    ziel: str | None = Field(default=None, max_length=40)
    #: Punkte der Wette.
    einsatz: int | None = None


class JokerSicht(BaseModel):
    """Ein Einsatz bei der aktuellen Frage - fuer Tafel und Leitung."""

    name: str
    joker: str
    ziel: str | None = None
    geblockt: bool = False


#: ``live`` zeigt den Beitritts-QR nur vor der ersten Frage. ``qr`` holt ihn
#: jederzeit gross auf die Tafel, ``ohne_qr`` ist ``live`` ganz ohne ihn.
Tafelansicht = Literal["live", "bloecke", "statistik", "qr", "ohne_qr"]


class TafelSchalter(BaseModel):
    ansicht: Tafelansicht


class BlockPlatz(BaseModel):
    name: str
    punkte: int
    rang: int
    #: Wem die Leitung einen Joker schenkt, wenn er den Block gewinnt -
    #: mit Teams ein Mitglied, das Geschenk gehoert dann dem Team.
    spieler_id: uuid.UUID | None = None


class BlockSicht(BaseModel):
    """Ein Themenblock: Fragen gleicher Kategorie in Folge."""

    titel: str
    anzahl: int
    gespielt: int
    fertig: bool
    rangliste: list[BlockPlatz]


class FrageQuoteSicht(BaseModel):
    nummer: int
    text: str
    kategorie: str
    richtig: int
    antworten: int
    quote: float | None


class StatistikSicht(BaseModel):
    je_frage: list[FrageQuoteSicht]
    quote: float | None
    schwerste: FrageQuoteSicht | None
    leichteste: FrageQuoteSicht | None
    #: Name -> Punkte nach jeder gespielten Frage.
    verlauf: dict[str, list[int]]
    joker: int


class Steuerung(BaseModel):
    """Alles, was die Leitung waehrend der Runde braucht."""

    runde: RundeAusgabe
    phase: Phase
    frage: FrageAusgabe | None
    fragen: list[FrageAusgabe]
    beantwortet: list[uuid.UUID]
    bild_sichtbar: bool
    frist: dt.datetime | None
    jetzt: dt.datetime
    spieler: list[SpielerSicht]
    antworten: list[AntwortSicht]
    buzzer: list[BuzzerSicht]
    #: Seit wann der Buzzer frei ist. None: Die Leitung hat ihn noch zu.
    buzzer_frei_seit: dt.datetime | None = None
    #: Ein spaeterer Druck koennte den Ersten noch ueberholen - noch kein Urteil.
    buzzer_wertet: bool = False
    teams: list[TeamPlatz] = Field(default_factory=list)
    #: Die Joker dieser Runde und ihre Einsaetze bei der aktuellen Frage.
    joker: list[str] = Field(default_factory=list)
    joker_einsaetze: list[JokerSicht] = Field(default_factory=list)
    reaktionen_an: bool = True
    #: Joker, die es nur zu verdienen gibt - und wer welchen bekommen hat.
    joker_verdienen: list[str] = Field(default_factory=list)
    joker_gaben: list[JokerGabeSicht] = Field(default_factory=list)
    tafel: Tafelansicht = "live"
    block_ende: BlockSicht | None = None
    #: Die Frage, wie die Spieler sie sehen - zum Vorlesen, schon vor dem Zeigen.
    vorlesen: OeffentlicheFrage | None = None
    #: Ohne Moderator: Bis zum Ende stehen hier weder Fragen noch Loesungen -
    #: wer leitet, spielt selbst mit.
    ohne_leitung: bool = False
    #: So viele Fragen lassen sich ohne Moderator spielen.
    ohne_leitung_fragen: int = 0


class AuswertungAntwort(BaseModel):
    spieler: str
    anzeige: str
    punkte: int | None
    richtig: bool | None


class FrageAuswertung(BaseModel):
    """Eine gespielte Frage im Rueckblick."""

    frage_id: uuid.UUID
    nummer: int
    text: str
    typ: Fragetyp
    loesung: str
    antworten: list[AuswertungAntwort]
    richtig: int
    gesamt: int


class Wiederkehrcode(BaseModel):
    """Einmal angezeigt, nirgends gespeichert ausser als Hash."""

    code: str
    gueltig_bis: dt.datetime


# ------------------------------------------------------------ Spieler


class Beitritt(_Getrimmt):
    name: Annotated[str, Field(min_length=1, max_length=24)]
    #: Nur wer von der Leitung einen Wiederkehrcode bekommen hat - nach einem
    #: verlorenen Geraet. Ohne Code ist ein vergebener Name vergeben.
    wiederkehrcode: str | None = Field(default=None, max_length=20)
    #: Pflicht, sobald die Leitung Teams angelegt hat.
    team_id: uuid.UUID | None = None


class AntwortEingabe(BaseModel):
    """Was ein Spieler abgibt. Welches Feld zaehlt, haengt am Fragetyp."""

    text: str | None = Field(default=None, max_length=200)
    zahl: float | None = None
    auswahl: list[int] | None = Field(default=None, max_length=8)
    x: float | None = Field(default=None, ge=0, le=100)
    y: float | None = Field(default=None, ge=0, le=100)
    reihenfolge: list[str] | None = Field(default=None, max_length=8)
    #: Zuordnen: Index links (als Text) -> Kennung rechts.
    zuordnung: dict[str, str] | None = Field(default=None, max_length=8)
    #: Eingeloggt heisst: fertig. Die Leitung sieht, wer noch tippt.
    eingeloggt: bool = False


class Element(BaseModel):
    kennung: str
    text: str


class Loesung(BaseModel):
    """Erst nach dem Aufloesen oeffentlich."""

    anzeige: str
    texte: list[str] = Field(default_factory=list)
    zahl: float | None = None
    toleranz: float | None = None
    optionen: list[int] = Field(default_factory=list)
    ziele: list[Ziel] = Field(default_factory=list)
    reihenfolge: list[str] = Field(default_factory=list)
    zuordnung: dict[str, str] = Field(default_factory=dict)


class OeffentlicheFrage(BaseModel):
    """Die Frage, wie Spieler und Tafel sie sehen. Ohne Loesung, solange
    nicht aufgeloest ist - und vor dem Zeigen nur Nummer und Kategorie."""

    #: Die Stelle im Katalog - auch die Kennung der Bilder im Vorrat.
    nummer: int
    anzahl: int
    #: Ohne Moderator fallen Fragen weg: die Stelle unter den gespielten.
    laufend: int | None = None
    kategorie: str
    typ: Fragetyp
    punkte: int
    text: str | None
    hat_bild: bool
    optionen: list[str] = Field(default_factory=list)
    mehrfach: bool = False
    elemente: list[Element] = Field(default_factory=list)
    minimum: float | None = None
    maximum: float | None = None
    schritt: float | None = None
    einheit: str = ""
    #: Zuordnen: die linke Seite in Reihenfolge, die rechte gemischt.
    links: list[str] = Field(default_factory=list)
    rechts: list[Element] = Field(default_factory=list)
    #: Bildauswahl: so viele Bilder, abrufbar als Medium ``option-<n>``.
    bildoptionen: list[str] = Field(default_factory=list)
    hat_ton: bool = False
    loesung: Loesung | None = None
    #: Je Option, wie viele sie angekreuzt haben - erst nach dem Aufloesen,
    #: sonst laese man an der Tafel ab, was die anderen tippen.
    verteilung: list[int] = Field(default_factory=list)


class Platz(BaseModel):
    """Eine Zeile der Rangliste - Name und Punkte, mehr nicht."""

    name: str
    punkte: int
    rang: int
    team: str | None = None


class EigeneAntwort(BaseModel):
    wert: dict[str, object]
    #: Die eigene Antwort als Text - fuer "Deine Antwort" nach dem Aufloesen.
    anzeige: str = ""
    eingeloggt: bool
    punkte: int | None
    richtig: bool | None


class JokerPaar(BaseModel):
    links: str
    rechts: str


class JokerHilfe(BaseModel):
    """Was die eigenen Joker bei der aktuellen Frage verraten - nur fuer mich."""

    weg: list[int] = Field(default_factory=list)
    spion: list[int] = Field(default_factory=list)
    buchstabe: str | None = None
    laenge: int | None = None
    bereich: list[float] | None = None
    richtung: str | None = None
    fest: Element | None = None
    paar: JokerPaar | None = None
    freilos: bool = False
    abschreiben: bool = False


class JokerMeins(BaseModel):
    verfuegbar: list[str] = Field(default_factory=list)
    #: Wie oft - ein verdienter Joker kann ein zweites Mal da sein.
    anzahl: dict[str, int] = Field(default_factory=dict)
    #: Davon die, die gerade passen (Phase, Fragetyp, Timer).
    passend: list[str] = Field(default_factory=list)
    eingesetzt: list[str] = Field(default_factory=list)
    hilfe: JokerHilfe = Field(default_factory=JokerHilfe)
    #: Die eigene Frist, wenn Joker sie verschieben (Mehr Zeit, Zeitdruck).
    frist: dt.datetime | None = None
    nachspielzeit_bis: dt.datetime | None = None
    schild: bool = False


class Zusammenfassung(BaseModel):
    """Der eigene Abend in Zahlen - erst, wenn die Runde beendet ist."""

    platz: int
    #: Von wie vielen Plaetzen - Spieler, oder Teams, wenn in Teams gespielt wurde.
    von: int
    punkte: int
    richtig: int
    gespielt: int
    serie: int
    beste_kategorie: str | None
    verlauf: list[Literal["richtig", "falsch", "offen"]]
    joker: int
    #: Mit Teams: Platz und Punkte gehoeren dem Team.
    team: str | None = None


class Reaktion(BaseModel):
    zeichen: str = Field(min_length=1, max_length=8)


class ReaktionenSchalter(BaseModel):
    an: bool


class Ich(BaseModel):
    """Was nur der Spieler selbst sieht, erkannt am Cookie."""

    name: str
    punkte: int
    rang: int
    antwort: EigeneAntwort | None
    #: Platz in der Buzzer-Reihenfolge, 1 ist dran. None: nicht gedrueckt.
    buzzer_position: int | None
    buzzer_urteil: Literal["wartet", "richtig", "falsch"] | None
    #: Punkte bei dieser Frage, weil andere falsch gebuzzert haben.
    buzzer_trost: int = 0
    team: str | None = None
    joker: JokerMeins = Field(default_factory=JokerMeins)
    zusammenfassung: Zusammenfassung | None = None


class Strittig(BaseModel):
    """Eine falsch gewertete freie Antwort - die Leitung kann sie gelten lassen."""

    id: uuid.UUID
    name: str
    anzeige: str


class Rundenstand(BaseModel):
    code: str
    titel: str
    status: Rundenstatus
    phase: Phase
    frage: OeffentlicheFrage | None
    bild_sichtbar: bool
    frist: dt.datetime | None
    #: Uhrzeit des Servers. Der Countdown rechnet damit, nicht mit der Uhr
    #: des Handys, die eine halbe Minute danebenliegen kann.
    jetzt: dt.datetime
    rangliste: list[Platz]
    anzahl_antworten: int
    #: Wer gerade dran ist, ein Name.
    buzzer: str | None
    #: Seit wann der Buzzer frei ist - zugleich die Kennung dieser Freigabe,
    #: an der das Handy merkt, dass es neu messen muss. None: noch zu.
    buzzer_frei_seit: dt.datetime | None = None
    #: Gedrueckt ist, aber wer dran ist, steht noch nicht fest.
    buzzer_wertet: bool = False
    ich: Ich | None
    #: Zur Wahl beim Beitritt und als Team-Rangliste. Leer: jeder fuer sich.
    teams: list[TeamPlatz] = Field(default_factory=list)
    beitritt_offen: bool = True
    joker: list[str] = Field(default_factory=list)
    joker_einsaetze: list[JokerSicht] = Field(default_factory=list)
    #: Schluessel zum Vorrat, je Teil der gezeigten Frage - nur, was gerade
    #: oeffentlich ist. Damit oeffnet das Handy die vorab geladenen Bilder.
    schluessel: dict[str, str] = Field(default_factory=dict)
    #: Die Auswahl an Reaktionen - und ob die Leitung sie zulaesst.
    reaktionen: list[str] = Field(default_factory=list)
    reaktionen_an: bool = True
    #: Was die Tafel zeigt - die Leitung schaltet um.
    tafel: Tafelansicht = "live"
    #: Der Block, den die aufgeloeste Frage gerade abgeschlossen hat.
    block_ende: BlockSicht | None = None
    #: Nur fuer die Tafel (``?tafel=1``) - Handys brauchen es nicht.
    bloecke: list[BlockSicht] = Field(default_factory=list)
    statistik: StatistikSicht | None = None
    #: Die Runde laeuft ohne Moderator und loest sich selbst auf.
    ohne_leitung: bool = False
    #: Nur ohne Moderator und nur fuer das Geraet, das die Runde fuehrt: ihre
    #: Kennung. Damit bekommt der eigene Mitspieler "Naechste Frage".
    leitung: uuid.UUID | None = None
    #: Ohne Moderator: auf wen die offene Frage noch wartet.
    wartet_auf: list[str] = Field(default_factory=list)
    #: Danach kommt nur noch der Endstand.
    letzte_frage: bool = False
    strittig: list[Strittig] = Field(default_factory=list)


class Uebersicht(BaseModel):
    laufende_runden: int
