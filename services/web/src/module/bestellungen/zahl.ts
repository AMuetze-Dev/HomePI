/** Mengen: Anzeige mit Komma, Schritte von 1, höchstens zwei Nachkommastellen. */

export const HOECHSTMENGE = 9999;

const runde = (n: number) => Math.round(n * 100) / 100;

export const mehr = (menge: number) => Math.min(HOECHSTMENGE, runde(menge + 1));
export const weniger = (menge: number) => Math.max(0, runde(menge - 1));

export const mengeText = (menge: number) => String(runde(menge)).replace(".", ",");
export const mengeAus = (text: string) => Number(text.replace(",", ".")) || 0;

export const gewaehlt = (produkte: { menge: number }[]) =>
  produkte.filter((p) => p.menge > 0).length;

export function auswahlText(anzahl: number): string {
  if (anzahl === 0) return "noch nichts ausgewählt";
  return anzahl === 1 ? "1 Produkt ausgewählt" : `${anzahl} Produkte ausgewählt`;
}

/** "2026-12-10" → "10.12.2026" */
export const datumText = (iso: string) => iso.split("-").reverse().join(".");
