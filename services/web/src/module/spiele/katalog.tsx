import type { ComponentType } from "react";

import type { PartieSicht, Zug } from "./api";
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
import { MuehleSpieler } from "./muehle/MuehleSpieler";
import { MuehleTafel } from "./muehle/MuehleTafel";
import { NebelSpieler } from "./nebel/NebelSpieler";
import { NebelTafel } from "./nebel/NebelTafel";
import { ReversiSpieler } from "./reversi/ReversiSpieler";
import { ReversiTafel } from "./reversi/ReversiTafel";
import { SchachSpieler } from "./schach/SchachSpieler";
import { SchachTafel } from "./schach/SchachTafel";
import { SchiffeSpieler } from "./schiffe/SchiffeSpieler";
import { SchiffeTafel } from "./schiffe/SchiffeTafel";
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
};

export function SpielerAnsicht(props: SpielerProps<PartieSicht>) {
  const { Spieler } = ANSICHTEN[props.sicht.spiel];
  const Ansicht = Spieler as ComponentType<SpielerProps<PartieSicht>>;
  return <Ansicht {...props} />;
}

export function TafelAnsicht(props: TafelProps<PartieSicht>) {
  const { Tafel } = ANSICHTEN[props.sicht.spiel];
  const Ansicht = Tafel as ComponentType<TafelProps<PartieSicht>>;
  return <Ansicht {...props} />;
}
