import { createContext } from "react";

/**
 * Schutz gegen einen zittrigen Finger.
 *
 * Ein Finger, der beim Antippen kurz abhebt, löst zweimal aus. Beim Zählen
 * muss die Sperre trotzdem so kurz sein, dass zügiges Tippen nichts verliert.
 * Beim Wechsel der Ansicht liegt unter demselben Finger plötzlich ein anderer
 * Knopf - dort ist sie länger und gilt für alle.
 *
 * Ein Objekt statt Konstanten, damit die Tests sie auf 0 setzen können.
 */
export const SPERRE = { zaehlen: 80, sonst: 250, wechsel: 300 };

let gesperrtBis = 0;

/** Nach einem Wechsel der Ansicht oder einem neuen Fenster aufrufen. */
export function wechselMelden(): void {
  gesperrtBis = performance.now() + SPERRE.wechsel;
}

export const istGesperrt = (): boolean => performance.now() < gesperrtBis;

/**
 * Die Einführung lässt nur eine Taste zu und hört, wenn sie getroffen wurde.
 * Außerhalb der Einführung ist der Wert null.
 */
export interface Einweisung {
  /** `taste` des Knopfes, der jetzt dran ist. */
  ziel: string;
  text: string;
  getroffen: () => void;
  daneben: () => void;
}

export const EinweisungKontext = createContext<Einweisung | null>(null);
