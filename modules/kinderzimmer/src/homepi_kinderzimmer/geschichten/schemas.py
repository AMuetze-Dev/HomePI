"""Der Vertrag der Geschichten: nach aussen zur Oberflaeche, innen zu den KIs."""

from __future__ import annotations

import datetime as dt
import uuid
from typing import Annotated, Literal

from pydantic import AfterValidator, BaseModel, BeforeValidator, ConfigDict, Field, field_validator

from ..schemas import _trimmen
from .stimmen import STIMMEN

Art = Literal["fachwissen", "fantasie", "alltag", "reim"]
Zustand = Literal[
    "wartet",
    "schreiben",
    "pruefen",
    "ueberarbeiten",
    "vertonen",
    "entwurf",
    "fertig",
    "gescheitert",
]
KriteriumId = Literal["alter", "sprache", "geborgenheit", "fakten", "wert", "ausklang", "laenge"]

Thema = Annotated[str, BeforeValidator(_trimmen), Field(min_length=2, max_length=80)]
Titel = Annotated[str, BeforeValidator(_trimmen), Field(min_length=1, max_length=120)]
Stimmenname = Annotated[str, BeforeValidator(_trimmen), Field(min_length=1, max_length=30)]
Vorlesername = Annotated[str, BeforeValidator(_trimmen), Field(min_length=1, max_length=40)]
Stimmwahl = Literal["a", "b"]


# --- Was die KIs liefern --------------------------------------------------------


class Geschichtstext(BaseModel):
    """Die Antwort der schreibenden KI."""

    model_config = ConfigDict(extra="forbid")

    titel: str = Field(min_length=1)
    text: str = Field(min_length=1)
    #: Ein Satz fuer die Eltern: Was nimmt das Kind mit?
    botschaft: str
    #: Jede Tatsache, die der Text behauptet - zum Nachpruefen.
    tatsachen: list[str]


class Urteil(BaseModel):
    model_config = ConfigDict(extra="forbid")

    # In dieser Reihenfolge schreibt die KI: erst die Begruendung, dann das
    # Urteil daraus, nicht umgekehrt.
    anmerkung: str
    ok: bool


class Gutachten(BaseModel):
    """Die Antwort der zweiten KI. Jeder Punkt ist ein eigenes Feld, damit sie
    keinen auslassen kann."""

    model_config = ConfigDict(extra="forbid")

    alter: Urteil
    sprache: Urteil
    geborgenheit: Urteil
    fakten: Urteil
    wert: Urteil
    ausklang: Urteil
    aenderungen: list[str]
    fazit: str


# --- Pruefbericht ----------------------------------------------------------------


class Kriterium(BaseModel):
    id: KriteriumId
    titel: str
    ok: bool
    anmerkung: str


class Bericht(BaseModel):
    pruefer: str
    zeit: dt.datetime
    kriterien: list[Kriterium]
    aenderungen: list[str]
    fazit: str
    #: Gezaehlt aus den Kriterien, nicht von der KI behauptet.
    bestanden: bool


# --- Einstellungen ----------------------------------------------------------------


class Stimme(BaseModel):
    """Eine der Stimmen, die ihr ausgesucht habt."""

    name: Stimmenname
    google: str

    @field_validator("google")
    @classmethod
    def _bekannt(cls, wert: str) -> str:
        if wert not in STIMMEN:
            raise ValueError("Diese Google-Stimme gibt es nicht")
        return wert


class Geschichteneinstellungen(BaseModel):
    #: Verlaesst den Pi nicht. An Gemini geht nur das Alter in Monaten.
    geburtsdatum: dt.date | None = None
    stimme_a: Stimme = Stimme(name="Stimme A", google="Sulafat")
    stimme_b: Stimme = Stimme(name="Stimme B", google="Charon")
    #: Wer aus der Familie vorliest - die Auswahl beim Aufnehmen.
    vorleser: list[Vorlesername] = Field(default=["Mama", "Papa"], max_length=30)

    @field_validator("vorleser", mode="before")
    @classmethod
    def _ohne_leere_und_doppelte(cls, wert: object) -> object:
        if not isinstance(wert, list):
            return wert
        namen = [n.strip() if isinstance(n, str) else n for n in wert]
        return list(dict.fromkeys(n for n in namen if n != ""))


# --- Anfragen -----------------------------------------------------------------------


def _nicht_leer(wert: str) -> str:
    if not wert.strip():
        raise ValueError("Der Text ist leer")
    return wert.strip()


Geschichtentext = Annotated[
    str, Field(min_length=1, max_length=20_000), AfterValidator(_nicht_leer)
]


class GeschichteAnlegen(BaseModel):
    thema: Thema
    art: Art
    laenge_min: int = Field(ge=1, le=10)
    stimme: Stimmwahl = "a"


class GeschichteAendern(BaseModel):
    titel: Titel
    text: Geschichtentext


class Freigabe(BaseModel):
    stimme: Stimmwahl


# --- Ausgaben -----------------------------------------------------------------------


class GeschichteKurz(BaseModel):
    id: uuid.UUID
    thema: str
    art: Art
    laenge_min: int
    stimme: Stimmwahl
    alter: str
    titel: str | None
    zustand: Zustand
    #: Der wievielte in der Warteschlange; None, wenn nicht mehr wartend.
    platz: int | None
    fehler: str | None
    #: Urteil des letzten Gegenlesens; None, solange keins vorliegt.
    bestanden: bool | None
    dauer_ms: int | None
    #: Wer sie schon vorgelesen hat.
    vorleser: list[str]
    angelegt: dt.datetime


class LesungAusgabe(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    vorleser: str
    dauer_ms: int
    angelegt: dt.datetime


class GeschichteAusgabe(GeschichteKurz):
    text: str | None
    botschaft: str | None
    tatsachen: list[str]
    berichte: list[Bericht]
    ueberarbeitungen: int
    #: Ihr habt den Text selbst geaendert.
    von_hand: bool
    #: Der Text, der hier steht, wurde gegengelesen - nicht ein aelterer.
    geprueft: bool
    #: Worauf sie gerade wartet; None, wenn nichts im Weg steht.
    hindernis: str | None
    lesungen: list[LesungAusgabe]


class Altersstufe(BaseModel):
    alter: str
    empfehlung: str
    laenge_min: int


class Stimmangebot(BaseModel):
    google: str
    geschlecht: Literal["weiblich", "männlich"]
    #: Die Hoerprobe liegt schon hier und kostet keine Anfrage mehr.
    probe: bool


class ArtAusgabe(BaseModel):
    id: Art
    titel: str
    beschreibung: str


class Geschichtenuebersicht(BaseModel):
    einstellungen: Geschichteneinstellungen
    #: None, solange das Geburtsdatum fehlt.
    stufe: Altersstufe | None
    arten: list[ArtAusgabe]
    stimmenangebot: list[Stimmangebot]
    #: Der Gemini-Schluessel ist hinterlegt.
    eingerichtet: bool
    #: Warum die Warteschlange gerade steht.
    hindernis: str | None
    geschichten: list[GeschichteKurz]
