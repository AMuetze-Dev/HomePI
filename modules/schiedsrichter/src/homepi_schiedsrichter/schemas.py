"""Der Vertrag nach aussen.

Was hier steht, landet im OpenAPI-Schema - und damit in der generischen
Ansicht des Frontends. Geld geht als `Decimal` hin und her, in JSON als Text
("12.30"), damit kein Cent im Fliesskomma verloren geht.
"""

from __future__ import annotations

import datetime as dt
import uuid
from decimal import Decimal
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

Betrag = Annotated[Decimal, Field(ge=0, max_digits=9, decimal_places=2)]
Strecke = Annotated[Decimal, Field(ge=0, max_digits=7, decimal_places=1)]
Rolle = Literal["SR", "SRA1", "SRA2"]
Kurz = Annotated[str, Field(max_length=200)]


# ── DFBnet ────────────────────────────────────────────────────────────────


class Anschrift(BaseModel):
    strasse: Kurz = ""
    plz: Annotated[str, Field(max_length=10)] = ""
    ort: Kurz = ""


class Spielstaette(Anschrift):
    name: Kurz = ""


class Gespannmitglied(Anschrift):
    rolle: Rolle
    name: Kurz


class SpielDaten(BaseModel):
    """Ein Spiel, wie der Pruefdienst es aus "Eigene Daten" liest."""

    kennung: Annotated[str, Field(min_length=1, max_length=100)]
    datum: dt.date
    uhrzeit: Annotated[str, Field(pattern=r"^\d{1,2}:\d{2}$")]
    heim: Kurz
    gast: Kurz
    spielklasse: Kurz = ""
    mannschaftsart: Kurz = ""
    spielstaette: Spielstaette = Field(default_factory=Spielstaette)
    gespann: list[Gespannmitglied] = Field(default_factory=list, max_length=3)


class SpielAusgabe(SpielDaten):
    id: uuid.UUID


class SpieleEinspielen(BaseModel):
    auftrag_id: uuid.UUID
    spiele: list[SpielDaten] = Field(max_length=500)


# ── Zugang und Auftraege ──────────────────────────────────────────────────


class ZugangSetzen(BaseModel):
    benutzer: Annotated[str, Field(min_length=1, max_length=200)]
    passwort: Annotated[str, Field(min_length=1, max_length=200)]

    @field_validator("benutzer", mode="before")
    @classmethod
    def _trimmen(cls, wert: object) -> object:
        return wert.strip() if isinstance(wert, str) else wert


class ZugangGeheim(BaseModel):
    benutzer: str
    passwort: str


class AuftragAusgabe(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    konto: uuid.UUID
    art: str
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


class Ueberblick(BaseModel):
    """Alles, was die Seite beim Oeffnen braucht - in einer Anfrage."""

    zugang: str | None
    spiele_geholt: dt.datetime | None
    spiele: list[SpielAusgabe]
    auftrag: AuftragAusgabe | None
    pruefdienst: Literal["bereit", "still", "fehlt"]


# ── Strecken ──────────────────────────────────────────────────────────────


class Oepnv(BaseModel):
    betrag: Decimal
    text: str
    stufe: str
    zonen: int
    minuten: int
    grund: str


class StreckeAusgabe(BaseModel):
    rolle: Rolle
    start: str
    ziel: str
    km: Decimal | None
    oepnv: Oepnv | None
    #: Was nicht ging, in einem Satz. Leer, wenn alles da ist.
    hinweis: str
    google_kfz: str
    google_oepnv: str


# ── Quittung ──────────────────────────────────────────────────────────────


class SaetzeEingabe(BaseModel):
    fahrer_km: Betrag = Decimal("0.30")
    mitfahrer_km: Betrag = Decimal("0.03")


class Spesenvorgabe(BaseModel):
    klasse: str
    sr: Decimal
    sra: Decimal


class Vorgaben(BaseModel):
    """Was fuer ein Spiel vorgeschlagen wird, bevor gerechnet wird."""

    km_abrechnung: bool
    spesen: Spesenvorgabe | None
    saetze: SaetzeEingabe
    ort_und_datum: str


class Kopf(BaseModel):
    datum: dt.date
    spielort: Kurz = ""
    heim: Kurz = ""
    gast: Kurz = ""
    ort_und_datum: Kurz = ""


class PersonEingabe(BaseModel):
    rolle: Rolle
    name: Kurz = ""
    strasse: Kurz = ""
    wohnort: Kurz = ""
    verkehrsmittel: Literal["oepnv", "kfz", "mitfahrer"] = "oepnv"
    oepnv_betrag: Betrag = Decimal(0)
    oepnv_text: Kurz = ""
    km_selbst: Strecke = Decimal(0)
    mitfahrt_bei: Rolle | None = None
    km_mit: Strecke = Decimal(0)
    fahrtkosten_von_hand: Betrag | None = None
    spesen: Betrag = Decimal(0)


class QuittungEingabe(BaseModel):
    kopf: Kopf
    saetze: SaetzeEingabe = Field(default_factory=SaetzeEingabe)
    personen: list[PersonEingabe] = Field(min_length=1, max_length=3)


class PostenAusgabe(BaseModel):
    rolle: Rolle
    fahrtkosten: Decimal
    berechnet: Decimal
    von_hand: bool
    mitfahrer_km: Decimal
    mitfahrer_betrag: Decimal
    spesen: Decimal
    gesamt: Decimal
    zeile: list[str]


class AbrechnungAusgabe(BaseModel):
    personen: list[PostenAusgabe]
    gesamt: Decimal
