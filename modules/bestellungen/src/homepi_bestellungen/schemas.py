"""Der Vertrag nach aussen."""

from __future__ import annotations

import datetime as dt
import uuid
from typing import Annotated

from pydantic import BaseModel, BeforeValidator, ConfigDict, Field

from .dienst import MAX_NAME, MAX_PACKUNG, normalisiere


def _getrimmt(wert: object) -> object:
    return normalisiere(wert) if isinstance(wert, str) else wert


def _ohne_rand(wert: object) -> object:
    return wert.strip() if isinstance(wert, str) else wert


NameFeld = Annotated[str, BeforeValidator(_getrimmt), Field(min_length=1, max_length=MAX_NAME)]
PackungFeld = Annotated[str, BeforeValidator(_getrimmt), Field(max_length=MAX_PACKUNG)]
KurzFeld = Annotated[str, BeforeValidator(_getrimmt), Field(max_length=300)]
#: Im Passwort zaehlt auch das Leerzeichen.
PasswortFeld = Annotated[str, Field(max_length=300)]
NotizFeld = Annotated[str, BeforeValidator(_ohne_rand), Field(max_length=2000)]
MengeFeld = Annotated[float, Field(ge=0, le=9999, allow_inf_nan=False)]


class MengeSetzen(BaseModel):
    menge: MengeFeld


class ProduktEingabe(BaseModel):
    name: NameFeld
    packung: PackungFeld = ""


class ProduktAusgabe(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    packung: str
    menge: float


class VerkaeuferAnlegen(BaseModel):
    name: NameFeld
    kundennummer: KurzFeld = ""


class VerkaeuferAendern(BaseModel):
    name: NameFeld


class VerkaeuferAusgabe(BaseModel):
    id: uuid.UUID
    name: str
    kundennummer: str
    telefon: str
    produkte: list[ProduktAusgabe]


class Zugangsdaten(BaseModel):
    """Alles freiwillig, alles verschluesselt gespeichert."""

    kundennummer: KurzFeld = ""
    telefon: KurzFeld = ""
    benutzername: KurzFeld = ""
    passwort: PasswortFeld = ""
    webadresse: KurzFeld = ""
    notiz: NotizFeld = ""


class Ueberblick(BaseModel):
    verkaeufer: list[VerkaeuferAusgabe]
    #: Warum Kundennummern fehlen, sonst leer.
    zugang_fehler: str
    #: Hat dieses Konto die Einfuehrung schon durchgeklickt?
    eingefuehrt: bool


class Mengenstand(BaseModel):
    """Die Mengen vor einer Aenderung - damit geht "Rueckgaengig"."""

    mengen: dict[uuid.UUID, MengeFeld]
    #: Bestellung, die dabei abgeschlossen wurde.
    bestellung_id: uuid.UUID | None = None


class PostenAusgabe(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    menge: float
    packung: str
    name: str


class BestellungKurz(BaseModel):
    id: uuid.UUID
    verkaeufer_id: uuid.UUID
    verkaeufer: str
    datum: dt.date
    anzahl: int


class BestellungAusgabe(BestellungKurz):
    posten: list[PostenAusgabe]
    #: Noch nicht zurueckgesetzt.
    offen: bool
    #: Der Verkaeufer steht noch in der Liste.
    verkaeufer_aktiv: bool


class WareAusgabe(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    name: str
    packung: str


class ImportBlatt(BaseModel):
    blatt: str
    verkaeufer: str
    #: Diesen Verkaeufer gibt es noch nicht.
    neu: bool
    kundennummer: bool
    produkte_neu: list[WareAusgabe]
    #: Frueher entfernt, kommen wieder dazu.
    produkte_wieder: int
    produkte_vorhanden: int
    hinweise: list[str]


class ImportVorschau(BaseModel):
    blaetter: list[ImportBlatt]
