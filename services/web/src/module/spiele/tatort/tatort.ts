import type { TatortDing, TatortSicht } from "../api";

export const DINGE: Record<TatortDing, { name: string; zeichen: string }> = {
  stuhl: { name: "Stuhl", zeichen: "🪑" },
  bett: { name: "Bett", zeichen: "🛏️" },
  teppich: { name: "Teppich", zeichen: "🟫" },
  tisch: { name: "Tisch", zeichen: "🍽️" },
  pflanze: { name: "Pflanze", zeichen: "🪴" },
  regal: { name: "Regal", zeichen: "📚" },
};

/** Wo auf Tischen, Pflanzen und Regalen niemand stehen kann. */
export const GESPERRT: ReadonlySet<TatortDing> = new Set(["tisch", "pflanze", "regal"]);

/** Wo die Personen stehen: gestellt - oder am Ende, wo sie wirklich waren. */
export function aufstellung(sicht: TatortSicht): (number | null)[] {
  return sicht.loesung ?? sicht.platz;
}

/** Je Feld, wer darauf steht. */
export function personenAuf(sicht: TatortSicht): Map<number, number[]> {
  const auf = new Map<number, number[]>();
  aufstellung(sicht).forEach((feld, person) => {
    if (feld === null) return;
    auf.set(feld, [...(auf.get(feld) ?? []), person]);
  });
  return auf;
}

/** Wo eine Raumgrenze verläuft - für die dicken Wände. */
export function wand(sicht: TatortSicht, feld: number, dx: number, dy: number): boolean {
  const g = sicht.groesse;
  const x = (feld % g) + dx;
  const y = Math.floor(feld / g) + dy;
  if (x < 0 || y < 0 || x >= g || y >= g) return false;
  return sicht.raeume[y * g + x] !== sicht.raeume[feld];
}

export function versucheSatz(sicht: TatortSicht): string {
  const rest = sicht.versuche - sicht.angeklagt.length;
  return rest === 1 ? "Noch 1 Versuch." : `Noch ${rest} Versuche.`;
}
