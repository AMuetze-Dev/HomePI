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
});
