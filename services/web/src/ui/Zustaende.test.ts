import { readdirSync, readFileSync } from "node:fs";
import { join, resolve } from "node:path";

import { describe, expect, it } from "vitest";

/**
 * Ein gewählter Zustand bleibt sichtbar, solange der Zeiger darauf liegt.
 *
 * `.chip:hover:not(:disabled)` wiegt drei Klassen, `.chip[aria-pressed="true"]`
 * nur zwei. Ohne eigene Regel für „gewählt und gezeigt" gewinnt das Zeigen -
 * und wer einen Chip antippt, sieht genau in dem Moment, in dem er die Wahl
 * bestätigt haben will, die ungewählte Farbe. Am Telefon bleibt `:hover` nach
 * dem Tippen sogar stehen.
 */
const UI = resolve(__dirname);
const STUFEN = ["atome", "molekuele", "organismen", "vorlagen"];

function cssDateien(): [string, string][] {
  return STUFEN.flatMap((stufe) =>
    readdirSync(join(UI, stufe))
      .filter((d) => d.endsWith(".module.css"))
      .map((d): [string, string] => [
        `${stufe}/${d}`,
        readFileSync(join(UI, stufe, d), "utf-8"),
      ]),
  );
}

describe("Gewählte Bausteine", () => {
  it.each(cssDateien().filter(([, css]) => css.includes('[aria-pressed="true"]')))(
    "%s: gewählt bleibt beim Zeigen gewählt",
    (_name, css) => {
      const hatHover = /:hover:not\(:disabled\)/.test(css);
      const gewaehltBeimZeigen = /\[aria-pressed="true"\]:hover/.test(css);
      expect(!hatHover || gewaehltBeimZeigen).toBe(true);
    },
  );
});
