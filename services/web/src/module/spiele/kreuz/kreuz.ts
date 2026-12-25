import type { KreuzSicht, KreuzWort } from "../api";

export function wortZellen(w: KreuzWort, breite: number): number[] {
  const [dx, dy] = w.richtung === "waagrecht" ? [1, 0] : [0, 1];
  return Array.from(
    { length: w.laenge },
    (_, i) => (w.y + i * dy) * breite + w.x + i * dx,
  );
}

export function wortName(w: KreuzWort): string {
  return `${w.nummer} ${w.richtung}`;
}

/** Je Feld die Nummer, die am Anfang eines Wortes steht. */
export function nummern(sicht: KreuzSicht): Map<number, number> {
  return new Map(sicht.woerter.map((w) => [w.y * sicht.breite + w.x, w.nummer]));
}

export function fertigSatz(sicht: KreuzSicht): string {
  const fertig = sicht.woerter.filter((w) => w.richtig).length;
  return `${fertig} von ${sicht.woerter.length} Wörtern gefunden.`;
}
