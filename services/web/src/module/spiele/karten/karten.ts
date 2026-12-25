/** Eine Karte ist `"<farbe>-<rang>"` - so, wie der Server sie schickt. */

export const SYMBOL: Record<string, string> = {
  kreuz: "♣",
  pik: "♠",
  herz: "♥",
  karo: "♦",
};

export const FARBNAME: Record<string, string> = {
  kreuz: "Kreuz",
  pik: "Pik",
  herz: "Herz",
  karo: "Karo",
};

const RANGNAME: Record<string, string> = { B: "Bube", D: "Dame", K: "König", A: "Ass" };

export function farbe(karte: string): string {
  return karte.split("-")[0] ?? "";
}

export function rang(karte: string): string {
  return karte.split("-")[1] ?? "";
}

export function istJoker(karte: string): boolean {
  return farbe(karte) === "joker";
}

export function rot(karte: string): boolean {
  return farbe(karte) === "herz" || farbe(karte) === "karo";
}

/** „Herz-Ass", „Pik-10", „Joker". */
export function kartenname(karte: string): string {
  if (istJoker(karte)) return "Joker";
  const r = rang(karte);
  return `${FARBNAME[farbe(karte)] ?? farbe(karte)}-${RANGNAME[r] ?? r}`;
}

export function anzahl(n: number): string {
  return n === 1 ? "1 Karte" : `${n} Karten`;
}
