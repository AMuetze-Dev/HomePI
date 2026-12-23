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
 * Die Ausnahmelisten unten sind kein Freibrief, sondern ein Rest: Sie nennen
 * die Stellen, die beim Einführen schon da waren und noch nicht gezogen sind.
 * Der Test verlangt GLEICHHEIT - eine neue Stelle fällt auf, und eine
 * behobene muss aus der Liste, damit sie nicht wieder hineinrutscht.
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
 * Eine Stelle als Datei und Inhalt, nicht als Zeilennummer: Sonst verschöbe
 * jede Änderung weiter oben in derselben Datei die Ausnahmeliste.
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
  "(pointer: coarse)",
  "(pointer: fine)",
  "(hover: none)",
  "(hover: hover)",
  "(prefers-reduced-motion: reduce)",
  "print",
]);

/** Noch nicht gezogen: Bestellungen bekommt eine eigene Stufe „gross". */
const SCHRIFT_REST = [
  "module/bestellungen/Bestellungen.module.css font-size: 1.75rem;",
  "module/bestellungen/Bestellungen.module.css font-size: 2.5rem;",
  "module/bestellungen/Bestellungen.module.css font-size: 2.25rem;",
  "module/bestellungen/Bestellungen.module.css font-size: 1.75rem;",
  "module/bestellungen/Bestellungen.module.css font-size: 2.75rem;",
  "module/bestellungen/Bestellungen.module.css font-size: 2.25rem;",
  "module/bestellungen/Bestellungen.module.css font-size: 1.75rem;",
];

/** Noch nicht gezogen: Maße, die eine Fläche eigens braucht. */
const UMBRUCH_REST = [
  "module/bestellungen/Bestellungen.module.css @media (width >= 68rem) {",
  "module/bestellungen/Bestellungen.module.css @media (height < 48rem) and (width >= 48rem) {",
  "module/ihk/IhkSeite.module.css @media (width >= 72rem) {",
  "module/ihk/IhkSeite.module.css @media (width >= 56rem) {",
  "module/kinderzimmer/KinderzimmerSeite.module.css @media (max-width: 30rem) {",
  // Leitstand und Anzeigetafel des Quiz: gemessen am Beamer, nicht am Telefon.
  "module/quiz/Quiz.module.css @media (width >= 80rem), (hover: none) and (width >= 48rem) {",
  "module/quiz/Quiz.module.css @media (max-width: 75rem) {",
  "seiten/SystemStatus.module.css @media (width < 30rem) {",
];

describe("Regeln des Designsystems", () => {
  it("Schriftgrößen kommen aus Tokens, nicht als px- oder rem-Zahl", () => {
    const verstoesse = zeilen
      .filter((z) => /font-size:\s*[\d.]+(px|rem)\b/.test(z.text))
      .map(stelle);
    expect(verstoesse).toEqual(SCHRIFT_REST);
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
    expect(verstoesse).toEqual(UMBRUCH_REST);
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
});
