/**
 * Was sich nicht zur Bauzeit übersetzen ließ, holt der Browser hier nach:
 * Größen nach dem Fenster (min, max, clamp), Seitenverhältnisse und :has().
 *
 * Die Liste dazu schreibt kompat/plugin.ts in die index.html.
 */
import { istFernseher } from "../huelle/fernseher";

interface Liste {
  masse: [name: string, formel: string][];
  behaelter: string[];
  behaeltermasse: [name: string, formel: string][];
  frei: string[];
  verhaeltnisse: [waehler: string, seite: "height" | "width"][];
  hat: [element: string, inhalt: string, attribut: string][];
}

const liste: Liste = (window as unknown as { __kompat?: Liste }).__kompat ?? {
  masse: [],
  behaelter: [],
  behaeltermasse: [],
  frei: [],
  verhaeltnisse: [],
  hat: [],
};
const wurzel = document.documentElement;

/* -------------------------------------------------------------------- Rechnen */

/** Nur Zahlen, Rechenzeichen und die drei Funktionen - sonst wird nichts
 *  ausgewertet. Die Formeln stammen aus dem eigenen Stylesheet. */
const ERLAUBT = /^(?:min|max|clamp|[\d.e+\-*/(),\s])*$/;

export function rechne(formel: string): number | null {
  const text = formel.replace(/calc\(/g, "(");
  if (!text.trim() || !ERLAUBT.test(text)) return null;
  try {
    // eslint-disable-next-line @typescript-eslint/no-implied-eval, @typescript-eslint/no-unsafe-call
    const wert: unknown = new Function(
      "min",
      "max",
      "clamp",
      `"use strict"; return (${text});`,
    )(Math.min, Math.max, (a: number, b: number, c: number) =>
      Math.max(a, Math.min(b, c)),
    );
    return typeof wert === "number" && Number.isFinite(wert) ? wert : null;
  } catch {
    return null;
  }
}

interface Mass {
  breite: number;
  hoehe: number;
  rem: number;
  /** Der Behälter, auf den sich cqw und cqh beziehen. */
  innen?: { breite: number; hoehe: number };
}

/** Längen in Pixel, Variablen eingesetzt. */
export function inPixel(
  formel: string,
  mass: Mass,
  variable: (name: string) => string,
): number | null {
  let text = formel;
  for (let i = 0; i < 10 && text.includes("var("); i++) {
    text = text.replace(/var\((--[\w-]+)\)/g, (_, n: string) => `(${variable(n)})`);
  }
  const einheit: Record<string, number> = {
    px: 1,
    rem: mass.rem,
    vw: mass.breite / 100,
    vh: mass.hoehe / 100,
    cqw: (mass.innen?.breite ?? mass.breite) / 100,
    cqi: (mass.innen?.breite ?? mass.breite) / 100,
    cqh: (mass.innen?.hoehe ?? mass.hoehe) / 100,
  };
  text = text.replace(
    /([\d.]+)(px|rem|vw|vh|cqw|cqi|cqh)\b/g,
    (_, z: string, e: string) => String(Number(z) * (einheit[e] ?? 1)),
  );
  return rechne(text);
}

/* ------------------------------------------------------------------- Anwenden */

function fensterMass(stil: CSSStyleDeclaration): Mass {
  return {
    breite: window.innerWidth,
    hoehe: window.innerHeight,
    rem: parseFloat(stil.fontSize),
  };
}

function setzeVariablen(ziel: HTMLElement, formeln: Liste["masse"], mass: Mass): void {
  const stil = getComputedStyle(ziel);
  for (const [name, formel] of formeln) {
    const px = inPixel(formel, mass, (n) => stil.getPropertyValue(n).trim());
    if (px === null) continue;
    const wert = `${Math.round(px * 100) / 100}px`;
    if (ziel.style.getPropertyValue(name) !== wert) ziel.style.setProperty(name, wert);
  }
}

function setzeMasse(): void {
  setzeVariablen(wurzel, liste.masse, fensterMass(getComputedStyle(wurzel)));
}

function setzeBehaelter(): void {
  if (liste.behaelter.length === 0) return;
  const mass = fensterMass(getComputedStyle(wurzel));
  document.querySelectorAll<HTMLElement>(liste.behaelter.join(", ")).forEach((el) => {
    const innen = { breite: el.clientWidth, hoehe: el.clientHeight };
    setzeVariablen(el, liste.behaeltermasse, { ...mass, innen });
  });
}

function setzeMarken(name: string, ziele: Set<Element>): void {
  document.querySelectorAll(`[${name}]`).forEach((el) => {
    if (!ziele.has(el)) el.removeAttribute(name);
  });
  ziele.forEach((el) => {
    if (!el.hasAttribute(name)) el.setAttribute(name, "");
  });
}

/**
 * Drei Dinge weiß `gap`, ein Außenabstand aber nicht: dass neben einem
 * Element bloßer Text steht (davor oder dahinter) und dass ein Element das
 * letzte im Fluss ist, obwohl danach noch etwas Schwebendes kommt.
 */
function markiereNachbarn(): void {
  const vorText = new Set<Element>();
  const nachText = new Set<Element>();
  const gang = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
  for (let n = gang.nextNode(); n; n = gang.nextNode()) {
    if (!n.nodeValue?.trim()) continue;
    // React zerlegt "Code {wert}" in mehrere Textknoten.
    let vor = n.previousSibling;
    while (vor instanceof Text) vor = vor.previousSibling;
    let nach = n.nextSibling;
    while (nach instanceof Text) nach = nach.nextSibling;
    if (vor instanceof Element) vorText.add(vor);
    if (nach instanceof Element) nachText.add(nach);
  }
  const letztes = new Set<Element>();
  const frei = ["[hidden]", ...liste.frei].join(", ");
  document.querySelectorAll(frei).forEach((el) => {
    let danach = el.nextElementSibling;
    while (danach?.matches(frei)) danach = danach.nextElementSibling;
    const davor = el.previousElementSibling;
    if (!danach && davor && !davor.matches(frei)) letztes.add(davor);
  });
  setzeMarken("data-vor-text", vorText);
  setzeMarken("data-nach-text", nachText);
  setzeMarken("data-letztes", letztes);
}

function setzeHat(): void {
  for (const [element, inhalt, attribut] of liste.hat) {
    const gesucht = inhalt.startsWith(">") ? `:scope ${inhalt}` : inhalt;
    document.querySelectorAll(element).forEach((el) => {
      const ja = el.querySelector(gesucht) !== null;
      if (ja !== el.hasAttribute(attribut)) el.toggleAttribute(attribut, ja);
    });
  }
}

function setzeVerhaeltnisse(): void {
  const faellig: [HTMLElement, "height" | "width", string][] = [];
  const gesehen = new Set<Element>();
  // Die letzte Regel gilt - also von hinten, und jedes Element einmal.
  for (let i = liste.verhaeltnisse.length - 1; i >= 0; i--) {
    const [waehler, seite] = liste.verhaeltnisse[i] ?? ["", "height"];
    document.querySelectorAll<HTMLElement>(waehler).forEach((el) => {
      if (gesehen.has(el)) return;
      gesehen.add(el);
      const wert = getComputedStyle(el).getPropertyValue("--k-av");
      const verhaeltnis = rechne(wert);
      if (!verhaeltnis) {
        faellig.push([el, seite, ""]);
        return;
      }
      const px =
        seite === "height" ? el.offsetWidth / verhaeltnis : el.offsetHeight * verhaeltnis;
      if (px > 0) faellig.push([el, seite, `${Math.round(px * 100) / 100}px`]);
    });
  }
  // Erst alles messen, dann schreiben - sonst rechnet der Browser je Element.
  for (const [el, seite, wert] of faellig) {
    if (el.style[seite] !== wert) el.style[seite] = wert;
  }
}

/** Ohne Wahl entscheidet das Gerät. Der Fernseher steht im Wohnzimmer. */
function setzeThema(): void {
  const wahl = wurzel.getAttribute("data-thema");
  const dunkel =
    wahl === "dunkel" ||
    (wahl !== "hell" &&
      (istFernseher() || window.matchMedia("(prefers-color-scheme: dark)").matches));
  const wert = dunkel ? "dunkel" : "hell";
  if (wurzel.getAttribute("data-kthema") !== wert)
    wurzel.setAttribute("data-kthema", wert);
}

if (!("toggleAttribute" in Element.prototype)) {
  (Element.prototype as Element).toggleAttribute = function (name, an) {
    const soll = an ?? !this.hasAttribute(name);
    if (soll) this.setAttribute(name, "");
    else this.removeAttribute(name);
    return soll;
  };
}

let geplant = false;
function plane(): void {
  if (geplant) return;
  geplant = true;
  requestAnimationFrame(() => {
    geplant = false;
    setzeHat();
    markiereNachbarn();
    setzeBehaelter();
    setzeVerhaeltnisse();
  });
}

function neuesFenster(): void {
  setzeMasse();
  plane();
}

setzeThema();
setzeMasse();
new MutationObserver(setzeThema).observe(wurzel, {
  attributes: true,
  attributeFilter: ["data-thema"],
});
// Die Grundschrift setzt der Fernsehmodus erst nach diesem Modul.
new MutationObserver(setzeMasse).observe(wurzel, {
  attributes: true,
  attributeFilter: ["data-geraet"],
});
new MutationObserver(plane).observe(document.body, {
  childList: true,
  subtree: true,
  attributes: true,
  attributeFilter: ["class", "disabled", "aria-invalid", "open", "hidden"],
});
window.addEventListener("resize", neuesFenster);
document.addEventListener("load", neuesFenster, true);
for (const art of ["change", "input", "focusin", "focusout"]) {
  document.addEventListener(art, plane);
}
