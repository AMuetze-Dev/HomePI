import type { PokerFeld } from "../api";

export const OBEN: PokerFeld[] = [
  "einer",
  "zweier",
  "dreier",
  "vierer",
  "fuenfer",
  "sechser",
];
export const UNTEN: PokerFeld[] = [
  "dreierpasch",
  "viererpasch",
  "fullhouse",
  "kleine",
  "grosse",
  "poker",
  "chance",
];

export const FELDNAME: Record<PokerFeld, string> = {
  einer: "Einer",
  zweier: "Zweier",
  dreier: "Dreier",
  vierer: "Vierer",
  fuenfer: "Fünfer",
  sechser: "Sechser",
  dreierpasch: "Dreierpasch",
  viererpasch: "Viererpasch",
  fullhouse: "Full House",
  kleine: "Kleine Straße",
  grosse: "Große Straße",
  poker: "Poker",
  chance: "Chance",
};

/** Wo die Augen eines Würfels liegen, im Raster 3 × 3 von links oben. */
export const AUGEN: Record<number, number[]> = {
  1: [4],
  2: [0, 8],
  3: [0, 4, 8],
  4: [0, 2, 6, 8],
  5: [0, 2, 4, 6, 8],
  6: [0, 2, 3, 5, 6, 8],
};
