import type { HoldemSicht, Ware } from "../api";

/** Wie man einen Platz nennt: das eigene Gerät sagt „Du". */
export function wer(platz: number, sitz: number | null, namen: string[]): string {
  return platz === sitz ? "Du" : (namen[platz - 1] ?? `Spieler ${platz}`);
}

/** Die Beträge zum Erhöhen: das Mindeste, halber Pott, ganzer Pott, alles. */
export function erhoehungen(sicht: HoldemSicht): number[] {
  const hoch = Math.max(...sicht.setzt);
  if (sicht.max_auf <= hoch) return [];
  const pott = sicht.pott + sicht.zu_zahlen;
  const wunsch = [sicht.min_auf, hoch + Math.round(pott / 2), hoch + pott, sicht.max_auf];
  const imRahmen = wunsch.map((b) => Math.min(Math.max(b, sicht.min_auf), sicht.max_auf));
  return [...new Set(imRahmen)].sort((a, b) => a - b);
}

/** Wie ein Mäxchen-Wurf heißt: „Mäxchen", „Pasch 4", „53". */
export function wurfname(wert: number): string {
  if (wert === 21) return "Mäxchen";
  if (wert % 11 === 0) return `Pasch ${wert / 11}`;
  return String(wert);
}

const FOLGE = ["Ass", "2", "3", "4", "5", "6", "7", "8", "9", "10", "Bube", "Dame"];

/** Was auf einen Baustapel mit so vielen Karten als Nächstes gehört. */
export function naechsteKarte(wert: number): string {
  return FOLGE[wert] ?? "nichts mehr";
}

export const WAREN: Ware[] = ["safran", "seide", "tee", "salz", "wolle"];
export const WARENNAME: Record<Ware, string> = {
  safran: "Safran",
  seide: "Seide",
  tee: "Tee",
  salz: "Salz",
  wolle: "Wolle",
};
export const WARENBILD: Record<Ware, string> = {
  safran: "🌸",
  seide: "🧣",
  tee: "🍵",
  salz: "🧂",
  wolle: "🧶",
};

/** Was ein Verkauf von `n` Karten bringt: die vorderen Preise plus Bonus. */
export function erloes(preise: number[], n: number): number {
  const bonus = n >= 5 ? 6 : n === 4 ? 4 : n === 3 ? 2 : 0;
  return preise.slice(0, n).reduce((a, b) => a + b, 0) + bonus;
}
