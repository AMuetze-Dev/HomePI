import type { ComponentType } from "react";

import { MinenSpieler, MinenTafel } from "./allein/MinenSpieler";
import { PatienceSpieler, PatienceTafel } from "./allein/PatienceSpieler";
import type {
  AlleinSicht,
  PartieSicht,
  TagesSicht,
  TeamBrettSicht,
  Tischsicht,
  Zug,
} from "./api";
import brett from "./Brettspiel.module.css";
import { teamVon } from "./plaetze";
import { teamName } from "./teams/teams";
import { FlugSpieler } from "./blindflug/FlugSpieler";
import { FlugTafel } from "./blindflug/FlugTafel";
import { ExpSpieler } from "./expedition/ExpSpieler";
import { ExpTafel } from "./expedition/ExpTafel";
import { GrenzSpieler } from "./grenzsteine/GrenzSpieler";
import { GrenzTafel } from "./grenzsteine/GrenzTafel";
import { BuntSpieler } from "./kunterbunt/BuntSpieler";
import { BuntTafel } from "./kunterbunt/BuntTafel";
import { StichSpieler } from "./stichauftrag/StichSpieler";
import { StichTafel } from "./stichauftrag/StichTafel";
import { TeamSchiffeSpieler, TeamSchiffeTafel } from "./teams/TeamSchiffe";
import { RennSpieler } from "./wettlauf/RennSpieler";
import { RennTafel } from "./wettlauf/RennTafel";
import { WortRennSpieler } from "./wettlauf/WortRennSpieler";
import { WortRennTafel } from "./wettlauf/WortRennTafel";
import { BackgammonSpieler } from "./backgammon/BackgammonSpieler";
import { BackgammonTafel } from "./backgammon/BackgammonTafel";
import { CodeSpieler } from "./code/CodeSpieler";
import { CodeTafel } from "./code/CodeTafel";
import { DameSpieler } from "./dame/DameSpieler";
import { DameTafel } from "./dame/DameTafel";
import { FuenfSpieler } from "./fuenf/FuenfSpieler";
import { FuenfTafel } from "./fuenf/FuenfTafel";
import { HalmaSpieler } from "./halma/HalmaSpieler";
import { HalmaTafel } from "./halma/HalmaTafel";
import { KaeseSpieler } from "./kaese/KaeseSpieler";
import { KaeseTafel } from "./kaese/KaeseTafel";
import { KreuzSpieler } from "./kreuz/KreuzSpieler";
import { KreuzTafel } from "./kreuz/KreuzTafel";
import { KalahaSpieler } from "./kalaha/KalahaSpieler";
import { KalahaTafel } from "./kalaha/KalahaTafel";
import { MauSpieler } from "./maumau/MauSpieler";
import { QuizTagSpieler, QuizTagTafel } from "./tag/QuizTag";
import { BJSpieler, BJTafel } from "./zocken/Blackjack";
import { HoldemSpieler, HoldemTafel } from "./zocken/Holdem";
import { HTSpieler, HTTafel } from "./zocken/HoeherTiefer";
import { BasarSpieler, BasarTafel } from "./zocken/Basar";
import { MaexSpieler, MaexTafel } from "./zocken/Maexchen";
import { SchockSpieler, SchockTafel } from "./zocken/Schocken";
import { SeilSpieler, SeilTafel } from "./zocken/Seilschaft";
import { TaktSpieler, TaktTafel } from "./zocken/Gleichtakt";
import { ZankSpieler, ZankTafel } from "./zocken/Zankstapel";
import { LudoSpieler, LudoTafel } from "./ludo/Ludo";
import { StadtSpieler, StadtTafel } from "./stadtland/StadtLand";
import { MemorySpieler, MemoryTafel } from "./memory/MemorySpieler";
import { MauTafel } from "./maumau/MauTafel";
import { MuehleSpieler } from "./muehle/MuehleSpieler";
import { MuehleTafel } from "./muehle/MuehleTafel";
import { GoSpieler } from "./go/GoSpieler";
import { GoTafel } from "./go/GoTafel";
import { HexSpieler } from "./hex/HexSpieler";
import { HexTafel } from "./hex/HexTafel";
import { NebelSpieler } from "./nebel/NebelSpieler";
import { NebelTafel } from "./nebel/NebelTafel";
import { PokerSpieler } from "./poker/PokerSpieler";
import { PokerTafel } from "./poker/PokerTafel";
import { ReversiSpieler } from "./reversi/ReversiSpieler";
import { ReversiTafel } from "./reversi/ReversiTafel";
import { SchachSpieler } from "./schach/SchachSpieler";
import { SchachTafel } from "./schach/SchachTafel";
import { RommeSpieler } from "./romme/RommeSpieler";
import { RommeTafel } from "./romme/RommeTafel";
import { BombeSpieler } from "./bombe/BombeSpieler";
import { BombeTafel } from "./bombe/BombeTafel";
import { TagesStart, Tageswertung } from "./tag/Tageswertung";
import { RateSpieler, RateTafel } from "./party/Raten";
import { WhistSpieler, WhistTafel } from "./whist/Whist";
import { FluchtSpieler, FluchtTafel } from "./zusammen/Flucht";
import { LotseSpieler, LotseTafel } from "./zusammen/Lotse";
import { NonogrammSpieler, NonogrammTafel } from "./raetsel/Nonogramm";
import { SchiebepuzzleSpieler, SchiebepuzzleTafel } from "./raetsel/Schiebepuzzle";
import { SteckbrettSpieler, SteckbrettTafel } from "./raetsel/Steckbrett";
import { FreieZellenSpieler, FreieZellenTafel } from "./solitaer/FreieZellen";
import { PyramideSpieler, PyramideTafel } from "./solitaer/Pyramide";
import { TandemSpieler } from "./tandem/TandemSpieler";
import { TandemTafel } from "./tandem/TandemTafel";
import { KennenSpieler } from "./kennen/KennenSpieler";
import { KennenTafel } from "./kennen/KennenTafel";
import { WortSpieler } from "./wort/WortSpieler";
import { WortTafel } from "./wort/WortTafel";
import { SchiffeSpieler } from "./schiffe/SchiffeSpieler";
import { SchiffeTafel } from "./schiffe/SchiffeTafel";
import { SchwimmSpieler } from "./schwimmen/SchwimmSpieler";
import { SchwimmTafel } from "./schwimmen/SchwimmTafel";
import { SechsSpieler } from "./sechs/SechsSpieler";
import { SechsTafel } from "./sechs/SechsTafel";
import { SudokuSpieler } from "./sudoku/SudokuSpieler";
import { SudokuTafel } from "./sudoku/SudokuTafel";
import { TatortSpieler } from "./tatort/TatortSpieler";
import { TatortTafel } from "./tatort/TatortTafel";
import { VierSpieler } from "./vier/VierSpieler";
import { VierTafel } from "./vier/VierTafel";

export interface SpielerProps<S> {
  sicht: S;
  sitz: number;
  namen: string[];
  ziehe: (zug: Zug) => Promise<void>;
  /** Eine Allein-Fassung: Es gibt keinen anderen, dessen Stand man zeigt. */
  allein?: boolean;
  /**
   * Im Team: Das Team ist dran, aber ziehen darf nur einer. Ohne Angabe
   * entscheidet allein, ob der eigene Platz dran ist.
   */
  zugrecht?: Zugrecht | undefined;
}

export interface Zugrecht {
  darf: boolean;
  /** „Du bist dran" / „Tom zieht für euer Team" - steht statt des üblichen Satzes. */
  satz: string;
}

export interface TafelProps<S> {
  sicht: S;
  namen: string[];
}

interface Ansichten {
  Spieler: ComponentType<SpielerProps<never>>;
  Tafel: ComponentType<TafelProps<never>>;
}

/**
 * Je Spiel zwei Ansichten: das Handy des Spielers und die Tafel. Den
 * Katalog mit Titel und Beschreibung liefert der Server - hier steht nur,
 * wie ein Spiel aussieht.
 */
const ANSICHTEN: Record<PartieSicht["spiel"], Ansichten> = {
  schiffe: { Spieler: SchiffeSpieler, Tafel: SchiffeTafel },
  vier: { Spieler: VierSpieler, Tafel: VierTafel },
  schach: { Spieler: SchachSpieler, Tafel: SchachTafel },
  halma: { Spieler: HalmaSpieler, Tafel: HalmaTafel },
  muehle: { Spieler: MuehleSpieler, Tafel: MuehleTafel },
  dame: { Spieler: DameSpieler, Tafel: DameTafel },
  reversi: { Spieler: ReversiSpieler, Tafel: ReversiTafel },
  fuenf: { Spieler: FuenfSpieler, Tafel: FuenfTafel },
  kaese: { Spieler: KaeseSpieler, Tafel: KaeseTafel },
  kalaha: { Spieler: KalahaSpieler, Tafel: KalahaTafel },
  code: { Spieler: CodeSpieler, Tafel: CodeTafel },
  nebel: { Spieler: NebelSpieler, Tafel: NebelTafel },
  backgammon: { Spieler: BackgammonSpieler, Tafel: BackgammonTafel },
  sudoku: { Spieler: SudokuSpieler, Tafel: SudokuTafel },
  tatort: { Spieler: TatortSpieler, Tafel: TatortTafel },
  kreuzwort: { Spieler: KreuzSpieler, Tafel: KreuzTafel },
  wuerfelpoker: { Spieler: PokerSpieler, Tafel: PokerTafel },
  hex: { Spieler: HexSpieler, Tafel: HexTafel },
  go: { Spieler: GoSpieler, Tafel: GoTafel },
  maumau: { Spieler: MauSpieler, Tafel: MauTafel },
  blackjack: { Spieler: BJSpieler, Tafel: BJTafel },
  quiztag: { Spieler: QuizTagSpieler, Tafel: QuizTagTafel },
  poker: { Spieler: HoldemSpieler, Tafel: HoldemTafel },
  hoehertiefer: { Spieler: HTSpieler, Tafel: HTTafel },
  seilschaft: { Spieler: SeilSpieler, Tafel: SeilTafel },
  gleichtakt: { Spieler: TaktSpieler, Tafel: TaktTafel },
  maexchen: { Spieler: MaexSpieler, Tafel: MaexTafel },
  schocken: { Spieler: SchockSpieler, Tafel: SchockTafel },
  zankstapel: { Spieler: ZankSpieler, Tafel: ZankTafel },
  basar: { Spieler: BasarSpieler, Tafel: BasarTafel },
  /** Auch zu viert - die Sicht sagt, wie viele Plätze es sind. */
  stadtland: { Spieler: StadtSpieler, Tafel: StadtTafel },
  ludo: { Spieler: LudoSpieler, Tafel: LudoTafel },
  schwimmen: { Spieler: SchwimmSpieler, Tafel: SchwimmTafel },
  sechsundsechzig: { Spieler: SechsSpieler, Tafel: SechsTafel },
  romme: { Spieler: RommeSpieler, Tafel: RommeTafel },
  wortduell: { Spieler: WortSpieler, Tafel: WortTafel },
  kennen: { Spieler: KennenSpieler, Tafel: KennenTafel },
  tandem: { Spieler: TandemSpieler, Tafel: TandemTafel },
  entschaerfen: { Spieler: BombeSpieler, Tafel: BombeTafel },
  kunterbunt: { Spieler: BuntSpieler, Tafel: BuntTafel },
  expedition: { Spieler: ExpSpieler, Tafel: ExpTafel },
  grenzsteine: { Spieler: GrenzSpieler, Tafel: GrenzTafel },
  sudokurennen: { Spieler: RennSpieler, Tafel: RennTafel },
  /** Auch das Tageswort - es ist ein Wortrennen mit dem Wort des Tages. */
  wortrennen: { Spieler: WortRennSpieler, Tafel: WortRennTafel },
  blindflug: { Spieler: FlugSpieler, Tafel: FlugTafel },
  stichauftrag: { Spieler: StichSpieler, Tafel: StichTafel },
  minenfeld: { Spieler: MinenSpieler, Tafel: MinenTafel },
  patience: { Spieler: PatienceSpieler, Tafel: PatienceTafel },
  pyramide: { Spieler: PyramideSpieler, Tafel: PyramideTafel },
  freiezellen: { Spieler: FreieZellenSpieler, Tafel: FreieZellenTafel },
  nonogramm: { Spieler: NonogrammSpieler, Tafel: NonogrammTafel },
  steckbrett: { Spieler: SteckbrettSpieler, Tafel: SteckbrettTafel },
  schiebepuzzle: { Spieler: SchiebepuzzleSpieler, Tafel: SchiebepuzzleTafel },
  lotse: { Spieler: LotseSpieler, Tafel: LotseTafel },
  flucht: { Spieler: FluchtSpieler, Tafel: FluchtTafel },
  whist: { Spieler: WhistSpieler, Tafel: WhistTafel },
  begriffe: { Spieler: RateSpieler, Tafel: RateTafel },
  zeichnen: { Spieler: RateSpieler, Tafel: RateTafel },
  teamschiffe: { Spieler: TeamSchiffeSpieler, Tafel: TeamSchiffeTafel },
  memory: { Spieler: MemorySpieler, Tafel: MemoryTafel },
};

/**
 * Eine Allein-Fassung zeigt das Spiel dahinter, so wie es Platz 1 sieht - es
 * spielt dort immer als Platz 1, egal wo am Tisch man sitzt.
 */
function AlleinSpieler({ sicht, sitz, namen, ziehe }: SpielerProps<AlleinSicht>) {
  const { Spieler } = ANSICHTEN[sicht.innen.spiel];
  const Ansicht = Spieler as ComponentType<SpielerProps<PartieSicht>>;
  return (
    <Ansicht
      sicht={sicht.innen}
      sitz={1}
      namen={[namen[sitz - 1] ?? "Du", ""]}
      ziehe={ziehe}
      allein
    />
  );
}

function AlleinTafel({ sicht, namen }: TafelProps<AlleinSicht>) {
  const { Tafel } = ANSICHTEN[sicht.innen.spiel];
  const Ansicht = Tafel as ComponentType<TafelProps<PartieSicht>>;
  return <Ansicht sicht={sicht.innen} namen={namen} />;
}

/** Wer im Team zieht, aus Sicht dieses Platzes. */
function zugrechtImTeam(namen: string[], sitz: number, zieher: number): Zugrecht {
  if (zieher === sitz) return { darf: true, satz: "Du bist dran" };
  const name = namen[zieher - 1] ?? `Platz ${zieher}`;
  return {
    darf: false,
    satz:
      teamVon(zieher) === teamVon(sitz)
        ? `${name} zieht für euer Team`
        : `${name} ist dran`,
  };
}

/**
 * Ein Brettspiel zu viert: die Ansicht des Duells, mit dem Team als Spieler.
 * Ziehen darf nur, wer im Team gerade an der Reihe ist.
 */
function TeamBrettSpieler({ sicht, sitz, namen, ziehe }: SpielerProps<TeamBrettSicht>) {
  const Ansicht = ANSICHTEN[sicht.innen.spiel].Spieler as ComponentType<
    SpielerProps<PartieSicht>
  >;
  return (
    <Ansicht
      sicht={sicht.innen}
      sitz={teamVon(sitz)}
      namen={[teamName(namen, 1), teamName(namen, 2)]}
      ziehe={ziehe}
      zugrecht={
        sicht.zieher === null ? undefined : zugrechtImTeam(namen, sitz, sicht.zieher)
      }
    />
  );
}

function TeamBrettTafel({ sicht, namen }: TafelProps<TeamBrettSicht>) {
  const Ansicht = ANSICHTEN[sicht.innen.spiel].Tafel as ComponentType<
    TafelProps<PartieSicht>
  >;
  return <Ansicht sicht={sicht.innen} namen={[teamName(namen, 1), teamName(namen, 2)]} />;
}

/**
 * Spiel des Tages: Vor dem Los nur der Stand und der Knopf, danach das
 * eigene Rätsel - als Allein-Spiel, denn jeder spielt seine eigene Kopie.
 */
function TagesSpieler({ sicht, sitz, namen, ziehe }: SpielerProps<TagesSicht>) {
  return (
    <div className={brett.spiel}>
      <Tageswertung sicht={sicht} sitz={sitz} namen={namen} />
      {sicht.innen === null ? (
        <TagesStart sicht={sicht} sitz={sitz} namen={namen} ziehe={ziehe} />
      ) : (
        <SpielerAnsicht
          sicht={sicht.innen}
          sitz={1}
          namen={[namen[sitz - 1] ?? "Du", ""]}
          ziehe={ziehe}
          allein
        />
      )}
    </div>
  );
}

function TagesTafel({ sicht, namen }: TafelProps<TagesSicht>) {
  return (
    <div className={brett.tafel}>
      <p className={brett.auftrag}>Jeder spielt auf dem eigenen Handy - wann er will.</p>
      <Tageswertung sicht={sicht} sitz={null} namen={namen} />
    </div>
  );
}

export function SpielerAnsicht({ sicht, ...rest }: SpielerProps<Tischsicht>) {
  if (sicht.spiel === "tagesduell") return <TagesSpieler {...rest} sicht={sicht} />;
  if (sicht.spiel === "allein") return <AlleinSpieler {...rest} sicht={sicht} />;
  if (sicht.spiel === "teambrett") return <TeamBrettSpieler {...rest} sicht={sicht} />;
  const Ansicht = ANSICHTEN[sicht.spiel].Spieler as ComponentType<
    SpielerProps<PartieSicht>
  >;
  return <Ansicht {...rest} sicht={sicht} />;
}

export function TafelAnsicht({ sicht, namen }: TafelProps<Tischsicht>) {
  if (sicht.spiel === "tagesduell") return <TagesTafel sicht={sicht} namen={namen} />;
  if (sicht.spiel === "allein") return <AlleinTafel sicht={sicht} namen={namen} />;
  if (sicht.spiel === "teambrett") return <TeamBrettTafel sicht={sicht} namen={namen} />;
  const Ansicht = ANSICHTEN[sicht.spiel].Tafel as ComponentType<TafelProps<PartieSicht>>;
  return <Ansicht sicht={sicht} namen={namen} />;
}
