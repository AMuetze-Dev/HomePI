import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

const warte = () =>
  new Promise((fertig) => requestAnimationFrame(() => setTimeout(fertig, 0)));

async function lade(liste: Record<string, unknown> = {}) {
  vi.resetModules();
  (window as unknown as Record<string, unknown>).__kompat = {
    masse: [],
    behaelter: [],
    behaeltermasse: [],
    frei: [],
    verhaeltnisse: [],
    hat: [],
    ...liste,
  };
  return import("./layout");
}

// Ohne Abbau: Die Beobachter des Moduls leben länger als der einzelne Test.
window.matchMedia = (() => ({ matches: false })) as unknown as typeof window.matchMedia;

beforeEach(() => {
  document.body.innerHTML = "";
  document.documentElement.removeAttribute("style");
});
afterEach(() => {
  document.documentElement.removeAttribute("data-thema");
  vi.restoreAllMocks();
});

describe("Rechnen", () => {
  const mass = { breite: 1000, hoehe: 500, rem: 20 };

  it("löst min, max, clamp und calc auf", async () => {
    const { rechne } = await lade();
    expect(rechne("clamp(10, calc(2 * 30), 40)")).toBe(40);
    expect(rechne("max(1, min(5, 3))")).toBe(3);
  });

  it("wertet nichts aus, was keine Rechnung ist", async () => {
    const { rechne } = await lade();
    expect(rechne("alert(1)")).toBeNull();
    expect(rechne("")).toBeNull();
    expect(rechne("1 +")).toBeNull();
  });

  it("setzt Variablen und Einheiten ein", async () => {
    const { inPixel } = await lade();
    const variable = (n: string) => (n === "--a" ? "calc(var(--b) * 2)" : "1rem");
    expect(inPixel("min(var(--a), 50vw)", mass, variable)).toBe(40);
    expect(inPixel("10vh", mass, variable)).toBe(50);
  });

  it("misst cqw am Behälter und ohne ihn am Fenster", async () => {
    const { inPixel } = await lade();
    const innen = { breite: 200, hoehe: 100 };
    expect(inPixel("50cqw", { ...mass, innen }, () => "")).toBe(100);
    expect(inPixel("50cqw", mass, () => "")).toBe(500);
  });
});

describe("Nachtragen im Dokument", () => {
  it("legt die Größen als Variablen ab", async () => {
    await lade({ masse: [["--k-m1", "max(12px, 3px)"]] });
    expect(document.documentElement.style.getPropertyValue("--k-m1")).toBe("12px");
  });

  it("ersetzt :has() durch ein Merkmal und nimmt es wieder weg", async () => {
    await lade({ hat: [[".feld", ".fehler", "data-hat-1"]] });
    document.body.innerHTML = '<div class="feld"><i class="fehler"></i></div>';
    await warte();
    const feld = document.querySelector(".feld");
    expect(feld).toHaveAttribute("data-hat-1");
    feld?.replaceChildren();
    await warte();
    expect(feld).not.toHaveAttribute("data-hat-1");
  });

  it("merkt sich, wo bloßer Text neben einem Element steht", async () => {
    await lade();
    document.body.innerHTML = "<p><b>Code</b> ABC <i>x</i></p>";
    await warte();
    expect(document.querySelector("b")).toHaveAttribute("data-vor-text");
    expect(document.querySelector("i")).toHaveAttribute("data-nach-text");
  });

  it("zählt Schwebendes am Ende nicht als Nachbarn", async () => {
    await lade({ frei: [".schwebt"] });
    document.body.innerHTML = '<p><b></b><i></i><u class="schwebt"></u></p>';
    await warte();
    expect(document.querySelector("i")).toHaveAttribute("data-letztes");
    expect(document.querySelector("b")).not.toHaveAttribute("data-letztes");
  });

  it("gibt die Höhe zum Seitenverhältnis", async () => {
    await lade({ verhaeltnisse: [[".bild", "height"]] });
    vi.spyOn(HTMLElement.prototype, "offsetWidth", "get").mockReturnValue(320);
    document.body.innerHTML = '<div class="bild" style="--k-av: 16 / 9"></div>';
    await warte();
    expect(document.querySelector<HTMLElement>(".bild")?.style.height).toBe("180px");
  });

  it("folgt der Wahl des Themas", async () => {
    await lade();
    document.documentElement.setAttribute("data-thema", "dunkel");
    await warte();
    expect(document.documentElement).toHaveAttribute("data-kthema", "dunkel");
    document.documentElement.setAttribute("data-thema", "hell");
    await warte();
    expect(document.documentElement).toHaveAttribute("data-kthema", "hell");
  });
});
