"""Der Vertrag nach aussen - fuer den Trainer und fuer den Pruefdienst."""

from __future__ import annotations

import datetime as dt
import uuid
from typing import Annotated, Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

Kurz = Annotated[str, Field(max_length=200)]
Text = Annotated[str, Field(max_length=2000)]
Schwere = Literal["hinweis", "warnung", "kritisch"]


def _trimmen(wert: object) -> object:
    return " ".join(wert.split()) if isinstance(wert, str) else wert


# ── Zugang ────────────────────────────────────────────────────────────────


class ZugangSetzen(BaseModel):
    benutzer: Annotated[str, Field(min_length=1, max_length=200)]
    passwort: Annotated[str, Field(min_length=1, max_length=200)]

    @field_validator("benutzer", mode="before")
    @classmethod
    def _benutzer(cls, wert: object) -> object:
        return _trimmen(wert)


class ZugangGeheim(BaseModel):
    benutzer: str
    passwort: str


# ── Altersklassen ─────────────────────────────────────────────────────────


class AltersklasseAusgabe(BaseModel):
    schluessel: str
    name: str
    bereich: str
    freigegeben: bool
    hinweis: str


# ── Mannschaften ──────────────────────────────────────────────────────────


class MannschaftAnlegen(BaseModel):
    name: Annotated[str, Field(min_length=2, max_length=200)]
    altersklasse: Annotated[str, Field(max_length=30)] = "herren"
    spieltage: Annotated[int, Field(ge=1, le=60)] | None = None

    @field_validator("name", mode="before")
    @classmethod
    def _name(cls, wert: object) -> object:
        return _trimmen(wert)


class MannschaftAendern(BaseModel):
    """Ausgelassene Felder bleiben, wie sie sind."""

    name: Annotated[str, Field(min_length=2, max_length=200)] | None = None
    altersklasse: Annotated[str, Field(max_length=30)] | None = None
    spieltage: Annotated[int, Field(ge=1, le=60)] | None = None
    hoehere: Annotated[list[Kurz], Field(max_length=20)] | None = None
    #: Mit `hoehere` zusammen: diese Liste stimmt so.
    hoehere_bestaetigt: bool | None = None

    @field_validator("name", mode="before")
    @classmethod
    def _name(cls, wert: object) -> object:
        return _trimmen(wert)


class MannschaftAusgabe(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    altersklasse: str
    spieltage: int | None
    hoehere: list[str]
    hoehere_bestaetigt: bool
    vorschlag: list[str]


# ── Spiele ────────────────────────────────────────────────────────────────


class SpielDaten(BaseModel):
    """Ein Spiel, wie der Pruefdienst es liest. Was er nicht kennt, bleibt leer."""

    kennung: Annotated[str, Field(min_length=1, max_length=60)]
    heim: Kurz = ""
    gast: Kurz = ""
    datum: dt.date | None = None
    uhrzeit: Annotated[str, Field(max_length=5)] = ""
    spieltag: Annotated[int, Field(ge=0, le=99)] | None = None
    spielklasse: Kurz = ""
    wettbewerb: Kurz = ""


class SpielHinzufuegen(BaseModel):
    #: Link aus der Spielbericht-App oder die Kennung selbst.
    link: Annotated[str, Field(min_length=1, max_length=250)]


class BefundAusgabe(BaseModel):
    regel: str
    regelname: str
    schwere: Schwere
    paragraf: str
    text: str
    person: str
    erklaerung: str


class SpielerAusgabe(BaseModel):
    name: str
    pass_nr: str
    trikot: str
    aufstellung: Literal["startelf", "bank"]
    urteil: Literal["spielberechtigt", "pruefen", "nicht_spielberechtigt"]
    hinweis: str
    befunde: list[BefundAusgabe]


class RegelAusgabe(BaseModel):
    schluessel: str
    name: str
    paragraf: str = ""
    beschreibung: str = ""
    schwere: str = ""
    #: Die Regeldatei, aus der sie stammt - dieselbe wie beim StaffelPilot.
    quelle: str = ""


class PruefungAusgabe(BaseModel):
    gesamt: Literal["zulaessig", "pruefen", "nicht_zulaessig", "keine_aufstellung"]
    zusammenfassung: str
    spieler: list[SpielerAusgabe]
    mannschaft: list[BefundAusgabe]
    unvollstaendig: bool
    vorlaeufig: bool
    #: Geprueft wurde eine noch nicht freigegebene Aufstellung.
    entwurf: bool = False
    #: Welche hoeheren Mannschaften gezaehlt wurden - bestaetigt oder geraten.
    hoehere: list[str]
    #: Die Regeln, nach denen geprueft wurde. Dieselben wie beim Staffelleiter.
    regeln: list[RegelAusgabe]
    geprueft: dt.datetime


class GegnerAusgabe(BaseModel):
    """Die Gegenpruefung nach dem Spiel - nur Befunde, keine Aufstellung."""

    gegner: str
    gesamt: Literal["sauber", "pruefen", "verstoss", "keine_aufstellung"]
    zusammenfassung: str
    befunde: list[BefundAusgabe]
    #: Aus den Namen abgeleitet - bestaetigen kann sie hier niemand.
    hoehere: list[str]
    #: Was sich nicht pruefen liess.
    luecken: list[str]
    geprueft: dt.datetime


class SpielAusgabe(SpielDaten):
    id: uuid.UUID
    mannschaft_id: uuid.UUID
    pruefung: PruefungAusgabe | None = None
    gegner: GegnerAusgabe | None = None


# ── Auftraege ─────────────────────────────────────────────────────────────


class AuftragAusgabe(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    konto: uuid.UUID
    art: str
    mannschaft_id: uuid.UUID
    spiel_id: uuid.UUID | None
    angaben: dict[str, Any]
    zustand: str
    schritt: str
    fortschritt: int
    meldung: str
    angelegt: dt.datetime
    geaendert: dt.datetime


class Fortschritt(BaseModel):
    schritt: Annotated[str, Field(max_length=200)] = ""
    fortschritt: Annotated[int, Field(ge=0, le=100)] = 0


class Abschluss(BaseModel):
    zustand: Literal["fertig", "gescheitert"]
    meldung: Annotated[str, Field(max_length=1000)] = ""


class SpieleEinspielen(BaseModel):
    spiele: list[SpielDaten] = Field(max_length=200)


class SpielerRoh(BaseModel):
    name: Kurz
    pass_nr: Kurz = ""
    trikot: Annotated[str, Field(max_length=5)] = ""
    aufstellung: Literal["startelf", "bank"] = "startelf"


class BefundRoh(BaseModel):
    regel: Kurz
    regelname: Kurz = ""
    schwere: Kurz = "warnung"
    paragraf: Kurz = ""
    text: Text = ""
    person: Kurz = ""
    pass_nr: Kurz = ""


class ErgebnisEinspielen(BaseModel):
    """Was der Pruefdienst nach einer Pruefung schickt."""

    spiel: SpielDaten
    spieler: list[SpielerRoh] = Field(max_length=40)
    befunde: list[BefundRoh] = Field(max_length=200)
    regeln: list[RegelAusgabe] = Field(default_factory=list, max_length=200)
    hoehere: list[Kurz] = Field(default_factory=list, max_length=20)
    vorschlag_hoehere: list[Kurz] = Field(default_factory=list, max_length=20)
    #: Die Aufstellung ist in DFBnet noch nicht freigegeben.
    entwurf: bool = False


class GegnerEinspielen(BaseModel):
    """Was der Pruefdienst nach einer Gegenpruefung schickt."""

    gegner: Kurz = ""
    anzahl: Annotated[int, Field(ge=0, le=40)] = 0
    befunde: list[BefundRoh] = Field(max_length=200)
    hoehere: list[Kurz] = Field(default_factory=list, max_length=20)
    luecken: list[Text] = Field(default_factory=list, max_length=50)


# ── Kaderplaner ───────────────────────────────────────────────────────────


class KaderEinspielen(BaseModel):
    """Die Spielerliste einer Mannschaft. Was darin steht, lesen nur die
    Regeln - hier geht sie durch, wie sie kommt."""

    kennung: Annotated[str, Field(max_length=60)] = ""
    datum: Annotated[str, Field(max_length=10)] = ""
    wappen: Kurz = ""
    spieler: list[dict[str, Any]] = Field(max_length=400)
    spiele: list[dict[str, Any]] = Field(default_factory=list, max_length=5000)


class KaderAusgabe(BaseModel):
    anzahl: int
    geholt: dt.datetime
    #: Seitdem wurde gespielt.
    veraltet: bool


class PlanerMannschaft(BaseModel):
    id: uuid.UUID
    name: str
    kader: KaderAusgabe | None
    #: Der letzte Abruf der Spielerliste - er traegt den Grund, wenn er scheiterte.
    auftrag: AuftragAusgabe | None


class PlanerSpieler(BaseModel):
    pass_nr: str
    name: str
    mannschaften: list[uuid.UUID]


class PlanerSpiel(SpielDaten):
    id: uuid.UUID
    mannschaft_id: uuid.UUID


class Planer(BaseModel):
    zugang: bool
    mannschaften: list[PlanerMannschaft]
    spieler: list[PlanerSpieler]
    #: Die kommenden Spiele aller Mannschaften, das naechste zuerst.
    spiele: list[PlanerSpiel]
    hinweise: list[str]
    pruefdienst: Literal["bereit", "still", "fehlt"]


class SimulationStarten(BaseModel):
    pass_nr: Annotated[str, Field(min_length=1, max_length=50)]
    #: Die Spiele, in denen der Spieler auflaufen soll.
    spiele: list[uuid.UUID] = Field(default_factory=list, max_length=100)


class SimulationAngaben(BaseModel):
    """Was der Pruefdienst zum Vorausrechnen braucht."""

    heute: dt.date
    pass_nr: str
    gewaehlt: list[str]
    mannschaften: list[dict[str, Any]]
    spiele: list[dict[str, Any]]


class StammspielerRoh(BaseModel):
    mannschaft: Kurz
    eigene: int
    spiele: int


class SimulationSpielRoh(BaseModel):
    id: uuid.UUID
    befunde: list[BefundRoh] = Field(max_length=100)
    liste: Literal["ja", "nein", "unbekannt"]
    stammspieler: StammspielerRoh | None = None
    befreit: bool = False
    frei_ab: dt.date | None = None


class SimulationMannschaftRoh(BaseModel):
    id: uuid.UUID
    liste: Literal["ja", "nein", "unbekannt"]
    frei_ab: dt.date | None = None


class SimulationEinspielen(BaseModel):
    """Was der Pruefdienst ausgerechnet hat."""

    name: Kurz
    u23: bool
    #: Ab diesem Tag gelten die Angaben je Mannschaft.
    ab: dt.date
    spiele: list[SimulationSpielRoh] = Field(max_length=200)
    mannschaften: list[SimulationMannschaftRoh] = Field(max_length=50)


class SimulationSpiel(BaseModel):
    spiel_id: uuid.UUID
    urteil: Literal["spielberechtigt", "pruefen", "nicht_spielberechtigt"]
    befunde: list[BefundAusgabe]
    hinweise: list[str]
    frei_ab: dt.date | None


class SimulationMannschaft(BaseModel):
    mannschaft_id: uuid.UUID
    frei_ab: dt.date | None


class SimulationAusgabe(BaseModel):
    name: str
    u23: bool
    ab: dt.date
    spiele: list[SimulationSpiel]
    mannschaften: list[SimulationMannschaft]


# ── Ueberblick ────────────────────────────────────────────────────────────


class Ueberblick(BaseModel):
    zugang: str | None
    mannschaften: list[MannschaftAusgabe]
    spiele: list[SpielAusgabe]
    #: Je Mannschaft das naechste Spiel, falls eines ansteht.
    naechste: dict[str, uuid.UUID]
    #: Die offenen und der zuletzt abgeschlossene - der traegt die Meldung,
    #: wenn etwas schiefging.
    auftraege: list[AuftragAusgabe]
    pruefdienst: Literal["bereit", "still", "fehlt"]
    altersklassen: list[AltersklasseAusgabe]
