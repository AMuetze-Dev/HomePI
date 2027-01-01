// @vitest-environment node
/** Der Übersetzer für alte Browser (kompat/css.ts). */
import { describe, expect, it } from "vitest";

import { leereListe, leseToken, rechneFarbe, schreibeUm } from "../kompat/css";

const TOKEN = `:root {
  --hell: #ffffff;
  --farbe-text: light-dark(#111111, #eeeeee);
}`;

function uebersetze(css: string) {
  const liste = leereListe();
  const ergebnis = schreibeUm(css, leseToken(TOKEN), liste);
  return { css: ergebnis.css.replace(/\s+/g, " "), liste, offen: ergebnis.offen };
}

describe("Farben", () => {
  it("rechnet light-dark() je Thema aus", () => {
    const werte = new Map([["--a", "light-dark(#000000, #ffffff)"]]);
    const hell = rechneFarbe("var(--a)", werte, false);
    const dunkel = rechneFarbe("var(--a)", werte, true);
    expect(hell).not.toBeNull();
    expect(hell).not.toEqual(dunkel);
  });

  it("lässt weder light-dark() noch color-mix() stehen", () => {
    const { css } = uebersetze(
      `${TOKEN} .a { color: light-dark(#123456, #abcdef); background: color-mix(in srgb, #000000 50%, #ffffff); }`,
    );
    expect(css).not.toMatch(/light-dark|color-mix/);
    expect(css).toContain('data-kthema="dunkel"');
  });
});

describe("Abstände", () => {
  it("macht aus gap in einer Flexbox Außenabstände", () => {
    const { css } = uebersetze(".a { display: flex; gap: 8px; }");
    expect(css).toMatch(/\.a > :not\(:last-child\)[^{]*\{[^}]*--k-ar: 8px/);
  });

  it("lässt gap in einem Raster stehen", () => {
    const { css } = uebersetze(".a { display: grid; gap: 8px; }");
    expect(css).toMatch(/grid-gap: 8px|gap: 8px/);
    expect(css).not.toContain("--k-ar: 8px");
  });
});

describe("Was der alte Browser anders schreibt", () => {
  it.each([
    ["@media (width < 48rem) { .a { color: red } }", "(max-width: 47.99rem)"],
    [".a { padding-inline: 4px }", "padding-left: 4px"],
    [".a { inset: 0 }", "bottom: 0"],
    [".a { height: 100dvh }", "100vh"],
    [".a:focus-visible { color: red }", ".a:focus"],
    [".a:fullscreen { color: red }", ":-webkit-full-screen"],
  ])("%s enthält danach %s", (alt, neu) => {
    expect(uebersetze(alt).css).toContain(neu);
  });

  it("legt clamp() und :has() für den Browser bereit", () => {
    const { css, liste } = uebersetze(
      ".a { width: clamp(1rem, 2vw, 3rem) } .b:has(.c) { color: red }",
    );
    expect(css).not.toMatch(/clamp|:has/);
    expect(liste.masse).toHaveLength(1);
    expect(liste.hat).toHaveLength(1);
  });

  it("rückt in Rastern mit Mindesthöhe die Zeile in die Mitte", () => {
    const { css } = uebersetze(
      ".a { display: grid; place-items: center; min-height: 2rem }",
    );
    expect(css).toContain("align-content: center");
  });
});
