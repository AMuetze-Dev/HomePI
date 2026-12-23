import { describe, expect, it } from "vitest";

import { artefaktKuerzel } from "./kuerzel";

describe("artefaktKuerzel", () => {
  it("gibt einen Buchstaben, wo er reicht", () => {
    expect(artefaktKuerzel(["Haushaltsbuch", "Quiz", "IHK-Prüfung"])).toEqual([
      "H",
      "Q",
      "I",
    ]);
  });

  it("unterscheidet gleiche Anfänge mit einem zweiten Buchstaben", () => {
    // Drei S und zwei V nebeneinander waren in der Navigation nicht
    // auseinanderzuhalten - das Kürzel war Dekoration statt Orientierung.
    expect(
      artefaktKuerzel([
        "Schiedsrichter",
        "Spielrecht",
        "StaffelPilot",
        "Verwaltung",
        "Vorkochen",
      ]),
    ).toEqual(["Sc", "Sp", "St", "Ve", "Vo"]);
  });

  it("sucht weiter, wenn auch der zweite Buchstabe gleich ist", () => {
    expect(artefaktKuerzel(["Staffel", "Start"])).toEqual(["Sf", "Sr"]);
  });

  it("nimmt nur das erste Wort des Titels", () => {
    expect(artefaktKuerzel(["Bestellungen Kantine", "Bank"])).toEqual(["Be", "Ba"]);
  });

  it("eine leere Liste ergibt keine Kürzel", () => {
    expect(artefaktKuerzel([])).toEqual([]);
  });

  it("ein Titel ohne Buchstaben bekommt ein Fragezeichen", () => {
    expect(artefaktKuerzel(["", "   ", "---"])).toEqual(["?", "?", "?"]);
  });

  it("ein Zeichen vor dem Titel verschluckt ihn nicht", () => {
    // "🎲 Würfel": das erste Wort ist kein Wort. Das Kürzel kommt aus dem
    // ersten, das Buchstaben hat.
    expect(artefaktKuerzel(["🎲 Würfel", "Quiz"])).toEqual(["W", "Q"]);
  });

  it("Groß und klein sind derselbe Anfang", () => {
    expect(artefaktKuerzel(["quiz", "Quark"])).toEqual(["Qi", "Qa"]);
  });

  it("Umlaute werden groß geschrieben wie andere Buchstaben", () => {
    expect(artefaktKuerzel(["ärger"])).toEqual(["Ä"]);
  });

  it("zwei gleiche Titel bekommen dasselbe Kürzel statt einen Absturz", () => {
    expect(artefaktKuerzel(["Quiz", "Quiz"])).toEqual(["Qu", "Qu"]);
  });

  it("ein einbuchstabiger Titel neben einem längeren bleibt bei einem Buchstaben", () => {
    expect(artefaktKuerzel(["A", "Anna"])).toEqual(["A", "An"]);
  });
});
