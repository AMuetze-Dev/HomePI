/**
 * Das Ludo-Brett als 11 × 11-Raster: der Ring aus vierzig Feldern, je Farbe
 * vier Zielfelder und vier Plätze im Haus. Farbe 0 startet links oben auf
 * der Kreuzung, die anderen je zehn Felder weiter im Uhrzeigersinn.
 */
export type Zelle = [spalte: number, zeile: number];

export const RING: Zelle[] = [
  [0, 4],
  [1, 4],
  [2, 4],
  [3, 4],
  [4, 4],
  [4, 3],
  [4, 2],
  [4, 1],
  [4, 0],
  [5, 0],
  [6, 0],
  [6, 1],
  [6, 2],
  [6, 3],
  [6, 4],
  [7, 4],
  [8, 4],
  [9, 4],
  [10, 4],
  [10, 5],
  [10, 6],
  [9, 6],
  [8, 6],
  [7, 6],
  [6, 6],
  [6, 7],
  [6, 8],
  [6, 9],
  [6, 10],
  [5, 10],
  [4, 10],
  [4, 9],
  [4, 8],
  [4, 7],
  [4, 6],
  [3, 6],
  [2, 6],
  [1, 6],
  [0, 6],
  [0, 5],
];

export const ZIEL: Zelle[][] = [
  [
    [1, 5],
    [2, 5],
    [3, 5],
    [4, 5],
  ],
  [
    [5, 1],
    [5, 2],
    [5, 3],
    [5, 4],
  ],
  [
    [9, 5],
    [8, 5],
    [7, 5],
    [6, 5],
  ],
  [
    [5, 9],
    [5, 8],
    [5, 7],
    [5, 6],
  ],
];

export const HAUS: Zelle[][] = [
  [
    [0, 0],
    [1, 0],
    [0, 1],
    [1, 1],
  ],
  [
    [9, 0],
    [10, 0],
    [9, 1],
    [10, 1],
  ],
  [
    [9, 9],
    [10, 9],
    [9, 10],
    [10, 10],
  ],
  [
    [0, 9],
    [1, 9],
    [0, 10],
    [1, 10],
  ],
];

export const FARBNAME = ["Rot", "Gelb", "Grün", "Blau"];

export function absolut(farbe: number, schritt: number): number {
  return (10 * farbe + schritt) % 40;
}

/** Wo eine Figur steht: im Haus, auf dem Ring oder im Ziel. */
export function zelle(farbe: number, figur: number, stand: number): Zelle {
  const mitte: Zelle = [5, 5];
  if (stand < 0) return HAUS[farbe]?.[figur] ?? mitte;
  if (stand >= 40) return ZIEL[farbe]?.[stand - 40] ?? mitte;
  return RING[absolut(farbe, stand)] ?? mitte;
}

export function ortsname(stand: number): string {
  if (stand < 0) return "im Haus";
  if (stand >= 40) return `im Ziel ${stand - 39}`;
  return stand === 0 ? "auf dem Startfeld" : `${stand} Felder unterwegs`;
}
