"""Was rein- und rausgeht."""

from __future__ import annotations

import datetime as dt
import uuid
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from . import ipp
from .dienst import GERAETE, Art, Essweise, Geraet, Status

PlanStatus = Literal["entwurf", "einkauf", "gekocht"]


# --- Einstellungen -------------------------------------------------------------------


class PersonEinstellung(BaseModel):
    name: str = Field(min_length=1, max_length=40)
    art: Essweise
    portionen: int = Field(ge=1, le=21)
    #: Ziel je Box, nur beim Baukasten.
    kcal: float | None = Field(default=None, ge=200, le=3000)
    eiweiss: float | None = Field(default=None, ge=0, le=300)


def _personen() -> list[PersonEinstellung]:
    return [
        PersonEinstellung(name="Person 1", art="baukasten", portionen=10, kcal=1200, eiweiss=60),
        PersonEinstellung(name="Person 2", art="gerichte", portionen=5),
    ]


class Einstellungen(BaseModel):
    personen: list[PersonEinstellung] = Field(default_factory=_personen, min_length=1, max_length=6)
    #: 0 = Montag ... 6 = Sonntag
    kochtag: int = Field(default=6, ge=0, le=6)
    geraete: list[Geraet] = Field(default_factory=lambda: list(GERAETE))
    herdplatten: int = Field(default=4, ge=1, le=8)
    bleche: int = Field(default=2, ge=1, le=4)
    koeche: int = Field(default=1, ge=1, le=3)
    budget_monat: float = Field(default=600, ge=0, le=10_000)
    zeit_max_min: int = Field(default=120, ge=30, le=480)
    #: Fehlen Ideen zum Probieren, fragt das Modul selbst bei Gemini nach.
    ideen_selbst: bool = True
    #: IPP-Drucker im Heimnetz fuer die Etiketten: IP, Name oder ipp://-Adresse.
    drucker: str = Field(default="", max_length=200)

    @field_validator("drucker")
    @classmethod
    def _drucker_ist_eine_adresse(cls, wert: str) -> str:
        wert = wert.strip()
        if wert:
            ipp.adresse(wert)
        return wert

    @field_validator("personen")
    @classmethod
    def _namen_eindeutig(cls, personen: list[PersonEinstellung]) -> list[PersonEinstellung]:
        namen = [p.name.strip().casefold() for p in personen]
        if len(set(namen)) != len(namen):
            raise ValueError("Jeder Name nur einmal")
        return personen


# --- Naehrwerte, Zutaten, Lebensmittel -------------------------------------------------


class NaehrwerteAusgabe(BaseModel):
    kcal: float
    eiweiss: float
    fett: float
    kh: float


class LebensmittelAusgabe(BaseModel):
    code: str
    name: str
    #: Je 100 g.
    naehrwerte: NaehrwerteAusgabe | None
    quelle: Literal["bls", "off", "hand"]
    packung_g: int | None = None


class LebensmittelEingabe(BaseModel):
    """Von der Packung abgetippt, je 100 g."""

    name: str = Field(min_length=1, max_length=200)
    kcal: float = Field(ge=0, le=900)
    eiweiss: float = Field(ge=0, le=100)
    fett: float = Field(ge=0, le=100)
    kh: float = Field(ge=0, le=100)


class ZutatAusgabe(BaseModel):
    id: uuid.UUID
    name: str
    lebensmittel: LebensmittelAusgabe | None
    geprueft: bool
    packung_g: int | None
    packung_preis: float | None
    preis_netto: bool
    vorrat: bool
    #: Brutto.
    preis_je_kg: float | None
    rezepte: int


class ZutatAendern(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=80)
    lebensmittel: str | None = Field(default=None, max_length=40)
    packung_g: int | None = Field(default=None, ge=1, le=100_000)
    packung_preis: float | None = Field(default=None, ge=0, le=10_000)
    preis_netto: bool | None = None
    vorrat: bool | None = None


# --- Rezepte ------------------------------------------------------------------------


class SchrittDaten(BaseModel):
    text: str = Field(min_length=1, max_length=300)
    geraet: Geraet
    aktiv_min: int = Field(ge=0, le=240)
    passiv_min: int = Field(default=0, ge=0, le=720)
    temperatur: int | None = Field(default=None, ge=30, le=300)


class ZutatImRezept(BaseModel):
    zutat_id: uuid.UUID
    name: str
    gramm: float
    #: Ohne Naehrwerte zaehlt das Rezept nicht mit.
    zugeordnet: bool


class RezeptAusgabe(BaseModel):
    id: uuid.UUID
    name: str
    art: Art
    kueche: str
    beschreibung: str
    status: Status
    portionen: int
    ertrag_faktor: float
    herkunft: str
    zutaten: list[ZutatImRezept]
    schritte: list[SchrittDaten]
    #: Bausteine je 100 g gekocht, Gerichte je Portion.
    naehrwerte: NaehrwerteAusgabe | None
    #: Wie bei den Naehrwerten.
    kosten: float | None
    dauer_min: int
    gut: int
    schlecht: int


class ZutatEingabe(BaseModel):
    name: str = Field(min_length=1, max_length=80)
    gramm: float = Field(gt=0, le=10_000)


class RezeptEingabe(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    art: Art
    kueche: str = Field(default="gemischt", max_length=40)
    beschreibung: str = Field(default="", max_length=400)
    portionen: int = Field(ge=1, le=20)
    ertrag_faktor: float = Field(default=1.0, ge=0.2, le=4)
    zutaten: list[ZutatEingabe] = Field(min_length=1, max_length=40)
    schritte: list[SchrittDaten] = Field(min_length=1, max_length=30)


class StatusEingabe(BaseModel):
    status: Status


class BewertungEingabe(BaseModel):
    gut: bool
    #: Die Woche, in der es gegessen wurde - jede Woche zaehlt einmal.
    plan_id: uuid.UUID | None = None


# --- Plan ---------------------------------------------------------------------------


class TeilAusgabe(BaseModel):
    art: Art
    rezept_id: uuid.UUID
    name: str
    gramm: float


class BoxAusgabe(BaseModel):
    nummer: int
    #: 1 bis 5 - zwei Boxen am Tag.
    tag: int
    person: str
    probe: bool
    teile: list[TeilAusgabe]
    naehrwerte: NaehrwerteAusgabe | None
    kosten: float
    preise_fehlen: bool


class GerichtAusgabe(BaseModel):
    person: str
    rezept_id: uuid.UUID
    name: str
    portionen: int
    probe: bool
    naehrwerte: NaehrwerteAusgabe | None
    kosten: float
    preise_fehlen: bool


class LueckeAusgabe(BaseModel):
    person: str
    art: Art
    text: str


class PostenAusgabe(BaseModel):
    zutat_id: uuid.UUID
    name: str
    gramm: float
    packungen: int
    text: str
    kosten: float | None
    vorrat: bool


class PlanAusgabe(BaseModel):
    id: uuid.UUID
    kochtag: dt.date
    status: PlanStatus
    boxen: list[BoxAusgabe]
    gerichte: list[GerichtAusgabe]
    luecken: list[LueckeAusgabe]
    einkauf: list[PostenAusgabe]
    #: Ganze Packungen, brutto.
    kosten_einkauf: float
    preise_fehlen: bool
    budget_woche: float
    dauer_min: int
    zeit_max_min: int
    schritt: int


class TauschEingabe(BaseModel):
    rezept_id: uuid.UUID


class PlanStatusEingabe(BaseModel):
    status: PlanStatus


class GewogenEingabe(BaseModel):
    rezept_id: uuid.UUID
    gramm: float | None = Field(default=None, gt=0, le=50_000)


class SchrittEingabe(BaseModel):
    schritt: int = Field(ge=0, le=500)


class KochschrittAusgabe(BaseModel):
    nummer: int
    start: int
    uhr: str
    rezept_id: str
    rezept: str
    text: str
    geraet: Geraet
    temperatur: int | None
    aktiv_min: int
    passiv_min: int
    timer_min: int | None
    #: Beim ersten Schritt eines Rezepts: was abgewogen wird.
    zutaten: list[str] = Field(default_factory=list)


class PackteilAusgabe(BaseModel):
    """Was von einem Rezept in die Boxen kommt."""

    rezept_id: uuid.UUID
    name: str
    art: Art
    geplant_g: float
    gewogen_g: float | None
    #: Je Box oder Portion, in der Reihenfolge der Boxen.
    portionen: list[float]


class AblaufAusgabe(BaseModel):
    schritte: list[KochschrittAusgabe]
    dauer_min: int
    packen: list[PackteilAusgabe]
    schritt: int


# --- Ideen und Stand -------------------------------------------------------------------


class WunschEingabe(BaseModel):
    art: Art
    anzahl: int = Field(ge=1, le=4)


class AuftragEingabe(BaseModel):
    wuensche: list[WunschEingabe] = Field(min_length=1, max_length=5)
    freitext: str = Field(default="", max_length=300)


class AuftragAusgabe(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    wuensche: list[WunschEingabe]
    freitext: str
    zustand: str
    fehler: str | None
    selbst: bool
    ergebnis: int
    angelegt: dt.datetime


class Bewertbar(BaseModel):
    """Aus der letzten Woche, noch ohne Urteil."""

    plan_id: uuid.UUID
    rezept: RezeptAusgabe
    probe: bool


class Stand(BaseModel):
    """Alles fuer die erste Seite in einer Antwort."""

    eingerichtet: bool
    schluessel: bool
    #: Die Woche, die als Naechstes eingekauft und gekocht wird.
    plan: PlanAusgabe | None
    #: Die Woche, aus der gerade gegessen wird.
    woche: PlanAusgabe | None
    bewerten: list[Bewertbar]
    ideen: list[RezeptAusgabe]
    proben: list[RezeptAusgabe]
    auftraege: list[AuftragAusgabe]
    #: Warum die Warteschlange gerade wartet.
    hindernis: str | None
    bewaehrt: dict[str, int]
    quelle_naehrwerte: str
    #: Ein Drucker ist eingetragen - beim Packen druckt der Pi die Etiketten selbst.
    drucker: bool = False


# --- Etiketten -------------------------------------------------------------------------


class DruckEingabe(BaseModel):
    #: Wohin der QR-Code zeigt, wenn keine oeffentliche Adresse eingestellt ist -
    #: die Oberflaeche schickt ihre eigene.
    basis: str | None = Field(default=None, max_length=200)
    #: Nur fuer ein einzelnes Rezept.
    anzahl: int = Field(default=1, ge=1, le=96)


class DruckAusgabe(BaseModel):
    etiketten: int
    blaetter: int


class DruckerEingabe(BaseModel):
    adresse: str = Field(min_length=1, max_length=200)


class DruckerAusgabe(BaseModel):
    modell: str
    #: ``application/pdf``, ``image/pwg-raster`` - oder nichts, was der Pi liefern kann.
    format: str | None
