import { readdirSync, readFileSync, statSync } from "node:fs";
import { join, relative, resolve } from "node:path";

import { describe, expect, it } from "vitest";

/**
 * Die Regeln aus docs/08-design.md, die sich nachzählen lassen.
 *
 * „Keine festen Werte" stand bisher nur im Text, und entsprechend lief es
 * auseinander: Schrift in px, vier Arten Fokusring, 22 Umbruchpunkte, wo vier
 * dokumentiert sind. Dieser Test liest jede CSS-Datei unter src/ und zählt,
 * was gegen eine Regel verstößt.
 *
 * Ausnahmen gibt es keine mehr. Wo eine Fläche nach ihrer eigenen Breite
 * umbricht (Quiz-Leitstand, Bestellungen), misst sie mit @container an
 * sich selbst - das ist kein Umbruchpunkt des Fensters und hier frei.
 */

const wurzel = resolve(__dirname, "..");

function cssDateien(ordner: string): string[] {
  return readdirSync(ordner).flatMap((name) => {
    const pfad = join(ordner, name);
    if (statSync(pfad).isDirectory()) return cssDateien(pfad);
    return pfad.endsWith(".css") && !pfad.endsWith("tokens.css") ? [pfad] : [];
  });
}

interface Zeile {
  datei: string;
  nummer: number;
  text: string;
}

const zeilen: Zeile[] = cssDateien(wurzel).flatMap((pfad) => {
  const datei = relative(wurzel, pfad).replaceAll("\\", "/");
  return readFileSync(pfad, "utf-8")
    .split("\n")
    .map((text, i) => ({ datei, nummer: i + 1, text }));
});

/**
 * Eine Stelle als Datei und Inhalt: So nennt ein roter Lauf, was gegen
 * welche Regel verstößt, ohne dass man Zeilen zählen muss.
 */
const stelle = (z: Zeile) => `${z.datei} ${z.text.trim()}`;

/** Die Umbruchpunkte aus docs/08-design.md, je in beide Richtungen. */
const UMBRUCH = new Set([
  "(width < 34rem)",
  "(width >= 34rem)",
  "(width < 40rem)",
  "(width >= 40rem)",
  "(width < 48rem)",
  "(width >= 48rem)",
  "(width < 60rem)",
  "(width >= 60rem)",
  // Die Höhe nur für das Tablet im Querformat: Dort soll im Ziffernfeld
  // nichts zu scrollen sein (Bestellungen).
  "(height < 48rem)",
  "(pointer: coarse)",
  "(pointer: fine)",
  "(hover: none)",
  "(hover: hover)",
  "(prefers-reduced-motion: reduce)",
  "print",
]);

describe("Regeln des Designsystems", () => {
  it("Schriftgrößen kommen aus Tokens, nicht als px- oder rem-Zahl", () => {
    const verstoesse = zeilen
      .filter((z) => /font-size:\s*[\d.]+(px|rem)\b/.test(z.text))
      .map(stelle);
    expect(verstoesse).toEqual([]);
  });

  it("keine Farbe als Hexwert außerhalb von tokens.css", () => {
    const verstoesse = zeilen
      .filter((z) => /#[0-9a-fA-F]{3,8}\b/.test(z.text))
      .map(stelle);
    expect(verstoesse).toEqual([]);
  });

  it("Umbruchpunkte nur aus der dokumentierten Reihe", () => {
    const verstoesse = zeilen
      .filter((z) => {
        const regel = /@media\s+([^{]+)\{/.exec(z.text)?.[1];
        if (!regel) return false;
        return regel
          .trim()
          .split(/\s*(?:,|\band\b)\s*/)
          .some((teil) => !UMBRUCH.has(teil.trim()));
      })
      .map(stelle);
    expect(verstoesse).toEqual([]);
  });

  it("der Fokusring kommt aus einem Token, nicht aus einer Zahl", () => {
    const verstoesse = zeilen
      .filter(
        (z) =>
          /outline:\s*\d+px\s+solid\s+var\(--farbe-fokus\)/.test(z.text) ||
          /box-shadow:[^;]*\d+px[^;]*var\(--farbe-(auswahl|fokus)\)/.test(z.text),
      )
      .map(stelle);
    expect(verstoesse).toEqual([]);
  });

  it("die Aktionsfarbe ist eine Fläche, keine Schrift", () => {
    // --farbe-aktion ist so gewählt, dass Weiß DARAUF 4,5:1 erreicht - nicht
    // umgekehrt. Als Schrift auf dem dunklen Grund liegt sie bei gut 3:1.
    // Für Schrift im Akzent gibt es --farbe-akzent-schrift.
    const verstoesse = zeilen
      .filter((z) => /(^|[\s;{])color:\s*var\(--farbe-aktion\)/.test(z.text))
      .map(stelle);
    expect(verstoesse).toEqual([]);
  });
});
