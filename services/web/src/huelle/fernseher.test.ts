import { afterEach, describe, expect, it, vi } from "vitest";

import {
  dehneBedingung,
  istFernseher,
  richteFernseherEin,
  vergroesserung,
} from "./fernseher";

const SAMSUNG =
  "Mozilla/5.0 (SMART-TV; Linux; Tizen 5.0) AppleWebKit/537.36 (KHTML, like Gecko) SamsungBrowser/2.2 Chrome/63.0.3239.84 TV Safari/537.36";
const LG =
  "Mozilla/5.0 (Web0S; Linux/SmartTV) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/79.0.3945.79 Safari/537.36";
const RECHNER =
  "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/143.0.0.0 Safari/537.36";
const HANDY =
  "Mozilla/5.0 (Linux; Android 16; SM-S931B) AppleWebKit/537.36 (KHTML, like Gecko) SamsungBrowser/29.0 Chrome/136.0.0.0 Mobile Safari/537.36";

describe("Fernseher erkennen", () => {
  it.each([SAMSUNG, LG])("erkennt %s", (kennung) => {
    expect(istFernseher(kennung)).toBe(true);
  });

  it.each([RECHNER, HANDY, ""])("lässt %s in Ruhe", (kennung) => {
    expect(istFernseher(kennung)).toBe(false);
  });
});

describe("Vergrößerung", () => {
  it("zeichnet Full HD anderthalbfach", () => {
    expect(vergroesserung(1920)).toBe(1.5);
  });

  it("verkleinert nie und wächst nicht ins Uferlose", () => {
    expect(vergroesserung(960)).toBe(1);
    expect(vergroesserung(9999)).toBe(3);
  });

  it("dehnt die Umbrüche mit, Pixel nicht", () => {
    expect(dehneBedingung("(min-width: 48rem) and (max-height: 500px)", 1.5)).toBe(
      "(min-width: 72rem) and (max-height: 500px)",
    );
  });
});

describe("Einrichten", () => {
  const wurzel = document.documentElement;
  afterEach(() => {
    vi.restoreAllMocks();
    wurzel.removeAttribute("data-geraet");
    wurzel.style.fontSize = "";
    document.head.innerHTML = "";
  });

  it("ändert am Rechner nichts", () => {
    richteFernseherEin();
    expect(wurzel).not.toHaveAttribute("data-geraet");
    expect(wurzel.style.fontSize).toBe("");
  });

  it("vergrößert Schrift und Umbrüche, und zwar immer vom Urtext aus", () => {
    vi.spyOn(navigator, "userAgent", "get").mockReturnValue(SAMSUNG);
    vi.spyOn(window, "innerWidth", "get").mockReturnValue(1920);
    const blatt = document.createElement("style");
    blatt.textContent = "@media (min-width: 48rem) { p { color: red } }";
    document.head.append(blatt);

    richteFernseherEin();
    window.dispatchEvent(new Event("resize"));

    expect(wurzel).toHaveAttribute("data-geraet", "fernseher");
    expect(wurzel.style.fontSize).toBe("24px");
    const regel = blatt.sheet?.cssRules[0] as CSSMediaRule;
    expect(regel.media.mediaText).toBe("(min-width: 72rem)");
  });
});
