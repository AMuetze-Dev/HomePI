import type { SudokuSicht } from "../api";

/** Wie weit die beiden sind - in einem Satz. */
export function sudokuStand(sicht: SudokuSicht): string {
  const teile = [
    sicht.offen === 0
      ? "Alles ausgefüllt - aber noch nicht richtig."
      : sicht.offen === 1
        ? "Noch 1 Feld frei."
        : `Noch ${sicht.offen} Felder frei.`,
  ];
  if (sicht.markiert.length === 1) teile.push("1 Zahl ist falsch.");
  else if (sicht.markiert.length > 1)
    teile.push(`${sicht.markiert.length} Zahlen sind falsch.`);
  return teile.join(" ");
}
