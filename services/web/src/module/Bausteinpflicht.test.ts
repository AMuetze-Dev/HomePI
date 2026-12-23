import { readdirSync, readFileSync, statSync } from "node:fs";
import { join, relative, resolve } from "node:path";

import { describe, expect, it } from "vitest";

/**
 * Ein Artefakt baut aus den Bausteinen in `src/ui`, nicht aus rohen
 * Bedienelementen.
 *
 * Solange ein Artefakt `<button>` oder `<select>` selbst schreiben darf,
 * bringt es auch seine eigene Höhe, Rundung und Fokusfarbe mit - so kamen
 * vor dem Umbau zwölf Artefakte auf rund 120 eigene Knöpfe und Felder in
 * einem Dutzend Spielarten. Was ein Artefakt wirklich braucht und `ui`
 * nicht hat, wird dort ein Baustein, damit das nächste es auch hat.
 *
 * Eine Fläche, die selbst wie Inhalt aussieht (eine Zeile, eine Karte),
 * nimmt `Druckflaeche`. Ausnahmen stehen unten mit ihrem Grund; die Liste
 * soll nicht wachsen.
 */

const AUSNAHMEN: Record<string, string> = {
  // Das Eingabefeld liegt deckungsgleich über der Färbung und hat durch-
  // sichtige Schrift. Jede Kante, jeder Innenabstand und jede Mindesthöhe
  // eines Bausteins verschöbe den Text gegen seine Farbe.
  "staffelpilot/Quelltexteditor.tsx": "<textarea",
};

const MODULE = resolve(__dirname);

function ansichten(ordner: string): string[] {
  return readdirSync(ordner).flatMap((name) => {
    const pfad = join(ordner, name);
    if (statSync(pfad).isDirectory()) return ansichten(pfad);
    return pfad.endsWith(".tsx") && !pfad.includes(".test.") ? [pfad] : [];
  });
}

describe("Artefakte bauen aus den Bausteinen", () => {
  it("kein rohes <button>, <input>, <select> oder <textarea>", () => {
    const verstoesse = ansichten(MODULE).flatMap((pfad) => {
      const datei = relative(MODULE, pfad).replaceAll("\\", "/");
      return readFileSync(pfad, "utf-8")
        .split("\n")
        .flatMap((zeile, i) =>
          /<(button|input|select|textarea)\b/.test(zeile) &&
          AUSNAHMEN[datei] !== zeile.trim()
            ? [`${datei}:${i + 1} ${zeile.trim()}`]
            : [],
        );
    });
    expect(verstoesse).toEqual([]);
  });

  it("keine eigene Beschriftung um ein Feld - dafür gibt es Beschriftet", () => {
    // Zwölf Artefakte, vier Arten Beschriftung: mittelfett, ohne Gewicht,
    // winzig und leise, gar keine eigene Schrift. Ein <label> um Eingabe,
    // Wahl oder Mehrzeiler ist genau die Stelle, an der das auseinanderlief.
    const verstoesse = ansichten(MODULE).flatMap((pfad) => {
      const datei = relative(MODULE, pfad).replaceAll("\\", "/");
      const text = readFileSync(pfad, "utf-8");
      return [...text.matchAll(/<label\b[^>]*>([\s\S]*?)<\/label>/g)]
        .filter((m) => /<(Eingabe|Wahl|Mehrzeiler)\b/.test(m[1] ?? ""))
        .map((m) => `${datei}:${text.slice(0, m.index).split("\n").length}`);
    });
    expect(verstoesse).toEqual([]);
  });

  it("ein Knopf tauscht beim Arbeiten nicht seine Beschriftung - dafür gibt es arbeitet", () => {
    // "Speichern" gegen "Wird gespeichert …" macht den Knopf breiter und
    // schiebt seine Nachbarn beiseite. `arbeitet` + `arbeitsText` hält die Breite.
    const verstoesse = ansichten(MODULE).flatMap((pfad) => {
      const datei = relative(MODULE, pfad).replaceAll("\\", "/");
      const text = readFileSync(pfad, "utf-8");
      return [
        ...text.matchAll(/\{[^{}?]+\?\s*"[^"]*…"\s*:\s*"[^"]+"\s*\}\s*<\/Knopf>/g),
      ].map((m) => `${datei}:${text.slice(0, m.index).split("\n").length}`);
    });
    expect(verstoesse).toEqual([]);
  });
});
