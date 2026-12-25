/** Wie die Statistik ihre Zahlen schreibt. */

const EINE_STELLE = new Intl.NumberFormat("de-DE", {
  minimumFractionDigits: 1,
  maximumFractionDigits: 1,
});

export function eineStelle(wert: number): string {
  return EINE_STELLE.format(wert);
}

/** Ohne Spiele gibt es keinen Durchschnitt - und keine Null, die so aussieht. */
export function jeSpiel(anzahl: number, spiele: number): string {
  return spiele > 0 ? eineStelle(anzahl / spiele) : "–";
}

export function kartenSumme(k: { gelb: number; gelbrot: number; rot: number }): number {
  return k.gelb + k.gelbrot + k.rot;
}

const MONATE = [
  "Januar",
  "Februar",
  "März",
  "April",
  "Mai",
  "Juni",
  "Juli",
  "August",
  "September",
  "Oktober",
  "November",
  "Dezember",
];

/** "2026-09" → "September 2026". Die Zahl allein liest niemand als Monat. */
export function alsMonat(wert: string): string {
  const [jahr, monat] = wert.split("-");
  const name = MONATE[Number(monat) - 1];
  return name ? `${name} ${jahr}` : wert;
}

/** "2026-09" → "Sep" - unter einer Säule ist kein Platz für mehr. */
export function alsMonatKurz(wert: string): string {
  return alsMonat(wert).slice(0, 3);
}
