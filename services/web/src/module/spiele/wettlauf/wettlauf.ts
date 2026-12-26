import type { RennSicht, SudokuSicht } from "../api";

/** Ein Rennsudoku so, wie das Sudoku-Brett es zeichnet - alle Zahlen von `sitz`. */
export function alsSudoku(sicht: RennSicht, sitz: number | null): SudokuSicht {
  return {
    spiel: "sudoku",
    vorgabe: sicht.vorgabe,
    eintraege: sicht.eintraege,
    von: sicht.eintraege.map((e) => (e && sitz ? sitz : 0)),
    notizen: sicht.vorgabe.map(() => []),
    konflikte: sicht.konflikte,
    markiert: [],
    pruefungen: 0,
    offen: 0,
    loesung: sicht.loesung,
  };
}
