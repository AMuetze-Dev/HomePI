import { readFileSync } from "node:fs";
import { resolve } from "node:path";

import { describe, expect, it } from "vitest";

/**
 * App-Zeichen in einem Stil statt in zwölf Farben.
 *
 * Bunte Einzelfarben je Artefakt sind der Stil von gestern. Die Zeichen
 * tragen jetzt alle die gewählte Grundfarbe - dieselbe Fläche, dasselbe
 * Symbol in Akzent. Unterscheiden tut sie das Symbol, nicht die Farbe.
 */
const zeichenCss = readFileSync(
  resolve(__dirname, "ArtefaktZeichen.module.css"),
  "utf-8",
);
const tokens = readFileSync(resolve(__dirname, "../styles/tokens.css"), "utf-8");

describe("Der Stil der App-Zeichen", () => {
  it("kennt keine Einzelfarben mehr", () => {
    expect(zeichenCss).not.toMatch(/--kenn-|data-farbe/);
    expect(tokens).not.toMatch(/--kenn-/);
  });

  it("nimmt seine Farbe aus dem Akzent der Grundfarbe", () => {
    expect(zeichenCss).toMatch(/var\(--zeichen-symbol\)/);
    for (const rolle of [
      "zeichen-flaeche-oben",
      "zeichen-flaeche-unten",
      "zeichen-symbol",
    ]) {
      expect(tokens, rolle).toMatch(
        new RegExp(
          `--${rolle}: light-dark\\(var\\(--akzent-\\d00\\), var\\(--akzent-\\d00\\)\\)`,
        ),
      );
    }
  });
});
