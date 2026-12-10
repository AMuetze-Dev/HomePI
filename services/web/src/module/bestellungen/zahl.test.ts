import { describe, expect, it } from "vitest";

import { auswahlText, datumText, mehr, mengeAus, mengeText, weniger } from "./zahl";

describe("Mengen", () => {
  it("zählt in ganzen Schritten und bleibt in den Grenzen", () => {
    expect(mehr(0.1)).toBe(1.1);
    expect(mehr(9999)).toBe(9999);
    expect(weniger(0.5)).toBe(0);
  });

  it("schreibt und liest das Komma", () => {
    expect(mengeText(0.1 + 0.2)).toBe("0,3");
    expect(mengeAus("2,5")).toBe(2.5);
    expect(mengeAus("3,")).toBe(3);
    expect(mengeAus("")).toBe(0);
  });

  it("nennt Auswahl und Datum", () => {
    expect(auswahlText(0)).toBe("noch nichts ausgewählt");
    expect(auswahlText(1)).toBe("1 Produkt ausgewählt");
    expect(auswahlText(4)).toBe("4 Produkte ausgewählt");
    expect(datumText("2026-12-01")).toBe("01.12.2026");
  });
});
