import { describe, expect, it } from "vitest";

import { kategorienVon, OHNE_KATEGORIE, passt } from "./katalogsuche";
import { frage } from "./testdaten";

const PARIS = frage({ text: "Hauptstadt von Frankreich?", kategorie: "Erdkunde" });
const FARBE = frage({
  id: "f2",
  text: "Welche Farbe hat der Himmel?",
  kategorie: "",
  daten: {
    typ: "auswahl",
    optionen: [
      { text: "Grün", richtig: false },
      { text: "Blau", richtig: true },
    ],
  },
});

describe("Fragen durchsuchen", () => {
  it("findet ohne Suche und Filter alles", () => {
    expect(passt(PARIS, "", "")).toBe(true);
  });

  it("sucht in Text, Kategorie und Lösung - ohne Rücksicht auf Schreibweise", () => {
    expect(passt(PARIS, "hauptstadt", "")).toBe(true);
    expect(passt(PARIS, "ERDKUNDE", "")).toBe(true);
    expect(passt(PARIS, "paris", "")).toBe(true);
    expect(passt(PARIS, "berlin", "")).toBe(false);
  });

  it("findet auch Antwortoptionen und ignoriert Akzente und Leerraum", () => {
    expect(passt(FARBE, "grun", "")).toBe(true);
    expect(passt(FARBE, "  welche   farbe ", "")).toBe(true);
  });

  it("verlangt bei mehreren Wörtern jedes", () => {
    expect(passt(PARIS, "hauptstadt paris", "")).toBe(true);
    expect(passt(PARIS, "hauptstadt berlin", "")).toBe(false);
  });

  it("filtert nach Kategorie, auch nach „ohne Kategorie“", () => {
    expect(passt(PARIS, "", "Erdkunde")).toBe(true);
    expect(passt(PARIS, "", "Kunst")).toBe(false);
    expect(passt(FARBE, "", OHNE_KATEGORIE)).toBe(true);
    expect(passt(PARIS, "", OHNE_KATEGORIE)).toBe(false);
  });

  it("listet die Kategorien sortiert und ohne Doppelte", () => {
    const fragen = [PARIS, FARBE, frage({ id: "f3", kategorie: "Kunst" }), PARIS];
    expect(kategorienVon(fragen)).toEqual({
      kategorien: ["Erdkunde", "Kunst"],
      ohne: true,
    });
    expect(kategorienVon([PARIS])).toEqual({ kategorien: ["Erdkunde"], ohne: false });
  });
});
