/**
 * Probebühne fürs Quiz: ein ganzer Abend mit vier Bildschirmen auf einem.
 *
 *   npm run probe:quiz                         # gegen make dev (localhost:5173)
 *   npm run probe:quiz -- --url http://127.0.0.1:5473 --schritt
 *
 * Vier echte Browserfenster, im Raster über den Bildschirm verteilt: Leitung,
 * Anzeigetafel und zwei Handys. Jedes Fenster hat seine eigenen Cookies - so
 * sind Anna und Ben wirklich zwei Spieler, nicht derselbe in zwei Tabs. Dazu
 * spielen einige Bots ohne Fenster mit, damit Rangliste, Verteilung und Teams
 * nach einem echten Abend aussehen.
 *
 * Das Drehbuch führt durch alles, was ein Abend bietet: Beitritt, Joker,
 * jede Art Frage, Buzzer, Reaktionen, Auflösung, Ende mit Bilanz. Nach jedem
 * Schritt landet ein Bild jedes Bildschirms im Bildprotokoll
 * (`probe-ergebnis/<zeit>/index.html`) - dort lässt sich in Ruhe suchen, was
 * schief aussieht, auch wenn man beim Lauf nicht hingesehen hat.
 *
 * Gespielt wird **ohne Konto**: Die Runde entsteht aus einem eigenen Quiz,
 * die Leitung hängt am Moderator-Cookie. Das geht gegen jede Umgebung ohne
 * Vorbereitung und fasst keine Konten an. Am Ende wird die Runde gelöscht
 * (außer mit `--behalten`).
 *
 * Optionen:
 *   --url <adresse>    Oberfläche (Voreinstellung http://localhost:5173)
 *   --tempo <ms>       Pause zwischen den Schritten (Voreinstellung 1200)
 *   --schritt          nach jedem Schritt auf Enter warten
 *   --teams            in zwei Teams spielen
 *   --bots <n>         Mitspieler ohne Fenster (Voreinstellung 4)
 *   --ohne-fenster     unsichtbar - nur das Bildprotokoll
 *   --behalten         die Runde am Ende nicht löschen
 */

import {
  chromium,
  request,
  type APIRequestContext,
  type Browser,
  type BrowserContext,
  type Locator,
  type Page,
} from "@playwright/test";
import { mkdirSync, writeFileSync } from "node:fs";
import { join } from "node:path";
import { createInterface } from "node:readline/promises";
import { crc32 } from "node:zlib";

// ================================================================ Optionen

function option(name: string): string | undefined {
  const i = process.argv.indexOf(`--${name}`);
  return i >= 0 ? process.argv[i + 1] : undefined;
}
function schalter(name: string): boolean {
  return process.argv.includes(`--${name}`);
}

const URL_BASIS = (
  option("url") ??
  process.env["PROBE_URL"] ??
  "http://localhost:5173"
).replace(/\/$/, "");
const API = `${URL_BASIS}/api/quiz`;
const TEMPO = Number(option("tempo") ?? 1200);
const SCHRITTWEISE = schalter("schritt");
const OHNE_FENSTER = schalter("ohne-fenster");
const TEAMS = schalter("teams");
const BEHALTEN = schalter("behalten");
const BOTS = Math.max(0, Math.min(10, Number(option("bots") ?? 4)));
const BOTNAMEN = [
  "Clara",
  "Deniz",
  "Eva",
  "Finn",
  "Greta",
  "Hamid",
  "Ida",
  "Jonas",
  "Kim",
  "Lea",
];

// ================================================================ Katalog

type Frage = {
  text: string;
  kategorie: string;
  punkte: number;
  zeitlimit?: number;
  daten: Record<string, unknown>;
  medien?: Record<string, string>;
};

/** Was ein Bot antwortet, wenn er es weiß - und wenn nicht. */
type Wissen = (
  frage: OeffentlicheFrage,
  richtig: boolean,
) => Record<string, unknown> | null;

type OeffentlicheFrage = {
  nummer: number;
  typ: string;
  text: string | null;
  optionen: string[];
  bildoptionen: string[];
  elemente: { kennung: string; text: string }[];
  links: string[];
  rechts: { kennung: string; text: string }[];
};

const KATALOG: { frage: Frage; wissen: Wissen }[] = [
  {
    frage: {
      text: "Wie heißt die Hauptstadt von Frankreich?",
      kategorie: "Erdkunde",
      punkte: 2,
      daten: { typ: "freitext", loesungen: ["Paris"] },
    },
    wissen: (_, r) => ({ text: r ? "Paris" : "Lyon" }),
  },
  {
    frage: {
      text: "Welche Stadt liegt am Tiber?",
      kategorie: "Erdkunde",
      punkte: 1,
      daten: {
        typ: "auswahl",
        optionen: [
          { text: "Mailand" },
          { text: "Rom", richtig: true },
          { text: "Neapel" },
          { text: "Turin" },
        ],
      },
    },
    wissen: (_, r) => ({ auswahl: [r ? 1 : zufall([0, 2, 3])] }),
  },
  {
    frage: {
      text: "Ordne die Hauptstädte ihren Ländern zu",
      kategorie: "Erdkunde",
      punkte: 3,
      daten: {
        typ: "zuordnen",
        paare: [
          { links: "Spanien", rechts: "Madrid" },
          { links: "Portugal", rechts: "Lissabon" },
          { links: "Österreich", rechts: "Wien" },
        ],
      },
    },
    wissen: (f, r) => {
      const ziel = ["Madrid", "Lissabon", "Wien"];
      const rechts = r ? ziel : [...ziel].reverse();
      return {
        zuordnung: Object.fromEntries(
          f.links.map((_, i) => [
            String(i),
            f.rechts.find((x) => x.text === rechts[i])!.kennung,
          ]),
        ),
      };
    },
  },
  {
    frage: {
      text: "Wie viele Beine hat eine Spinne?",
      kategorie: "Natur",
      punkte: 1,
      daten: { typ: "zahl", loesung: 8, einheit: "Beine" },
    },
    wissen: (_, r) => ({ zahl: r ? 8 : zufall([6, 10]) }),
  },
  {
    frage: {
      text: "Wie schwer wird ein Blauwal (in Tonnen)?",
      kategorie: "Natur",
      punkte: 3,
      daten: {
        typ: "schaetzung",
        minimum: 0,
        maximum: 300,
        schritt: 5,
        loesung: 150,
        einheit: "t",
      },
    },
    wissen: (_, r) => ({ zahl: r ? 150 + zufall([-10, 0, 10]) : zufall([40, 260]) }),
  },
  {
    frage: {
      text: "Sortiere vom kleinsten zum größten Tier",
      kategorie: "Natur",
      punkte: 2,
      daten: { typ: "sortieren", elemente: ["Ameise", "Maus", "Hund", "Elefant"] },
    },
    wissen: (f, r) => {
      const ordnung = ["Ameise", "Maus", "Hund", "Elefant"];
      const reihe = r ? ordnung : [ordnung[1]!, ordnung[0]!, ordnung[3]!, ordnung[2]!];
      return {
        reihenfolge: reihe.map((t) => f.elemente.find((e) => e.text === t)!.kennung),
      };
    },
  },
  {
    frage: {
      text: "Wer malte die Mona Lisa?",
      kategorie: "Kunst",
      punkte: 3,
      daten: { typ: "buzzer", loesung: "Leonardo da Vinci" },
    },
    wissen: () => null,
  },
  {
    frage: {
      text: "Welches Bild ist blau?",
      kategorie: "Kunst",
      punkte: 2,
      daten: {
        typ: "bildauswahl",
        optionen: [{ text: "Rot" }, { text: "Blau", richtig: true }, { text: "Gelb" }],
      },
      medien: { "option-0": "#d94b4b", "option-1": "#3d6fd9", "option-2": "#e6c43c" },
    },
    wissen: (_, r) => ({ auswahl: [r ? 1 : zufall([0, 2])] }),
  },
  {
    frage: {
      text: "Tippe auf den hellen Punkt",
      kategorie: "Kunst",
      punkte: 2,
      daten: { typ: "hotspot", ziele: [{ x: 70, y: 35, radius: 10 }] },
      medien: { bild: "punkt" },
    },
    wissen: (_, r) => (r ? { x: 71, y: 36 } : { x: 20, y: 80 }),
  },
  {
    frage: {
      text: "Welche Farbe hat dieses Bild?",
      kategorie: "Kunst",
      punkte: 1,
      zeitlimit: 20,
      daten: { typ: "bild", loesungen: ["Grün"] },
      medien: { bild: "#3fa36b" },
    },
    wissen: (_, r) => ({ text: r ? "Grün" : "Türkis" }),
  },
];

function zufall<T>(liste: T[]): T {
  return liste[Math.floor(Math.random() * liste.length)]!;
}

// ================================================================ ZIP

/** Ein ZIP ohne Kompression - mehr braucht das Paketformat nicht. */
function zip(dateien: { name: string; inhalt: Buffer }[]): Buffer {
  const teile: Buffer[] = [];
  const verzeichnis: Buffer[] = [];
  let versatz = 0;
  for (const { name, inhalt } of dateien) {
    const n = Buffer.from(name, "utf8");
    const pruef = crc32(inhalt);
    const kopf = Buffer.alloc(30);
    kopf.writeUInt32LE(0x04034b50, 0);
    kopf.writeUInt16LE(20, 4);
    kopf.writeUInt16LE(0x0800, 6); // Namen in UTF-8
    kopf.writeUInt32LE(pruef, 14);
    kopf.writeUInt32LE(inhalt.length, 18);
    kopf.writeUInt32LE(inhalt.length, 22);
    kopf.writeUInt16LE(n.length, 26);
    teile.push(kopf, n, inhalt);
    const eintrag = Buffer.alloc(46);
    eintrag.writeUInt32LE(0x02014b50, 0);
    eintrag.writeUInt16LE(20, 4);
    eintrag.writeUInt16LE(20, 6);
    eintrag.writeUInt16LE(0x0800, 8);
    eintrag.writeUInt32LE(pruef, 16);
    eintrag.writeUInt32LE(inhalt.length, 20);
    eintrag.writeUInt32LE(inhalt.length, 24);
    eintrag.writeUInt16LE(n.length, 28);
    eintrag.writeUInt32LE(versatz, 42);
    verzeichnis.push(eintrag, n);
    versatz += 30 + n.length + inhalt.length;
  }
  const v = Buffer.concat(verzeichnis);
  const ende = Buffer.alloc(22);
  ende.writeUInt32LE(0x06054b50, 0);
  ende.writeUInt16LE(dateien.length, 8);
  ende.writeUInt16LE(dateien.length, 10);
  ende.writeUInt32LE(v.length, 12);
  ende.writeUInt32LE(versatz, 16);
  return Buffer.concat([...teile, v, ende]);
}

/** Bilder malt ein Browser - so braucht die Probe keine Bilddateien. */
async function bild(seite: Page, art: string): Promise<Buffer> {
  const daten = await seite.evaluate((art) => {
    const leinwand = document.createElement("canvas");
    leinwand.width = 480;
    leinwand.height = 320;
    const g = leinwand.getContext("2d")!;
    if (art === "punkt") {
      g.fillStyle = "#1d2433";
      g.fillRect(0, 0, 480, 320);
      g.fillStyle = "#f4f1e8";
      g.beginPath();
      g.arc(480 * 0.7, 320 * 0.35, 22, 0, Math.PI * 2);
      g.fill();
    } else {
      g.fillStyle = art;
      g.fillRect(0, 0, 480, 320);
    }
    return leinwand.toDataURL("image/png").split(",")[1]!;
  }, art);
  return Buffer.from(daten, "base64");
}

async function paket(seite: Page): Promise<Buffer> {
  const dateien: { name: string; inhalt: Buffer }[] = [];
  const fragen = [];
  for (const [i, { frage }] of KATALOG.entries()) {
    const verweise: Record<string, string> = {};
    for (const [schluessel, art] of Object.entries(frage.medien ?? {})) {
      const name = `medien/${i + 1}-${schluessel}.png`;
      dateien.push({ name, inhalt: await bild(seite, art) });
      verweise[schluessel] = name;
    }
    const { medien: _, ...rest } = frage;
    fragen.push(Object.keys(verweise).length ? { ...rest, medien: verweise } : rest);
  }
  const katalog = {
    format: "homepi-quiz",
    version: 1,
    titel: "Probeabend",
    beschreibung: "Von der Probebühne angelegt",
    fragen,
  };
  dateien.push({
    name: "katalog.json",
    inhalt: Buffer.from(JSON.stringify(katalog), "utf8"),
  });
  return zip(dateien);
}

// ================================================================ Bildschirme

type Anzeige = {
  name: string;
  breite: number;
  hoehe: number;
  handy: boolean;
};

const ANZEIGEN: Anzeige[] = [
  { name: "Leitung", breite: 1440, hoehe: 900, handy: false },
  { name: "Tafel", breite: 1280, hoehe: 720, handy: false },
  { name: "Handy Anna", breite: 390, hoehe: 844, handy: true },
  { name: "Handy Ben", breite: 390, hoehe: 844, handy: true },
];

const HANDY_KENNUNG =
  "Mozilla/5.0 (Linux; Android 14; Pixel 8) AppleWebKit/537.36 (KHTML, like Gecko) " +
  "Chrome/126.0.0.0 Mobile Safari/537.36";

type Fenster = {
  anzeige: Anzeige;
  browser: Browser;
  kontext: BrowserContext;
  seite: Page;
};

/** Wie groß der Bildschirm ist - fragt ein kurz geöffnetes Fenster. */
async function bildschirm(): Promise<{ breite: number; hoehe: number }> {
  const b = await chromium.launch({
    headless: false,
    args: ["--window-position=-2000,-2000"],
  });
  const s = await (await b.newContext({ viewport: null })).newPage();
  const masse = await s.evaluate(() => ({
    breite: screen.availWidth,
    hoehe: screen.availHeight,
  }));
  await b.close();
  return masse;
}

/**
 * Ein Fenster je Anzeige, im 2×2-Raster. Die Seite rendert in ihrer echten
 * Größe (Leitung 1440 breit, Handy 390) und wird nur fürs Auge verkleinert
 * - wie die Gerätevorschau der Entwicklerwerkzeuge. Media Queries sehen
 * also das echte Gerät, nicht das kleine Fenster.
 */
async function oeffnen(): Promise<Fenster[]> {
  const raster = OHNE_FENSTER ? null : await bildschirm();
  const fenster: Fenster[] = [];
  for (const [i, anzeige] of ANZEIGEN.entries()) {
    const zelleB = raster ? Math.floor(raster.breite / 2) : 0;
    const zelleH = raster ? Math.floor(raster.hoehe / 2) : 0;
    const x = raster ? (i % 2) * zelleB : 0;
    const y = raster ? Math.floor(i / 2) * zelleH : 0;
    const browser = await chromium.launch({
      headless: OHNE_FENSTER,
      args: raster
        ? [`--window-position=${x},${y}`, `--window-size=${zelleB},${zelleH}`]
        : [],
    });
    const kontext = await browser.newContext({
      viewport: raster ? null : { width: anzeige.breite, height: anzeige.hoehe },
      locale: "de-DE",
      ...(anzeige.handy ? { userAgent: HANDY_KENNUNG, hasTouch: !raster } : {}),
    });
    // Der Fenstertitel sagt, welcher Bildschirm das ist - ohne ins Bild zu malen.
    await kontext.addInitScript((name) => {
      const setzen = () => {
        if (!document.title.startsWith(name))
          document.title = `${name} · ${document.title}`;
      };
      setInterval(setzen, 400);
    }, anzeige.name);
    const seite = await kontext.newPage();
    if (raster) {
      const cdp = await kontext.newCDPSession(seite);
      // Rand und Titelleiste des Fensters gehen von der Zelle ab.
      const massstab = Math.min(
        (zelleB - 20) / anzeige.breite,
        (zelleH - 95) / anzeige.hoehe,
        1,
      );
      await cdp.send("Emulation.setDeviceMetricsOverride", {
        width: anzeige.breite,
        height: anzeige.hoehe,
        deviceScaleFactor: 1,
        mobile: anzeige.handy,
        scale: massstab,
      });
      if (anzeige.handy)
        await cdp.send("Emulation.setTouchEmulationEnabled", {
          enabled: true,
          maxTouchPoints: 5,
        });
    }
    fenster.push({ anzeige, browser, kontext, seite });
  }
  return fenster;
}

// ================================================================ Bildprotokoll

const STEMPEL = new Date().toISOString().replace(/[:.]/g, "-").slice(0, 19);
const ORDNER = join(process.cwd(), "probe-ergebnis", STEMPEL);
const protokoll: { titel: string; bilder: string[]; notiz: string }[] = [];

function html(text: string): string {
  return text.replace(/[&<>"]/g, (z) => `&#${z.charCodeAt(0)};`);
}

function protokollSchreiben(): void {
  const zeilen = protokoll
    .map(
      (s, i) => `
    <section>
      <h2><span>${String(i + 1).padStart(2, "0")}</span> ${html(s.titel)}</h2>
      ${s.notiz ? `<p>${html(s.notiz)}</p>` : ""}
      <div class="reihe">${s.bilder
        .map(
          (b, j) =>
            `<figure><a href="${b}" target="_blank"><img src="${b}" loading="lazy" alt=""></a><figcaption>${html(ANZEIGEN[j]!.name)}</figcaption></figure>`,
        )
        .join("")}</div>
    </section>`,
    )
    .join("");
  writeFileSync(
    join(ORDNER, "index.html"),
    `<!doctype html><html lang="de"><meta charset="utf-8"><title>Probeabend ${STEMPEL}</title>
<style>
  :root { color-scheme: dark; font-family: system-ui, sans-serif; background: #12141b; color: #e9e9ed; }
  body { margin: 0 auto; padding: 24px; max-width: 1800px; }
  h1 { font-weight: 600; margin: 0 0 24px; }
  section { margin-bottom: 32px; }
  h2 { font-size: 16px; font-weight: 600; margin: 0 0 8px; }
  h2 span { color: #9184d9; font-variant-numeric: tabular-nums; margin-right: 8px; }
  p { margin: 0 0 8px; color: #abafc0; font-size: 14px; }
  .reihe { display: grid; grid-template-columns: 1.6fr 1.4fr 0.5fr 0.5fr; gap: 12px; align-items: start; }
  figure { margin: 0; }
  img { width: 100%; border: 1px solid #2b2f3c; border-radius: 6px; display: block; }
  figcaption { font-size: 12px; color: #8d92a5; margin-top: 4px; }
</style>
<h1>Probeabend · ${html(STEMPEL)}</h1>${zeilen}</html>`,
  );
}

// ================================================================ Ablauf

let fenster: Fenster[] = [];
let eingabe: ReturnType<typeof createInterface> | null = null;

async function schritt(titel: string, tun: () => Promise<string | void>): Promise<void> {
  const nummer = String(protokoll.length + 1).padStart(2, "0");
  process.stdout.write(`${nummer} ${titel} … `);
  const notiz = (await tun()) ?? "";
  console.log(notiz ? `ok (${notiz})` : "ok");
  await warte(TEMPO);
  const bilder: string[] = [];
  for (const [j, f] of fenster.entries()) {
    const name = `${nummer}-${j + 1}.png`;
    try {
      await f.seite.screenshot({ path: join(ORDNER, name) });
    } catch {
      /* ein gerade navigierendes Fenster - dann eben ohne Bild */
    }
    bilder.push(name);
  }
  protokoll.push({ titel, bilder, notiz });
  protokollSchreiben();
  if (SCHRITTWEISE && eingabe) await eingabe.question("   Weiter mit Enter … ");
}

function warte(ms: number): Promise<void> {
  return new Promise((fertig) => setTimeout(fertig, ms));
}

async function json<T>(
  antwort: Awaited<ReturnType<APIRequestContext["get"]>>,
): Promise<T> {
  if (!antwort.ok())
    throw new Error(`${antwort.url()}: ${antwort.status()} ${await antwort.text()}`);
  return (await antwort.json()) as T;
}

type Steuerung = {
  phase: string;
  runde: { status: string };
  fragen: { id: string }[];
  buzzer: { spieler: string; urteil: string }[];
  spieler: { id: string; name: string }[];
  teams: { id: string; name: string }[];
};

async function main(): Promise<void> {
  mkdirSync(ORDNER, { recursive: true });
  // Ohne Terminal (etwa im Hintergrund gestartet) wartet niemand auf Enter.
  if (SCHRITTWEISE && process.stdin.isTTY)
    eingabe = createInterface({ input: process.stdin, output: process.stdout });
  console.log(`Probebühne gegen ${URL_BASIS}`);
  console.log(`Bildprotokoll: ${join(ORDNER, "index.html")}\n`);

  fenster = await oeffnen();
  const [leitungF, tafelF, annaF, benF] = fenster as [Fenster, Fenster, Fenster, Fenster];
  const leitung = leitungF.seite;
  const lr = leitung.request;

  let rid = "";
  let code = "";

  const steuerung = async () => json<Steuerung>(await lr.get(`${API}/leitung/${rid}`));
  const leiten = async (pfad: string, daten?: unknown) => {
    const a = await lr.post(
      `${API}/leitung/${rid}/${pfad}`,
      daten ? { data: daten } : {},
    );
    if (!a.ok()) throw new Error(`${pfad}: ${a.status()} ${await a.text()}`);
  };

  // ------------------------------------------------------------ Aufbau
  await schritt("Runde aus eigenem Quiz anlegen", async () => {
    await leitung.goto(`${URL_BASIS}/modul/quiz/leiten`);
    const roh = await paket(leitung);
    const gestartet = await json<{ runde: { id: string; code: string } }>(
      await lr.post(`${API}/starten/eigenes`, {
        data: roh,
        headers: { "Content-Type": "application/zip" },
      }),
    );
    rid = gestartet.runde.id;
    code = gestartet.runde.code;
    await leitung.goto(`${URL_BASIS}/modul/quiz/leiten?runde=${rid}`);
    await leitung.getByText(code).first().waitFor();
    return `Code ${code}`;
  });

  await schritt("Anzeigetafel öffnen", async () => {
    await tafelF.seite.goto(`${URL_BASIS}/modul/quiz/tafel?code=${code}`);
    await tafelF.seite.getByText(code).first().waitFor();
  });

  if (TEAMS) {
    await schritt("Zwei Teams anlegen", async () => {
      await leiten("teams", { name: "Eulen" });
      await leiten("teams", { name: "Füchse" });
    });
  }

  const teamWahl = async (seite: Page, index: number) => {
    if (!TEAMS) return;
    const s = await steuerung();
    await tippen(
      seite.getByRole("radio", { name: new RegExp(s.teams[index % 2]!.name) }),
    );
  };

  await schritt("Anna und Ben treten am Handy bei", async () => {
    for (const [i, [f, name]] of (
      [
        [annaF, "Anna"],
        [benF, "Ben"],
      ] as const
    ).entries()) {
      await f.seite.goto(`${URL_BASIS}/modul/quiz/spielen?code=${code}`);
      await f.seite.getByLabel("Dein Name").fill(name);
      await teamWahl(f.seite, i);
      await tippen(f.seite.getByRole("button", { name: "Mitspielen" }));
      await f.seite
        .getByText(new RegExp(`${name} .*Punkt`))
        .first()
        .waitFor();
    }
  });

  const bots: { name: string; api: APIRequestContext }[] = [];
  await schritt(`${BOTS} weitere Mitspieler ohne Fenster`, async () => {
    const s = await steuerung();
    for (let i = 0; i < BOTS; i++) {
      const name = BOTNAMEN[i]!;
      const api = await request.newContext({ baseURL: `${API}/` });
      const team = TEAMS ? s.teams[(i + 2) % 2]!.id : undefined;
      await json(
        await api.post(`runden/${code}/beitreten`, { data: { name, team_id: team } }),
      );
      bots.push({ name, api });
    }
    return bots.map((b) => b.name).join(", ");
  });

  await schritt("Joker für die Runde wählen", async () => {
    await tippen(leitung.getByRole("button", { name: "Joker der Runde" }));
    const dialog = leitung.getByRole("dialog", { name: "Joker der Runde" });
    await tippen(dialog.getByRole("button", { name: "Keine" }));
    for (const name of [
      /^50:50/,
      /^Doppelte Punkte/,
      /^Punkteklau/,
      /^Schild/,
      /^Mehr Zeit/,
    ]) {
      await tippen(dialog.getByRole("checkbox", { name }));
    }
    // Doppelte Punkte gibt es nur zu verdienen - am Ende eines Blocks.
    await dialog
      .getByRole("combobox", { name: "Doppelte Punkte: wie verteilen" })
      .selectOption("verdienen");
    await tippen(dialog.getByRole("button", { name: "Übernehmen" }));
    await dialog.waitFor({ state: "hidden" });
  });

  // ------------------------------------------------------------ Fragen
  const ids = (await steuerung()).fragen.map((f) => f.id);
  const spielerSeiten: [string, Page][] = [
    ["Anna", annaF.seite],
    ["Ben", benF.seite],
  ];

  for (const [i, { wissen }] of KATALOG.entries()) {
    const nr = i + 1;
    await leiten("frage", { frage_id: ids[i] });
    await schritt(`Frage ${nr}: gewählt, noch verdeckt`, () => Promise.resolve());

    await schritt(`Frage ${nr}: zeigen`, async () => {
      await hauptknopf(leitung);
      await annaF.seite
        .getByRole("heading")
        .filter({ hasText: /\?|ordne|sortiere|tippe/i })
        .first()
        .waitFor();
    });

    const frage = (
      await json<{ frage: OeffentlicheFrage }>(
        await annaF.seite.request.get(`${API}/runden/${code}`),
      )
    ).frage;

    if (frage.typ === "buzzer") {
      await schritt(`Frage ${nr}: die Leitung gibt den Buzzer frei`, async () => {
        await tippen(leitung.getByRole("button", { name: "Buzzer freigeben" }));
      });
      await schritt(`Frage ${nr}: Ben buzzert zuerst, dann Anna`, async () => {
        await tippen(benF.seite.getByRole("button", { name: "Buzzer" }));
        await tippen(annaF.seite.getByRole("button", { name: "Anstellen" }));
      });
      await schritt(`Frage ${nr}: Ben liegt falsch, Anna ist dran`, async () => {
        await tippen(leitung.getByRole("button", { name: /Falsch - nächster/ }));
      });
      await schritt(`Frage ${nr}: Anna hat recht`, async () => {
        await tippen(leitung.getByRole("button", { name: /^\s*Richtig/ }));
      });
    } else {
      if (nr === 2) {
        await schritt(`Frage ${nr}: Anna zieht 50:50`, async () => {
          await joker(annaF.seite, /^50:50/);
        });
      }
      if (nr === 3) {
        await schritt(`Frage ${nr}: Ben klaut bei Anna`, async () => {
          await joker(benF.seite, /^Punkteklau/, "Anna");
        });
      }
      await schritt(`Frage ${nr}: Anna und Ben antworten am Handy`, async () => {
        for (const [j, [, seite]] of spielerSeiten.entries()) {
          await antworten(seite, frage, wissen, (nr + j) % 3 !== 0);
        }
      });
      await schritt(`Frage ${nr}: die Bots antworten`, async () => {
        let n = 0;
        for (const bot of bots) {
          const wert = wissen(frage, Math.random() < 0.6);
          if (!wert) continue;
          const a = await bot.api.put(`runden/${code}/antwort`, {
            data: { ...wert, eingeloggt: true },
          });
          if (a.ok()) n++;
        }
        return `${n} Antworten`;
      });
      // Haben alle geantwortet, bietet die Bühne gleich "Auflösen" an.
      if ((await steuerung()).phase === "offen") {
        await schritt(`Frage ${nr}: ${await hauptwort(leitung)}`, async () => {
          await hauptknopf(leitung);
        });
      }
      if ((await steuerung()).phase !== "aufgeloest") {
        await schritt(`Frage ${nr}: auflösen`, async () => {
          await hauptknopf(leitung);
        });
      }
    }

    // Ein Block ist vorbei: der Sieger bekommt einen Joker als Preis.
    const ende = leitung.getByRole("region", { name: /^Block .* geschafft$/ });
    if (await ende.isVisible()) {
      const auswahl = ende.getByRole("combobox").first();
      if (await auswahl.isVisible()) {
        await schritt(
          `Frage ${nr}: Blockende - der Sieger bekommt einen Joker`,
          async () => {
            await auswahl.selectOption("doppelt");
            await tippen(ende.getByRole("button", { name: / schenken$/ }).first());
          },
        );
      }
    }

    if (nr % 3 === 0) {
      await schritt(`Frage ${nr}: Reaktionen aus dem Raum`, async () => {
        await tippen(annaF.seite.getByRole("button", { name: "Applaus" }));
        for (const bot of bots.slice(0, 3)) {
          await bot.api.post(`runden/${code}/reaktion`, {
            data: {
              zeichen: zufall(["\u{1F44F}", "\u{1F602}", "\u{1F525}", "\u{1F62E}"]),
            },
          });
          await warte(250);
        }
      });
    }
  }

  // ------------------------------------------------------------ Ende
  await schritt("Runde beenden", async () => {
    await leiten("beenden");
  });
  await schritt("Bilanz am Handy", async () => {
    await annaF.seite.getByRole("region", { name: "Dein Abend" }).waitFor();
    await annaF.seite
      .getByRole("region", { name: "Dein Abend" })
      .scrollIntoViewIfNeeded();
    await benF.seite.getByRole("region", { name: "Dein Abend" }).scrollIntoViewIfNeeded();
  });

  for (const [wert, name] of [
    ["bloecke", "Blöcke"],
    ["statistik", "Statistik"],
  ] as const) {
    await schritt(`Tafel zeigt ${name}`, async () => {
      await tippen(leitung.getByRole("button", { name: "Tafelansicht wählen" }));
      const wahl = leitung.getByRole("dialog", { name: "Was zeigt die Tafel?" });
      await tippen(wahl.getByRole("radio", { name: new RegExp(name) }));
      await leitung.keyboard.press("Escape");
      await tafelF.seite
        .getByRole("tab", { name, selected: true })
        .waitFor({ timeout: 10_000 });
      return wert;
    });
  }
  await schritt("Urkunde am Handy", async () => {
    await annaF.seite
      .getByRole("link", { name: /Urkunde als PDF/ })
      .scrollIntoViewIfNeeded();
    const pdf = await annaF.seite.request.get(`${API}/runden/${code}/urkunde.pdf`);
    if (!pdf.ok()) throw new Error(`Urkunde: ${pdf.status()}`);
    writeFileSync(join(ORDNER, "urkunde-anna.pdf"), await pdf.body());
    return "urkunde-anna.pdf liegt beim Bildprotokoll";
  });

  console.log(`\nFertig. Bildprotokoll: ${join(ORDNER, "index.html")}`);
  if (!OHNE_FENSTER && process.stdin.isTTY) {
    eingabe ??= createInterface({ input: process.stdin, output: process.stdout });
    await eingabe.question("Die Fenster bleiben offen. Enter räumt auf … ");
  }
  if (!BEHALTEN) await lr.delete(`${API}/leitung/${rid}`);
  for (const bot of bots) await bot.api.dispose();
}

/** Die eine nächste Handlung der Leitung - der große Knopf auf der Bühne. */
async function hauptknopf(leitung: Page): Promise<void> {
  const knopf = leitung.locator('button[title$="(Leertaste)"]');
  await knopf.waitFor();
  const vorher = await knopf.innerText();
  await tippen(knopf);
  await leitung.waitForFunction(
    (alt) => document.querySelector('button[title$="(Leertaste)"]')?.textContent !== alt,
    vorher,
    { timeout: 10_000 },
  );
}

/**
 * Ein Tipp, wie ihn das Element bekommt - als Ereignis, nicht über die Maus.
 *
 * Die Fenster zeigen ihre Seite verkleinert (siehe `oeffnen`). Mauskoordinaten
 * landen dort an der falschen Stelle; ein Ereignis am Element nicht. `stelle`
 * in Prozent der Fläche - für das Antippen im Bild.
 */
async function tippen(ziel: Locator, stelle?: { x: number; y: number }): Promise<void> {
  await ziel.waitFor();
  const bis = Date.now() + 10_000;
  while (!(await ziel.isEnabled())) {
    if (Date.now() > bis) throw new Error(`Nicht bedienbar: ${ziel.toString()}`);
    await warte(100);
  }
  await ziel.scrollIntoViewIfNeeded();
  if (!stelle) return ziel.dispatchEvent("click");
  const punkt = await ziel.evaluate((element, s) => {
    const r = element.getBoundingClientRect();
    return {
      clientX: r.left + (r.width * s.x) / 100,
      clientY: r.top + (r.height * s.y) / 100,
    };
  }, stelle);
  await ziel.dispatchEvent("click", { ...punkt, bubbles: true });
}

async function hauptwort(leitung: Page): Promise<string> {
  const text = await leitung.locator('button[title$="(Leertaste)"]').innerText();
  return text.trim().toLowerCase();
}

async function joker(seite: Page, name: RegExp, ziel?: string): Promise<void> {
  await tippen(seite.getByRole("button", { name: /Joker \(\d+\)/ }));
  const dialog = seite.getByRole("dialog", { name: "Joker" });
  await tippen(dialog.getByRole("button", { name }));
  if (ziel) await dialog.getByLabel(/Gegen wen/).selectOption(ziel);
  await tippen(dialog.getByRole("button", { name: "Einsetzen" }));
  await dialog.waitFor({ state: "hidden" });
}

/**
 * Antworten wie ein Mensch: tippen, wählen, abgeben. Wo ein Knopf mehrere
 * Schritte bräuchte (Sortieren, Regler), schickt das Handy die Antwort
 * direkt - mit seinem eigenen Cookie, also genauso als dieser Spieler.
 */
async function antworten(
  seite: Page,
  frage: OeffentlicheFrage,
  wissen: Wissen,
  richtig: boolean,
): Promise<void> {
  const wert = wissen(frage, richtig);
  if (!wert) return;
  const abgeben = async () => {
    const knopf = seite.getByRole("button", { name: /Antwort (abgeben|ändern)/ });
    if (await knopf.isVisible()) await tippen(knopf);
  };
  switch (frage.typ) {
    case "freitext":
    case "bild":
      await seite.getByLabel("Deine Antwort").fill(String(wert["text"]));
      return abgeben();
    case "zahl":
      await seite.getByLabel(/Deine Zahl/).fill(String(wert["zahl"]));
      return abgeben();
    case "auswahl":
    case "bildauswahl": {
      const index = (wert["auswahl"] as number[])[0]!;
      const name =
        frage.typ === "auswahl" ? frage.optionen[index]! : frage.bildoptionen[index]!;
      const feld = seite.getByRole("radio", { name });
      // 50:50 kann genau diese Antwort weggenommen haben.
      if (await feld.isVisible()) await tippen(feld);
      else await tippen(seite.getByRole("radio").first());
      return;
    }
    case "zuordnen": {
      const zuordnung = wert["zuordnung"] as Record<string, string>;
      for (const [i, links] of frage.links.entries()) {
        await seite
          .getByLabel(`Gegenstück zu ${links}`)
          .selectOption(zuordnung[String(i)]!);
      }
      return abgeben();
    }
    case "hotspot": {
      await tippen(seite.getByRole("button", { name: "Auf die Stelle im Bild tippen" }), {
        x: Number(wert["x"]),
        y: Number(wert["y"]),
      });
      return abgeben();
    }
    default: {
      const a = await seite.request.put(`${API}/runden/${codeVon(seite)}/antwort`, {
        data: { ...wert, eingeloggt: true },
      });
      if (!a.ok()) throw new Error(`Antwort: ${a.status()} ${await a.text()}`);
    }
  }
}

function codeVon(seite: Page): string {
  return new URL(seite.url()).searchParams.get("code") ?? "";
}

main()
  .catch((fehler: unknown) => {
    console.error("\nAbgebrochen:", fehler instanceof Error ? fehler.message : fehler);
    console.error(`Bildprotokoll bis hierher: ${join(ORDNER, "index.html")}`);
    process.exitCode = 1;
  })
  .finally(async () => {
    eingabe?.close();
    for (const f of fenster) await f.browser.close().catch(() => undefined);
  });
