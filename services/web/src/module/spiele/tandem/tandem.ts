import type { TandemBrettSicht, TandemSicht } from "../api";

export function brettname(i: number): string {
  return i === 0 ? "Brett A" : "Brett B";
}

/** Wer an diesem Brett gerade zieht - oder `null`, wenn die Partie vorbei ist. */
export function dranAn(sicht: TandemSicht, brett: TandemBrettSicht): number | null {
  return sicht.dran.find((p) => p === brett.weiss || p === brett.schwarz) ?? null;
}

/** Die Reserve als Steine, gleiche Figuren zusammengefasst. */
export function gezaehlt(codes: string[]): [string, number][] {
  const zahl = new Map<string, number>();
  for (const c of codes) zahl.set(c, (zahl.get(c) ?? 0) + 1);
  return [...zahl];
}
