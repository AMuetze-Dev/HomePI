"""Der Vertrag nach aussen.

Die Sicht einer Partie kommt aus ``regeln/`` - je Spiel ein Modell, unter-
schieden am Feld ``spiel``. Ein Zug geht als freies JSON hinein und wird vom
jeweiligen Spiel gegen sein eigenes Modell geprueft (``regeln.lies_zug``).
"""

from __future__ import annotations

from typing import Annotated

from pydantic import BaseModel, Field

from .regeln import Familie, Modus
from .regeln.backgammon import BackgammonSicht
from .regeln.codeknacker import CodeSicht
from .regeln.dame import DameSicht
from .regeln.entschaerfen import BombenSicht
from .regeln.fuenf import FuenfSicht
from .regeln.go import GoSicht
from .regeln.halma import HalmaSicht
from .regeln.hex import HexSicht
from .regeln.kaesekaestchen import KaeseSicht
from .regeln.kalaha import KalahaSicht
from .regeln.kennen import KennenSicht
from .regeln.kreuzwort import KreuzSicht
from .regeln.maumau import MauSicht
from .regeln.muehle import MuehleSicht
from .regeln.nebel import NebelSicht
from .regeln.reversi import ReversiSicht
from .regeln.romme import RommeSicht
from .regeln.schach import SchachSicht
from .regeln.schiffe import SchiffeSicht
from .regeln.schwimmen import SchwimmSicht
from .regeln.sechsundsechzig import SechsSicht
from .regeln.sudoku import SudokuSicht
from .regeln.tatort import TatortSicht
from .regeln.viergewinnt import VierSicht
from .regeln.wortduell import WortSicht
from .regeln.wuerfelpoker import PokerSicht

PartieSicht = Annotated[
    SchiffeSicht
    | VierSicht
    | SchachSicht
    | HalmaSicht
    | MuehleSicht
    | DameSicht
    | ReversiSicht
    | FuenfSicht
    | KaeseSicht
    | KalahaSicht
    | CodeSicht
    | NebelSicht
    | BackgammonSicht
    | SudokuSicht
    | TatortSicht
    | KreuzSicht
    | PokerSicht
    | HexSicht
    | GoSicht
    | MauSicht
    | SchwimmSicht
    | SechsSicht
    | RommeSicht
    | WortSicht
    | KennenSicht
    | BombenSicht,
    Field(discriminator="spiel"),
]


class SpielInfo(BaseModel):
    kennung: str
    titel: str
    beschreibung: str
    #: Die Spielanleitung hinter dem i.
    ziel: str
    ablauf: list[str]
    #: Zusammen gegen das Raetsel statt gegeneinander.
    gemeinsam: bool
    #: Nach diesen beiden gruppiert die Übersicht.
    modus: Modus
    familie: Familie


class Uebersicht(BaseModel):
    spiele: list[SpielInfo]


class TischAnlegen(BaseModel):
    """Mit Namen setzt sich, wer anlegt, gleich auf Platz 1. Ohne Namen ist
    es der Fernseher: Er legt an und zeigt den Code."""

    name: str | None = Field(default=None, max_length=100)


class Beitreten(BaseModel):
    name: str = Field(max_length=100)
    #: Einen verwaisten Platz uebernehmen (das Handy ist leer) - 1 oder 2.
    uebernehmen: int | None = Field(default=None, ge=1, le=2)


class SpielWaehlen(BaseModel):
    spiel: str = Field(max_length=20)


class SitzAusgabe(BaseModel):
    nummer: int
    name: str | None
    verbunden: bool


class ErgebnisAusgabe(BaseModel):
    gewinner: int | None
    grund: str
    gemeinsam: bool
    geschafft: bool


class BilanzAusgabe(BaseModel):
    """Zwischen den beiden, die gerade sitzen - ueber alle Abende."""

    siege: list[int]
    remis: int
    partien: int


class Tischstand(BaseModel):
    code: str
    sitze: list[SitzAusgabe]
    #: Der Platz dieses Geraets; ``None`` ist die Tafel oder ein Zuschauer.
    mein_sitz: int | None
    spiel: str | None
    #: Spielen die beiden gerade zusammen?
    gemeinsam: bool
    partie_nummer: int
    partie: PartieSicht | None
    am_zug: list[int]
    ergebnis: ErgebnisAusgabe | None
    bilanz: BilanzAusgabe
