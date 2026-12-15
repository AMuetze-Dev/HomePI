"""Der Vertrag nach aussen.

Preise gehen als Zahl hinaus, nicht als Text: die Oberflaeche rechnet nicht
damit, sie zeigt sie nur - und eine Zahl formatiert sie in deutscher
Schreibweise selbst.
"""

from __future__ import annotations

import uuid
from datetime import date, datetime
from typing import Annotated, Literal

from pydantic import BaseModel, BeforeValidator, ConfigDict, Field, field_validator


def _trimmen(wert: object) -> object:
    """Leerzeichen am Rand und doppelt zaehlen nicht - " " ist kein Text."""
    return " ".join(wert.split()) if isinstance(wert, str) else wert


Text100 = Annotated[str, BeforeValidator(_trimmen), Field(min_length=1, max_length=100)]
Text60 = Annotated[str, BeforeValidator(_trimmen), Field(min_length=1, max_length=60)]
Anzahl = Annotated[int, Field(ge=1, le=99)]


class EintragAnlegen(BaseModel):
    text: Text100
    anzahl: Anzahl = 1


class EintragAendern(BaseModel):
    """Nur was mitkommt, wird geaendert.

    ``geaendert_am`` ist die Uhrzeit des Geraets: eine Aenderung, die offline
    gemacht und spaeter gesendet wurde, gilt, wann sie gemacht wurde.
    """

    text: Text100 | None = None
    anzahl: Anzahl | None = None
    erledigt: bool | None = None
    geaendert_am: datetime | None = None


class EintragAusgabe(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    text: str
    anzahl: int
    erledigt: bool


class Entfernt(BaseModel):
    entfernt: int


class BegriffEingabe(BaseModel):
    name: Text60
    unterbegriffe: list[Text60] = []
    ausschluesse: list[Text60] = []

    @field_validator("unterbegriffe", "ausschluesse", mode="before")
    @classmethod
    def _listen(cls, wert: object) -> object:
        """Leere Zeilen fallen weg, Doppelte (ohne Gross/klein) auch."""
        if not isinstance(wert, list):
            return wert
        gesehen: dict[str, str] = {}
        for eintrag in wert:
            text = _trimmen(eintrag)
            if isinstance(text, str) and text:
                gesehen.setdefault(text.lower(), text)
        return list(gesehen.values())


class BegriffAusgabe(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    unterbegriffe: list[str]
    ausschluesse: list[str]


class AngebotAusgabe(BaseModel):
    kette: str
    titel: str
    menge: str
    preis: float
    streichpreis: float | None
    streichpreis_art: str | None
    grundpreis: float | None
    grundeinheit: str | None
    bedingung: str | None
    gueltig_von: date
    gueltig_bis: date
    bild: str | None
    link: str | None


class TrefferAusgabe(BaseModel):
    eintrag_id: str
    eintrag: str
    begriff: str
    anzahl: int
    angebot: AngebotAusgabe
    ersparnis: float | None
    #: Jemand hat die Zuordnung als falsch gemeldet; noch nicht entschieden.
    gemeldet: bool


class AbrufAusgabe(BaseModel):
    kette: str
    name: str
    letzter_versuch: datetime | None
    letzter_erfolg: datetime | None
    anzahl: int
    fehler: str | None


class KettenAusgabe(BaseModel):
    kette: str
    name: str
    ersparnis: float
    ohne_ersparnis: int
    treffer: list[TrefferAusgabe]


class EmpfehlungAusgabe(BaseModel):
    tag: date
    empfohlen: str | None
    rangliste: list[KettenAusgabe]
    ohne_rangliste: list[KettenAusgabe]
    ohne_treffer: list[str]


class AlexaAusgabe(BaseModel):
    """Wie der letzte Abgleich mit der Alexa-Liste ausging."""

    letzter_versuch: datetime | None
    letzter_erfolg: datetime | None
    fehler: str | None
    #: Seit laengerem kein gelungener Abgleich - dann sagt es die Seite deutlich.
    gestoert: bool


class Stand(BaseModel):
    """Alles, was die Seite zeigt - in einer Antwort, damit sie offline als
    Ganzes aufgehoben werden kann."""

    tag: date
    eintraege: list[EintragAusgabe]
    empfehlung: EmpfehlungAusgabe
    abrufe: list[AbrufAusgabe]
    offene_meldungen: int
    #: None: die Anbindung ist nicht eingerichtet, die Seite zeigt nichts davon.
    alexa: AlexaAusgabe | None


class MeldungAnlegen(BaseModel):
    begriff: Text100
    produkt: Annotated[str, Field(min_length=1, max_length=300)]
    kette: Annotated[str, Field(min_length=1, max_length=20)]


class MeldungAusgabe(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    begriff: str
    produkt: str
    kette: str
    status: Literal["offen", "bestaetigt", "abgelehnt"]
    gemeldet_von: str
    gemeldet_am: datetime
    entschieden_von: str | None
    entschieden_am: datetime | None
