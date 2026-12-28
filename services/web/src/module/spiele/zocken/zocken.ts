import type { HoldemSicht } from "../api";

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
