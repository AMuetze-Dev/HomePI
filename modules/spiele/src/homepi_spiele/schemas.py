"""Der Vertrag nach aussen.

Die Sicht einer Partie kommt aus ``regeln/`` - je Spiel ein Modell, unter-
schieden am Feld ``spiel``. Ein Zug geht als freies JSON hinein und wird vom
jeweiligen Spiel gegen sein eigenes Modell geprueft (``regeln.lies_zug``).
"""

from __future__ import annotations

from typing import Annotated

from pydantic import BaseModel, Field

from .regeln import Familie, Modus, Stufe
from .regeln.allein import AlleinSicht
from .regeln.backgammon import BackgammonSicht
from .regeln.basar import BasarSicht
from .regeln.blackjack import BJSicht
from .regeln.blindflug import FlugSicht
from .regeln.codeknacker import CodeSicht
from .regeln.dame import DameSicht
from .regeln.einzel import MinenSicht, PatienceSicht
from .regeln.entschaerfen import BombenSicht
from .regeln.expedition import ExpSicht
from .regeln.fuenf import FuenfSicht
from .regeln.gleichtakt import TaktSicht
from .regeln.go import GoSicht
from .regeln.grenzsteine import GrenzSicht
from .regeln.halma import HalmaSicht
from .regeln.hex import HexSicht
from .regeln.hoehertiefer import HTSicht
from .regeln.kaesekaestchen import KaeseSicht
from .regeln.kalaha import KalahaSicht
from .regeln.kennen import KennenSicht
from .regeln.kreuzwort import KreuzSicht
from .regeln.kunterbunt import BuntSicht
from .regeln.ludo import LudoSicht
from .regeln.maexchen import MaexSicht
from .regeln.maumau import MauSicht
from .regeln.memory import MemorySicht
from .regeln.muehle import MuehleSicht
from .regeln.nebel import NebelSicht
from .regeln.party import RateSicht
from .regeln.poker import HoldemSicht
from .regeln.raetsel import NonoSicht, SchiebeSicht, SteckSicht
from .regeln.reversi import ReversiSicht
from .regeln.romme import RommeSicht
from .regeln.schach import SchachSicht
from .regeln.schiffe import SchiffeSicht
from .regeln.schocken import SchockSicht
from .regeln.schwimmen import SchwimmSicht
from .regeln.sechsundsechzig import SechsSicht
from .regeln.seilschaft import SeilSicht
from .regeln.solitaer import PyramidenSicht, ZellenSicht
from .regeln.stadtland import StadtSicht
from .regeln.stichauftrag import StichSicht
from .regeln.sudoku import SudokuSicht
from .regeln.tagesduell import TagesSicht
from .regeln.tagesquiz import QuizTagSicht
from .regeln.tandem import TandemSicht
from .regeln.tatort import TatortSicht
from .regeln.teams import TeamBrettSicht, TeamSchiffeSicht
from .regeln.viergewinnt import VierSicht
from .regeln.wettlauf import RennSicht, WortRennSicht
from .regeln.whist import WhistSicht
from .regeln.wortduell import WortSicht
from .regeln.wuerfelpoker import PokerSicht
from .regeln.zankstapel import ZankSicht
from .regeln.zusammen import FluchtSicht, LotsenSicht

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
    | BombenSicht
    | BuntSicht
    | ExpSicht
    | GrenzSicht
    | RennSicht
    | WortRennSicht
    | FlugSicht
    | StichSicht
    | MinenSicht
    | PatienceSicht
    | TeamSchiffeSicht
    | MemorySicht
    | AlleinSicht
    | TeamBrettSicht
    | TandemSicht
    | PyramidenSicht
    | ZellenSicht
    | NonoSicht
    | SteckSicht
    | SchiebeSicht
    | LotsenSicht
    | FluchtSicht
    | WhistSicht
    | RateSicht
    | TagesSicht
    | BJSicht
    | HoldemSicht
    | HTSicht
    | QuizTagSicht
    | SeilSicht
    | TaktSicht
    | MaexSicht
    | SchockSicht
    | ZankSicht
    | BasarSicht
    | StadtSicht
    | LudoSicht,
    Field(discriminator="spiel"),
]


class StufeInfo(BaseModel):
    wert: Stufe
    #: Was die Stufe ausmacht, in einem Satz: "38 Zahlen stehen schon da."
    text: str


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
    #: Dasselbe Rätsel für alle, jeden Tag ein neues - die Übersicht zeigt es zuerst.
    tagesgebunden: bool = False
    #: Leicht, mittel, schwer - leer, wo es nichts einzustellen gibt.
    stufen: list[StufeInfo] = []


class Uebersicht(BaseModel):
    spiele: list[SpielInfo]


class TischAnlegen(BaseModel):
    """Mit Namen setzt sich, wer anlegt, gleich auf Platz 1. Ohne Namen ist
    es der Fernseher: Er legt an und zeigt den Code."""

    name: str | None = Field(default=None, max_length=100)


class Beitreten(BaseModel):
    name: str = Field(max_length=100)
    #: Einen verwaisten Platz uebernehmen (das Handy ist leer) - 1 bis 4.
    uebernehmen: int | None = Field(default=None, ge=1, le=4)


class SpielWaehlen(BaseModel):
    spiel: str = Field(max_length=20)
    #: Nur für Spiele mit Stufen; ohne Angabe mittel.
    stufe: Stufe | None = None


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
    #: Die Spielart der laufenden Partie.
    modus: Modus | None = None
    #: Wie schwer die laufende Partie ist - nur, wo es Stufen gibt.
    stufe: Stufe | None = None
    #: Wer bei der laufenden Partie mitspielt; die anderen schauen zu.
    spieler: list[int] = []
    partie_nummer: int
    partie: PartieSicht | None
    am_zug: list[int]
    ergebnis: ErgebnisAusgabe | None
    bilanz: BilanzAusgabe
    #: Nur die Partien an diesem Tisch - der Stand des Abends.
    abend: BilanzAusgabe | None = None
