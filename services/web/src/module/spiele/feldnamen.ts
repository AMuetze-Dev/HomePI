/** Wie Felder und Steine heißen - vorgelesen und im Test gesucht. */

/** Wie auf dem Schach- oder Damebrett: a1 unten links, Zeile 8 oben. */
export function brettname(x: number, y: number, hoehe = 8): string {
  return `${String.fromCharCode(97 + x)}${hoehe - y}`;
}

/** Wessen Stein, aus Sicht dieses Geräts. */
export function besitz(
  stein: number,
  sitz: number | null,
  namen: string[],
  wort = "Stein",
  mein = `dein ${wort}`,
) {
  if (!stein) return undefined;
  if (stein === sitz) return mein;
  return `${wort} von ${namen[stein - 1] ?? `Spieler ${stein}`}`;
}

/** Buchstabe für die Spalte, Zahl für die Zeile von oben: „H8" ist die Mitte. */
export function punktname(feld: number, groesse: number): string {
  return `${String.fromCharCode(65 + (feld % groesse))}${Math.floor(feld / groesse) + 1}`;
}
