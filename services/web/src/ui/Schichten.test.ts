import { readdirSync, readFileSync } from "node:fs";
import { join, resolve } from "node:path";

import { describe, expect, it } from "vitest";

/**
 * Atomic Design: Jede Stufe baut nur aus den Stufen darunter.
 *
 *   atome       - ein Bedienelement oder Zeichen, sonst nichts
 *   molekuele   - wenige Atome zu einer Aufgabe (Beschriftung + Feld + Fehler)
 *   organismen  - eigenständige Abschnitte einer Fläche (Tafel, Tabelle, Dialog)
 *   vorlagen    - Gerüst einer Seite (Breite, Raster)
 *
 * Ein Atom, das ein Molekül importiert, ist keines mehr - und sobald das
 * einmal geht, wächst die Ordnung wieder zu einem Haufen zusammen.
 */
const STUFEN = ["atome", "molekuele", "organismen", "vorlagen"] as const;
const UI = resolve(__dirname);

function dateien(stufe: string): string[] {
  return readdirSync(join(UI, stufe)).filter(
    (d) => /\.tsx?$/.test(d) && !d.includes(".test."),
  );
}

describe("Die Bausteine in Stufen", () => {
  it("liegen jeder in genau einer Stufe, nicht lose in ui/", () => {
    const lose = readdirSync(UI).filter(
      (d) => /\.(tsx?|css)$/.test(d) && !d.includes(".test.") && d !== "index.ts",
    );
    expect(lose).toEqual([]);
  });

  it.each(STUFEN.map((s, i) => [s, i] as const))(
    "%s benutzen nur die eigene Stufe und die darunter",
    (stufe, rang) => {
      const verstoesse = dateien(stufe).flatMap((datei) => {
        const text = readFileSync(join(UI, stufe, datei), "utf-8");
        return [...text.matchAll(/from "\.\.\/(\w+)\//g)]
          .map((t) => t[1] ?? "")
          .filter((ziel) => STUFEN.indexOf(ziel as (typeof STUFEN)[number]) > rang)
          .map((ziel) => `${stufe}/${datei} -> ${ziel}`);
      });
      expect(verstoesse).toEqual([]);
    },
  );
});
