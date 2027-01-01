/**
 * CSS für alte Browser umschreiben - zur Bauzeit, nie im Quelltext.
 *
 * Der Fernseher im Wohnzimmer (Samsung, Tizen 5.0) bringt Chrome 63 mit, und
 * der bleibt es für immer. Ihm fehlen light-dark(), color-mix(), gap in
 * Flex-Layouts, min()/clamp(), aspect-ratio, :has() und einiges mehr. Statt
 * den Quelltext auf 2017 zurückzudrehen, übersetzt diese Datei das fertige
 * Stylesheet der Kompatibilitätsfassung. Die normale Fassung bleibt, wie sie ist.
 *
 * Was sich nicht vorab ausrechnen lässt (Fenstergröße, Seitenverhältnis,
 * :has()), landet in `Laufzeitliste`; src/kompat/layout.ts arbeitet sie ab.
 */
import { createHash } from "node:crypto";

import postcss, {
  type AtRule,
  type Container,
  type Declaration,
  type Rule,
} from "postcss";

import { schreibeBedingung } from "../src/kompat/bedingung";

export interface Laufzeitliste {
  /** Variable und Formel, die sich nach der Fenstergröße richtet. */
  masse: [name: string, formel: string][];
  /** Wähler mit `container-type` und die Formeln, die in ihnen gelten. */
  behaelter: string[];
  behaeltermasse: [name: string, formel: string][];
  /** Was außerhalb des Flusses liegt und darum keinen Abstand auslöst. */
  frei: string[];
  /** Wähler mit Seitenverhältnis (--k-av) und welche Seite folgt. */
  verhaeltnisse: [waehler: string, seite: "height" | "width"][];
  /** `:has()`: Element, gesuchter Inhalt, gesetztes Attribut. */
  hat: [element: string, inhalt: string, attribut: string][];
}

type Tabelle = Map<string, string>;

const GRUENDE = ["nocturne", "schiefer", "glut", "moos", "bernstein"];

/* ------------------------------------------------------------ Textwerkzeuge */

/** Ein Funktionsaufruf samt Klammern, ab `ab` gesucht. */
export function findeAufruf(
  text: string,
  name: RegExp,
  ab = 0,
): { von: number; bis: number; name: string; innen: string } | null {
  // Vor `min(` darf kein Buchstabe stehen, vor `:has(` steht immer einer.
  const davor = name.source.startsWith(":") ? "()" : "(^|[^\\w-])";
  const suche = new RegExp(`${davor}(${name.source})\\(`, "g");
  suche.lastIndex = ab;
  const treffer = suche.exec(text);
  if (!treffer) return null;
  const von = treffer.index + (treffer[1] ?? "").length;
  const auf = suche.lastIndex - 1;
  let tiefe = 0;
  for (let i = auf; i < text.length; i++) {
    if (text[i] === "(") tiefe++;
    else if (text[i] === ")" && --tiefe === 0) {
      return { von, bis: i + 1, name: treffer[2] ?? "", innen: text.slice(auf + 1, i) };
    }
  }
  return null;
}

function ersetzeAufrufe(
  text: string,
  name: RegExp,
  mit: (innen: string, name: string) => string,
): string {
  let ergebnis = text;
  let ab = 0;
  for (;;) {
    const a = findeAufruf(ergebnis, name, ab);
    if (!a) return ergebnis;
    const neu = mit(a.innen, a.name);
    ergebnis = ergebnis.slice(0, a.von) + neu + ergebnis.slice(a.bis);
    ab = a.von + neu.length;
  }
}

/** Trennt nur außerhalb von Klammern. */
export function teile(text: string, zeichen: "," | " "): string[] {
  const stuecke: string[] = [];
  let tiefe = 0;
  let stueck = "";
  for (const z of text) {
    if (z === "(" || z === "[") tiefe++;
    if (z === ")" || z === "]") tiefe--;
    const trennt = zeichen === " " ? /\s/.test(z) : z === zeichen;
    if (trennt && tiefe === 0) {
      if (stueck.trim()) stuecke.push(stueck.trim());
      stueck = "";
    } else stueck += z;
  }
  if (stueck.trim()) stuecke.push(stueck.trim());
  return stuecke;
}

const kennung = (text: string) =>
  createHash("sha1").update(text).digest("hex").slice(0, 8);

/* ------------------------------------------------------------------ Farben */

type Farbe = [r: number, g: number, b: number, a: number];

function liesFarbe(text: string): Farbe | null {
  const t = text.trim().toLowerCase();
  if (t === "transparent") return [0, 0, 0, 0];
  if (t === "white") return [255, 255, 255, 1];
  if (t === "black") return [0, 0, 0, 1];
  const hex = /^#([0-9a-f]{3,8})$/.exec(t)?.[1];
  if (hex) {
    const voll = hex.length <= 4 ? [...hex].map((z) => z + z).join("") : hex;
    const teil = (i: number) => parseInt(voll.slice(i, i + 2), 16);
    return [teil(0), teil(2), teil(4), voll.length === 8 ? teil(6) / 255 : 1];
  }
  const rgb = /^rgba?\(([^()]*)\)$/.exec(t)?.[1];
  if (rgb) {
    const z = rgb.split(/[\s,/]+/).filter(Boolean);
    const zahl = (s: string | undefined) =>
      s === undefined ? 1 : s.endsWith("%") ? parseFloat(s) / 100 : parseFloat(s);
    const f: Farbe = [Number(z[0]), Number(z[1]), Number(z[2]), zahl(z[3])];
    return f.some(Number.isNaN) ? null : f;
  }
  return null;
}

function schreibeFarbe([r, g, b, a]: Farbe): string {
  const ganz = [r, g, b].map((w) => Math.round(w)).join(", ");
  return a >= 1 ? `rgb(${ganz})` : `rgba(${ganz}, ${Number(a.toFixed(3))})`;
}

/** Eine Farbe ausrechnen - `null`, wenn etwas erst im Browser feststeht. */
export function rechneFarbe(
  ausdruck: string,
  werte: Tabelle,
  dunkel: boolean,
  tiefe = 0,
): Farbe | null {
  const t = ausdruck.trim();
  if (tiefe > 20) return null;
  const a = findeAufruf(t, /var|light-dark|color-mix/);
  if (!a || a.von !== 0 || a.bis !== t.length) return liesFarbe(t);
  const arg = teile(a.innen, ",");
  const weiter = (x: string | undefined) =>
    x === undefined ? null : rechneFarbe(x, werte, dunkel, tiefe + 1);
  if (a.name === "var") return weiter(werte.get(arg[0] ?? "") ?? arg[1]);
  if (a.name === "light-dark") return weiter(arg[dunkel ? 1 : 0]);

  const anteil = (s: string) => {
    const p = /\s([\d.]+)%$/.exec(s);
    return { farbe: p ? s.slice(0, p.index) : s, p: p ? Number(p[1]) / 100 : null };
  };
  const eins = anteil(arg[1] ?? "");
  const zwei = anteil(arg[2] ?? "");
  const f1 = weiter(eins.farbe);
  const f2 = weiter(zwei.farbe);
  if (!f1 || !f2) return null;
  const p = eins.p ?? (zwei.p === null ? 0.5 : 1 - zwei.p);
  const alpha = f1[3] * p + f2[3] * (1 - p);
  const kanal = (i: 0 | 1 | 2) =>
    alpha === 0 ? 0 : (f1[i] * f1[3] * p + f2[i] * f2[3] * (1 - p)) / alpha;
  return [kanal(0), kanal(1), kanal(2), alpha];
}

/** Gehört genau einmal ganz an den Anfang: Jedes Element beginnt bei null. */
export const NULLSTELLUNG =
  "*, *::before, *::after { --k-ao: 0px; --k-ar: 0px; --k-au: 0px; --k-al: 0px; --k-uh: 0px; }\n";

/** Die Token, wie sie an `:root` gelten - je Grundfarbe eine Tabelle. */
export function leseToken(css: string): Map<string, Tabelle> {
  const tabellen = new Map(GRUENDE.map((g) => [g, new Map<string, string>()]));
  postcss.parse(css).walkRules((regel) => {
    if (regel.parent?.type === "atrule") return;
    for (const [grund, tabelle] of tabellen) {
      const trifft = regel.selectors.some(
        (s) => s === ":root" || s.replace(/["']/g, "") === `[data-grund=${grund}]`,
      );
      if (!trifft) continue;
      regel.each((d) => {
        if (d.type === "decl" && d.prop.startsWith("--")) tabelle.set(d.prop, d.value);
      });
    }
  });
  return tabellen;
}

/* ------------------------------------------------------------------ Wähler */

function schreibeWaehler(waehler: string, liste: Laufzeitliste): string {
  let s = waehler
    .replace(/:focus-visible/g, ":focus")
    .replace(/:fullscreen/g, ":-webkit-full-screen");
  s = ersetzeAufrufe(s, /:where/, (innen) => innen);
  // `.feld:is(button)` heißt `button.feld`.
  s = s.replace(/([^\s>+~]*):is\((\w+)\)/g, "$2$1");
  s = ersetzeAufrufe(s, /:not/, (innen) =>
    teile(innen, ",")
      .map((x) => `:not(${x})`)
      .join(""),
  );
  const hat = findeAufruf(s, /:has/);
  if (hat) {
    const vor = s.slice(0, hat.von);
    const attribut = `data-hat-${kennung(vor + hat.innen)}`;
    liste.hat.push([vor, hat.innen.trim(), attribut]);
    s = `${vor}[${attribut}]${s.slice(hat.bis)}`;
  }
  return s;
}

/* ------------------------------------------------------------- Deklarationen */

const SEITEN = ["top", "right", "bottom", "left"] as const;

/** Logische Eigenschaften: hier wird von links nach rechts geschrieben. */
const LOGISCH: Record<string, string[]> = {
  "margin-inline": ["margin-left", "margin-right"],
  "margin-block": ["margin-top", "margin-bottom"],
  "padding-inline": ["padding-left", "padding-right"],
  "padding-block": ["padding-top", "padding-bottom"],
  "inset-inline": ["left", "right"],
  "inset-block": ["top", "bottom"],
};
const UMBENANNT: Record<string, string> = {
  "inline-size": "width",
  "block-size": "height",
  "max-inline-size": "max-width",
  "max-block-size": "max-height",
  "min-inline-size": "min-width",
  "min-block-size": "min-height",
  "inset-inline-start": "left",
  "inset-inline-end": "right",
  "inset-block-start": "top",
  "inset-block-end": "bottom",
  gap: "grid-gap",
  "row-gap": "grid-row-gap",
  "column-gap": "grid-column-gap",
  appearance: "-webkit-appearance",
  "border-end-start-radius": "border-bottom-left-radius",
  "border-end-end-radius": "border-bottom-right-radius",
  "border-start-start-radius": "border-top-left-radius",
  "border-start-end-radius": "border-top-right-radius",
};
for (const art of ["margin", "padding", "border"]) {
  UMBENANNT[`${art}-inline-start`] = `${art}-left`;
  UMBENANNT[`${art}-inline-end`] = `${art}-right`;
  UMBENANNT[`${art}-block-start`] = `${art}-top`;
  UMBENANNT[`${art}-block-end`] = `${art}-bottom`;
}
for (const art of ["width", "color", "style"]) {
  UMBENANNT[`border-inline-start-${art}`] = `border-left-${art}`;
  UMBENANNT[`border-inline-end-${art}`] = `border-right-${art}`;
}

const RECHNET = /min|max|clamp/;

/** Eine Größe wie `min(100%, 40rem)` auf Breite und Höchstbreite verteilen. */
function verteileMass(d: Declaration, liste: Laufzeitliste): void {
  const ganz = findeAufruf(d.value, /min/);
  if (!ganz || ganz.von !== 0 || ganz.bis !== d.value.length) return;
  const arg = teile(ganz.innen, ",");
  const anteilig = arg.find((a) => a.includes("%"));
  const fest = arg.filter((a) => a !== anteilig);
  if (!anteilig || fest.length === 0) return;
  const klammer = (s: string) =>
    /[\s*+/]/.test(s) && !/^(calc|var)\(/.test(s) ? `calc(${s})` : s;
  const grenze =
    fest.length === 1 ? klammer(fest[0] ?? "") : mass(`min(${fest.join(", ")})`, liste);
  if (d.prop === "width" || d.prop === "height") {
    d.cloneBefore({ prop: `max-${d.prop}`, value: grenze });
    d.value = klammer(anteilig);
  } else d.value = grenze;
}

const IM_BEHAELTER = /[\d.]+cq[whi]\b/;

function mass(formel: string, liste: Laufzeitliste): string {
  const masse = IM_BEHAELTER.test(formel) ? liste.behaeltermasse : liste.masse;
  const name = `--k-m${kennung(formel)}`;
  if (!masse.some(([n]) => n === name)) masse.push([name, formel]);
  return `var(${name})`;
}

function schreibeDeklaration(d: Declaration, liste: Laufzeitliste): void {
  d.prop = UMBENANNT[d.prop] ?? d.prop;

  // walkDecls() besucht Davorgesetztes nicht mehr - also gleich hier.
  const ersatz = (prop: string, value: string) => {
    const neu = d.cloneBefore({ prop, value });
    schreibeDeklaration(neu, liste);
  };

  if (d.prop === "inset") {
    const w = teile(d.value, " ");
    SEITEN.forEach((seite, i) => {
      ersatz(seite, w[i] ?? w[i - 2] ?? w[0] ?? "");
    });
    d.remove();
    return;
  }
  const paar = LOGISCH[d.prop];
  if (paar) {
    const w = teile(d.value, " ");
    paar.forEach((prop, i) => ersatz(prop, w[i] ?? w[0] ?? ""));
    d.remove();
    return;
  }
  if (d.prop === "aspect-ratio") {
    d.prop = "--k-av";
    return;
  }
  if (d.prop === "translate") {
    d.prop = "transform";
    d.value = `translate(${teile(d.value, " ").join(", ")})`;
  }
  if (d.prop === "mask-image") d.cloneBefore({ prop: "-webkit-mask-image" });
  if (d.prop === "overflow-wrap" && d.value === "anywhere") {
    // Das Wort darf brechen UND die Spalte schmaler werden lassen.
    d.value = "break-word";
    d.cloneBefore({ prop: "word-break", value: "break-word" });
  }
  if (/^overflow(-[xy])?$/.test(d.prop)) d.value = d.value.replace(/\bclip\b/g, "hidden");

  d.value = d.value
    .replace(/([\d.])[dsl]v([hw])\b/g, "$1v$2")
    // Chrome 63 kennt rgb() nur mit Kommas.
    .replace(/rgba?\(\s*[\d.]+ [^()]*\)/g, (f) => {
      const farbe = liesFarbe(f);
      return farbe ? schreibeFarbe(farbe) : f;
    });

  // minmax(min(100%, 18rem), 1fr): Auf dem Fernseher ist die Spalte nie enger.
  d.value = d.value.replace(/min\(100%,\s*([\d.]+rem)\)/g, (ganz, r: string) =>
    d.prop.startsWith("grid-template") ? r : ganz,
  );
  if (/^(max-|min-)?(width|height)$/.test(d.prop)) verteileMass(d, liste);
  for (let ab = 0; ;) {
    const a = findeAufruf(d.value, RECHNET, ab);
    if (!a) break;
    if (a.innen.includes("%")) {
      ab = a.bis;
      continue;
    }
    const neu = mass(`${a.name}(${a.innen})`, liste);
    d.value = d.value.slice(0, a.von) + neu + d.value.slice(a.bis);
    ab = a.von + neu.length;
  }
  d.value = d.value.replace(new RegExp(IM_BEHAELTER, "g"), (m) => mass(m, liste));
}

/* ------------------------------------------------------- Abstand in Flexbox */

/**
 * `gap` gibt es in Chrome 63 nur im Raster. In einer Flexbox bekommen die
 * Kinder stattdessen einen Außenabstand - und der muss sich zu ihrem eigenen
 * ADDIEREN, so wie gap es tut. Darum reist er in vier Variablen, die jedes
 * Element für sich auf null setzt (sonst erbten es die Enkel), und jede
 * margin-Angabe im Stylesheet rechnet sie hinzu.
 *
 * Umbrechende Zeilen geben ihren Kindern oben und unten je den halben
 * Abstand; der Behälter nimmt ihn mit `--k-uh` nach außen wieder weg.
 */
const ZUSATZ: Record<string, string> = {
  "margin-top": "--k-ao",
  "margin-right": "--k-ar",
  "margin-bottom": "--k-au",
  "margin-left": "--k-al",
};

function addiereZusatz(d: Declaration): void {
  const plus = (wert: string, seite: string) => {
    if (wert === "auto" || /^(inherit|initial|unset)$/.test(wert)) return wert;
    const quer = seite === "margin-left" || seite === "margin-right";
    const zusatz = `var(${ZUSATZ[seite] ?? ""})`;
    if (/^0[a-z]*$/.test(wert)) return quer ? zusatz : `calc(${zusatz} - var(--k-uh))`;
    return `calc(${wert} + ${zusatz}${quer ? "" : " - var(--k-uh)"})`;
  };
  if (d.prop === "margin") {
    const w = teile(d.value, " ");
    d.value = SEITEN.map((seite, i) =>
      plus(w[i] ?? w[i - 2] ?? w[0] ?? "0", `margin-${seite}`),
    ).join(" ");
  } else if (ZUSATZ[d.prop]) d.value = plus(d.value, d.prop);
}

interface Lage {
  display?: string;
  richtung?: string;
  umbruch?: string;
  zeile?: string;
  spalte?: string;
}

function liesLage(regel: Rule): Lage {
  const l: Lage = {};
  regel.each((d) => {
    if (d.type !== "decl") return;
    const w = teile(d.value, " ");
    if (d.prop === "display") l.display = d.value;
    if (d.prop === "flex-direction") l.richtung = d.value;
    if (d.prop === "flex-wrap") l.umbruch = d.value;
    if (d.prop === "flex-flow") {
      l.richtung = w.find((x) => /row|column/.test(x)) ?? "row";
      l.umbruch = w.find((x) => x.includes("wrap")) ?? "nowrap";
    }
    if (d.prop === "gap") {
      l.zeile = w[0] ?? "0";
      l.spalte = w[1] ?? w[0] ?? "0";
    }
    if (d.prop === "row-gap") l.zeile = d.value;
    if (d.prop === "column-gap") l.spalte = d.value;
  });
  return l;
}

/** Die Klasse, um die es in einem Wähler geht: `.a .b[data-x]` meint `.b`. */
const gemeint = (waehler: string) => /(\.[\w-]+)[^\s>+~]*$/.exec(waehler)?.[1] ?? waehler;

/** Jede Flexbox mit gap bekommt Regeln für ihre Kinder, auch dort, wo eine
 *  Media Query die Richtung wechselt oder ein Raster daraus macht. */
function setzeAbstaende(wurzel: postcss.Root): void {
  const grund = new Map<string, Lage>();
  const regeln: Rule[] = [];
  wurzel.walkRules((r) => {
    if (r.parent?.type === "atrule" && /keyframes/.test((r.parent as AtRule).name))
      return;
    regeln.push(r);
  });
  for (const r of regeln) {
    if (r.parent?.type === "atrule") continue;
    for (const s of r.selectors) {
      if (gemeint(s) === s) grund.set(s, { ...grund.get(s), ...liesLage(r) });
    }
  }
  for (const r of regeln) {
    const eigen = liesLage(r);
    if (Object.keys(eigen).length === 0) continue;
    for (const s of [...r.selectors].reverse()) {
      if (/::|^:root/.test(s)) continue;
      const basis = grund.get(gemeint(s)) ?? {};
      const l =
        gemeint(s) === s && r.parent?.type !== "atrule" ? basis : { ...basis, ...eigen };
      const warFlex = Boolean(basis.display?.includes("flex") && basis.zeile);
      const istFlex = Boolean(l.display?.includes("flex") && (l.zeile ?? l.spalte));
      if (!istFlex && !warFlex) continue;
      const neu: [string, [string, string][]][] = [];
      const quer = !l.richtung?.startsWith("column");
      const warQuer = !basis.richtung?.startsWith("column");
      const umbruch = istFlex && quer && l.umbruch === "wrap";
      const umbrach = warFlex && warQuer && basis.umbruch === "wrap";
      const ersetzt = l !== basis && warFlex;
      if (!istFlex && (l.display === "none" || !l.display?.includes("grid"))) continue;

      if (ersetzt && (!istFlex || warQuer !== quer)) {
        const alt = warQuer ? "margin-right" : "margin-bottom";
        neu.push([" > :not([data-letztes])", [[alt, "0"]]]);
      }
      if (ersetzt && umbrach && !umbruch) {
        neu.push(["", [["--k-uh", "0"]]]);
        neu.push([
          " > *",
          [
            ["margin-top", "0"],
            ["margin-bottom", "0"],
          ],
        ]);
      }
      if (istFlex) {
        // Der Abstand hängt HINTER dem Element: So bleibt er auch dann
        // stehen, wenn das nächste mit margin-left: auto davonrückt.
        const rueck = l.richtung?.endsWith("reverse");
        const abstand = (quer ? l.spalte : l.zeile) ?? "0";
        const hinten = quer ? "margin-right" : "margin-bottom";
        const vorn = quer ? "margin-left" : "margin-top";
        if (umbruch) {
          // Umbrechende Zeilen: je die Hälfte oben und unten, damit es auch
          // zwischen den Zeilen stimmt.
          const halb = !l.zeile || l.zeile === "0" ? "0" : `calc(${l.zeile} / 2)`;
          neu.push(["", [["--k-uh", halb]]]);
          neu.push([
            " > *",
            [
              ["margin-top", halb],
              ["margin-bottom", halb],
            ],
          ]);
        }
        neu.push([
          " > :not(:last-child):not([data-letztes])",
          [[rueck ? vorn : hinten, abstand]],
        ]);
        if (quer && !rueck) {
          neu.push([" > [data-vor-text]", [["margin-right", abstand]]]);
          neu.push([" > [data-nach-text]", [["margin-left", abstand]]]);
        }
      }
      for (const [anhang, werte] of neu.reverse()) {
        const kind = postcss.rule({ selector: s + anhang });
        for (const [seite, value] of werte) {
          kind.append({
            prop: ZUSATZ[seite] ?? seite,
            value: value === "0" ? "0px" : value,
          });
        }
        r.after(kind);
      }
    }
  }
}

/* ------------------------------------------------------------------ Ganzes */

function setzeFarben(wurzel: postcss.Root, tabellen: Map<string, Tabelle>): string[] {
  const ausdruecke = new Map<string, string>();
  const offen: string[] = [];
  const standard = tabellen.get("nocturne") ?? new Map<string, string>();

  wurzel.walkDecls((d) => {
    d.value = ersetzeAufrufe(d.value, /light-dark|color-mix/, (innen, name) => {
      const ausdruck = `${name}(${innen.replace(/\s+/g, " ").trim()})`;
      if (!rechneFarbe(ausdruck, standard, false)) {
        // Hängt an einer Variable des Elements. Dann lieber die satte Farbe
        // als gar keine.
        offen.push(ausdruck);
        return (teile(innen, ",")[name === "color-mix" ? 1 : 0] ?? "").replace(
          /\s[\d.]+%$/,
          "",
        );
      }
      const v = `--k-f${kennung(ausdruck)}`;
      ausdruecke.set(v, ausdruck);
      return `var(${v})`;
    });
  });

  const bloecke: [waehler: string, grund: string, dunkel: boolean][] = [];
  for (const grund of GRUENDE) {
    const a = `[data-grund="${grund}"]`;
    const hier = grund === "nocturne";
    bloecke.push([hier ? `:root, ${a}` : a, grund, false]);
    const d = ':root[data-kthema="dunkel"]';
    bloecke.push([hier ? `${d}, ${d} ${a}` : `${d}${a}, ${d} ${a}`, grund, true]);
  }
  const fertig = bloecke.map(([waehler, grund, dunkel]) => {
    const regel = postcss.rule({ selector: waehler });
    for (const [v, ausdruck] of ausdruecke) {
      const wert = (g: string) => {
        const f = rechneFarbe(ausdruck, tabellen.get(g) ?? standard, dunkel);
        return f ? schreibeFarbe(f) : "transparent";
      };
      const eigen = wert(grund);
      if (grund !== "nocturne" && eigen === wert("nocturne")) continue;
      regel.append({ prop: v, value: eigen });
    }
    return regel;
  });
  if (ausdruecke.size > 0) wurzel.prepend(...fertig.filter((r) => r.nodes.length > 0));
  return offen;
}

export const leereListe = (): Laufzeitliste => ({
  masse: [],
  behaelter: [],
  behaeltermasse: [],
  frei: [],
  verhaeltnisse: [],
  hat: [],
});

/**
 * Ein Stylesheet umschreiben. `tabellen` kommt aus `leseToken()`, `liste`
 * sammelt über alle Dateien, was der Browser selbst nachholen muss. Zurück
 * kommen auch die Farben, die sich nicht vorab ausrechnen ließen.
 */
export function schreibeUm(
  css: string,
  tabellen: Map<string, Tabelle>,
  liste: Laufzeitliste,
): { css: string; offen: string[] } {
  const wurzel = postcss.parse(css);

  wurzel.walkAtRules((a) => {
    if (a.name === "container") {
      // Der Behälter ist auf dem Fernseher ungefähr so breit wie das Bild.
      a.name = "media";
      a.params = a.params.replace(/^[\w-]+\s+(?=\()/, "");
    }
    if (a.name === "media") a.params = schreibeBedingung(a.params);
  });

  // Glas braucht die Unschärfe dahinter. Ohne sie liefe der Inhalt lesbar
  // unter der Leiste durch - also fast deckend.
  const deckend = (d: Declaration) => {
    d.value = d.value.replace(/\d+%(?=,\s*transparent)/, "96%");
  };
  wurzel.walkDecls("--farbe-glas", deckend);
  wurzel.walkDecls("backdrop-filter", (d) => {
    d.parent?.each((n) => {
      if (n.type === "decl" && /^background/.test(n.prop)) deckend(n);
    });
    d.remove();
  });

  setzeAbstaende(wurzel);

  // Ein Knopf kann dort kein Raster sein, sein Zeichen klebte links.
  wurzel.walkRules((r) => {
    const sagt = (prop: string, wert: RegExp) =>
      r.some((d) => d.type === "decl" && d.prop === prop && wert.test(d.value));
    if (!sagt("display", /grid/) || !sagt("place-items", /^center$/)) return;
    // Und eine Zeile streckt sich dort nicht auf min-height.
    if (sagt("min-height", /[1-9]/)) r.append({ prop: "align-content", value: "center" });
    const knoepfe = r.selectors
      .filter((s) => /(^|[\s>+~])\.[^\s>+~:]+$/.test(s))
      .map(
        (s) => `${s.replace(/(^|[\s>+~])(\.[^\s>+~]+)$/, "$1button$2")} > svg:only-child`,
      );
    if (knoepfe.length === 0) return;
    r.after(
      postcss
        .rule({ selector: knoepfe.join(", ") })
        .append(
          { prop: "margin-left", value: "auto" },
          { prop: "margin-right", value: "auto" },
        ),
    );
  });

  const leicht: Rule[] = [];
  wurzel.walkRules((r) => {
    if (r.parent?.type === "atrule" && /keyframes/.test((r.parent as AtRule).name))
      return;
    // :where() wiegt nichts - ohne es muss die Regel vor allen anderen stehen.
    if (r.selector.includes(":where(")) leicht.push(r);
    r.selectors = r.selectors.map((s) => schreibeWaehler(s, liste));
  });

  wurzel.walkDecls((d) => {
    if (/^container(-type)?$/.test(d.prop)) {
      liste.behaelter.push(...(d.parent as Rule).selectors);
    }
    if (d.prop === "position" && /absolute|fixed/.test(d.value)) {
      const s = (d.parent as Rule).selectors;
      liste.frei.push(...s.filter((x) => !x.includes(":")));
    }
    if (/^container|^text-wrap$/.test(d.prop)) {
      d.remove();
      return;
    }
    const regel = d.parent as Container;
    if (d.prop === "aspect-ratio" && regel.type === "rule") {
      const hat = (p: RegExp) => regel.some((x) => x.type === "decl" && p.test(x.prop));
      const folgt = hat(/^(height|block-size)$/) && !hat(/^(width|inline-size)$/);
      for (const s of (regel as unknown as Rule).selectors) {
        if (!s.includes("::")) liste.verhaeltnisse.push([s, folgt ? "width" : "height"]);
      }
    }
    schreibeDeklaration(d, liste);
  });

  wurzel.prepend(...leicht.map((r) => r.remove()));
  wurzel.walkDecls(/^margin/, (d) => {
    const ort = d.parent?.parent;
    if (ort?.type === "atrule" && /keyframes/.test((ort as AtRule).name)) return;
    addiereZusatz(d);
  });
  const offen = setzeFarben(wurzel, tabellen);
  return { css: wurzel.toString(), offen };
}
