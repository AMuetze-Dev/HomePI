import { readFileSync } from "node:fs";
import { resolve } from "node:path";

import { describe, expect, it } from "vitest";

/**
 * Die Schriftfarben gegen jeden Grund, nachgerechnet aus tokens.css.
 *
 * WCAG AA verlangt 4,5:1 für normale Schrift. „Leise" steht ausgerechnet
 * an der kleinsten Schrift - Nummern, Fußzeilen, Nebensachen -, also gilt
 * dort keine Ausnahme für große Schrift. Gerechnet wird gegen jede Fläche,
 * auf der Text liegen kann, in Hell und Dunkel und für jede Grundfarbe.
 */

const css = readFileSync(resolve(__dirname, "tokens.css"), "utf-8");

/** Die Hexwerte eines Blocks - `:root` oder `[data-grund="…"]`. */
function block(waehler: string): Record<string, string> {
  const anfang = css.indexOf(`${waehler} {`);
  if (anfang < 0) throw new Error(`${waehler} fehlt in tokens.css`);
  const inhalt = css.slice(anfang, css.indexOf("\n}", anfang));
  const werte: Record<string, string> = {};
  for (const [, name, wert] of inhalt.matchAll(/--([\w-]+):\s*(#[0-9a-fA-F]{6})\s*;/g)) {
    if (name && wert) werte[name] = wert;
  }
  return werte;
}

/** `light-dark(a, b)` einer Rolle, mit Variablen aufgelöst. */
function rolle(name: string, werte: Record<string, string>): [string, string] {
  const treffer = new RegExp(
    `--${name}:\\s*light-dark\\(([^,]+),\\s*([^)]+\\)?)\\)`,
  ).exec(css);
  if (!treffer?.[1] || !treffer[2]) throw new Error(`--${name} ist kein light-dark()`);
  const loese = (teil: string) => {
    const roh = teil.trim();
    if (roh.startsWith("#")) return roh;
    const variable = /var\(--([\w-]+)\)/.exec(roh)?.[1];
    const wert = variable ? werte[variable] : undefined;
    if (!wert) throw new Error(`${roh} in --${name} nicht auflösbar`);
    return wert;
  };
  return [loese(treffer[1]), loese(treffer[2])];
}

function leuchtdichte(hex: string): number {
  const kanaele = [1, 3, 5].map((i) => parseInt(hex.slice(i, i + 2), 16) / 255);
  const [r = 0, g = 0, b = 0] = kanaele.map((c) =>
    c <= 0.03928 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4,
  );
  return 0.2126 * r + 0.7152 * g + 0.0722 * b;
}

function kontrast(a: string, b: string): number {
  const [hell, dunkel] = [leuchtdichte(a), leuchtdichte(b)].sort((x, y) => y - x);
  return ((hell ?? 0) + 0.05) / ((dunkel ?? 0) + 0.05);
}

// Was eine Grundfarbe ändert, steht für Nocturne in einem eigenen Block.
const GRUNDLAGE = { ...block(":root"), ...block('[data-grund="nocturne"]') };
const GRUENDE = ["nocturne", "schiefer", "glut", "moos", "bernstein"];

function werteFuer(grund: string): Record<string, string> {
  return grund === "nocturne"
    ? GRUNDLAGE
    : { ...GRUNDLAGE, ...block(`[data-grund="${grund}"]`) };
}

describe.each(GRUENDE)("Schrift auf dem Grund „%s“", (grund) => {
  const werte = werteFuer(grund);
  const flaechen = {
    hell: [werte["ton-100"], werte["ton-50"], werte["ton-200"]],
    dunkel: [
      werte["ton-950"],
      werte["dunkel-flaeche"],
      werte["dunkel-flaeche-erhoben"],
      werte["dunkel-flaeche-gedaempft"],
    ],
  };

  it.each(["farbe-text", "farbe-text-gedaempft", "farbe-text-leise"])(
    "%s erreicht auf jeder Fläche 4,5:1",
    (name) => {
      const [hell, dunkel] = rolle(name, werte);
      for (const flaeche of flaechen.hell) {
        expect(kontrast(hell, flaeche ?? "")).toBeGreaterThanOrEqual(4.5);
      }
      for (const flaeche of flaechen.dunkel) {
        expect(kontrast(dunkel, flaeche ?? "")).toBeGreaterThanOrEqual(4.5);
      }
    },
  );
});

describe.each(GRUENDE)("Akzent auf dem Grund „%s“", (grund) => {
  const werte = werteFuer(grund);

  it("die Schrift auf dem gefüllten Primärknopf erreicht 4,5:1", () => {
    // Die Primäraktion ist eine gefüllte Fläche im Akzent - ihre Beschriftung
    // muss darauf so gut lesbar sein wie Text auf dem Grund.
    const [flaecheHell, flaecheDunkel] = rolle("farbe-aktion", werte);
    const [schriftHell, schriftDunkel] = rolle("farbe-aktion-schrift", werte);
    expect(kontrast(schriftHell, flaecheHell)).toBeGreaterThanOrEqual(4.5);
    expect(kontrast(schriftDunkel, flaecheDunkel)).toBeGreaterThanOrEqual(4.5);
  });

  it("Akzent als Schrift erreicht auf jeder Fläche 4,5:1", () => {
    const [hell, dunkel] = rolle("farbe-akzent-schrift", werte);
    for (const flaeche of [werte["ton-100"], werte["ton-50"], werte["ton-200"]]) {
      expect(kontrast(hell, flaeche ?? "")).toBeGreaterThanOrEqual(4.5);
    }
    for (const flaeche of [
      werte["ton-950"],
      werte["dunkel-flaeche"],
      werte["dunkel-flaeche-erhoben"],
    ]) {
      expect(kontrast(dunkel, flaeche ?? "")).toBeGreaterThanOrEqual(4.5);
    }
  });
});

describe.each(GRUENDE)("Spielknöpfe auf dem Grund „%s“", (grund) => {
  const werte = werteFuer(grund);

  // Ein Spielknopf in „gut", „fehler" oder „warnung" ist eine gefüllte
  // Fläche in der Signalfarbe; die Schrift darauf ist die Farbe des Grunds.
  it.each(["signal-gut", "signal-fehler", "signal-warnung"])(
    "die Schrift auf %s erreicht 4,5:1",
    (signal) => {
      const [flaecheHell, flaecheDunkel] = rolle(signal, werte);
      const [schriftHell, schriftDunkel] = rolle("farbe-grund", werte);
      expect(kontrast(schriftHell, flaecheHell)).toBeGreaterThanOrEqual(4.5);
      expect(kontrast(schriftDunkel, flaecheDunkel)).toBeGreaterThanOrEqual(4.5);
    },
  );
});

describe.each(GRUENDE)("Etiketten auf dem Grund „%s“", (grund) => {
  const werte = werteFuer(grund);

  // Ein getöntes Etikett - „bestätigt", „Verwalter", „prüfen" - schreibt die
  // Signalfarbe auf ihre eigene, blasse Fläche. Das ist die kleinste Schrift
  // der Oberfläche (12 px), also gilt 4,5:1 ohne Ausnahme.
  it.each(["signal-gut", "signal-fehler", "signal-warnung"])(
    "%s als Schrift auf seiner Fläche erreicht 4,5:1",
    (signal) => {
      const [schriftHell, schriftDunkel] = rolle(signal, werte);
      const [flaecheHell, flaecheDunkel] = rolle(`${signal}-flaeche`, werte);
      expect(kontrast(schriftHell, flaecheHell)).toBeGreaterThanOrEqual(4.5);
      expect(kontrast(schriftDunkel, flaecheDunkel)).toBeGreaterThanOrEqual(4.5);
    },
  );
});

describe.each(GRUENDE)("Bedienelemente auf dem Grund „%s“", (grund) => {
  const werte = werteFuer(grund);
  const flaechen = {
    hell: [werte["ton-100"], werte["ton-50"], werte["ton-200"]],
    dunkel: [werte["ton-950"], werte["dunkel-flaeche"], werte["dunkel-flaeche-erhoben"]],
  };

  // WCAG 1.4.11: Was ein Bedienelement erkennbar macht - der Fokusring
  // (--farbe-fokus ist der Akzent), der Rand eines leeren Kästchens -,
  // braucht 3:1 gegen seine Umgebung. --farbe-rand-stark ist dafür zu blass;
  // sie trennt Flächen und darf das.
  it.each(["farbe-akzent", "farbe-rand-bedien"])(
    "%s erreicht auf jeder Fläche 3:1",
    (name) => {
      const [hell, dunkel] = rolle(name, werte);
      for (const flaeche of flaechen.hell) {
        expect(kontrast(hell, flaeche ?? "")).toBeGreaterThanOrEqual(3);
      }
      for (const flaeche of flaechen.dunkel) {
        expect(kontrast(dunkel, flaeche ?? "")).toBeGreaterThanOrEqual(3);
      }
    },
  );
});

describe("Die Grundfarbe ist ein Farbschema", () => {
  // Nach dem Umbau änderte die Wahl nur noch einen kaum sichtbaren Stich
  // des Hintergrunds; Akzent und Primäraktion blieben immer Indigo. Wer in
  // den Einstellungen „Moos" wählt, soll aber Moos sehen.
  const akzente = GRUENDE.map((grund) => werteFuer(grund)["akzent-600"]);

  it("gibt jeder Grundfarbe einen eigenen Akzent", () => {
    expect(new Set(akzente).size).toBe(GRUENDE.length);
  });

  it("färbt die Primäraktion mit dem Akzent", () => {
    const aktionen = GRUENDE.map((grund) =>
      rolle("farbe-aktion", werteFuer(grund)).join(),
    );
    expect(new Set(aktionen).size).toBe(GRUENDE.length);
  });

  it.each(["glut", "moos", "bernstein"])(
    "tönt die dunklen Flächen von „%s“ erkennbar",
    (grund) => {
      const werte = werteFuer(grund);
      for (const name of ["ton-950", "dunkel-flaeche", "dunkel-flaeche-erhoben"]) {
        const hex = werte[name] ?? "#000000";
        const kanaele = [1, 3, 5].map((i) => parseInt(hex.slice(i, i + 2), 16));
        expect(Math.max(...kanaele) - Math.min(...kanaele), name).toBeGreaterThanOrEqual(
          12,
        );
      }
    },
  );
});

describe("Der Farbtupfen für Nocturne", () => {
  // Jeder Tupfen trägt `data-grund` selbst und rechnet mit dessen Werten.
  // Nocturne stand nur an `:root` - sein Tupfen erbte deshalb die Farben
  // der gerade gewählten Grundfarbe und sah aus wie sie.
  it("trägt Grund und Akzent von Nocturne am eigenen Attribut", () => {
    const eigen = block('[data-grund="nocturne"]');
    for (const name of [
      "ton-100",
      "ton-950",
      "dunkel-flaeche",
      "akzent-600",
      "akzent-500",
    ]) {
      expect(eigen[name], name).toBeDefined();
    }
  });
});
