import type { ComponentType } from "react";

import type { PartieSicht, Zug } from "./api";
import { HalmaSpieler } from "./halma/HalmaSpieler";
import { HalmaTafel } from "./halma/HalmaTafel";
import { MuehleSpieler } from "./muehle/MuehleSpieler";
import { MuehleTafel } from "./muehle/MuehleTafel";
import { SchachSpieler } from "./schach/SchachSpieler";
import { SchachTafel } from "./schach/SchachTafel";
import { SchiffeSpieler } from "./schiffe/SchiffeSpieler";
import { SchiffeTafel } from "./schiffe/SchiffeTafel";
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
