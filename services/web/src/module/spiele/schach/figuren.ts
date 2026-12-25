/** Figuren und Felder, wie das Brett sie zeigt und vorliest. */

const NAMEN: Record<string, string> = {
  K: "König",
  Q: "Dame",
  R: "Turm",
  B: "Läufer",
  N: "Springer",
  P: "Bauer",
};

/** Gefüllte Zeichen für beide Farben - die Farbe kommt aus dem CSS. Das
 *  angehängte U+FE0E verhindert, dass ein Handy den Bauern als Emoji malt. */
const ZEICHEN: Record<string, string> = {
  K: "♚\uFE0E",
  Q: "♛\uFE0E",
  R: "♜\uFE0E",
  B: "♝\uFE0E",
  N: "♞\uFE0E",
  P: "♟\uFE0E",
};

export function feldname(i: number): string {
  return `${"abcdefgh"[i % 8] ?? "?"}${Math.floor(i / 8) + 1}`;
}

/** „wQ" → „weiße Dame", „bP" → „schwarzer Bauer". */
export function figurName(code: string): string {
  const farbe = code[0] === "w" ? "weiß" : "schwarz";
  const art = code.slice(1);
  return `${farbe}${art === "Q" ? "e" : "er"} ${NAMEN[art] ?? art}`;
}

export function figurZeichen(code: string): string {
  return ZEICHEN[code.slice(1)] ?? "";
}

/** Die Felder in der Reihenfolge, in der sie von oben links erscheinen. */
export function reihenfolge(weissUnten: boolean): number[] {
  const felder: number[] = [];
  for (let zeile = 0; zeile < 8; zeile++) {
    for (let spalte = 0; spalte < 8; spalte++) {
      felder.push(weissUnten ? (7 - zeile) * 8 + spalte : zeile * 8 + (7 - spalte));
    }
  }
  return felder;
}
