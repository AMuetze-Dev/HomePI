/**
 * Zwei Fassungen aus einem Quelltext.
 *
 * `vite build` baut die normale Fassung nach dist/, `vite build --mode kompat`
 * danach die für alte Browser nach dist/kompat/. Ein Browser, der light-dark()
 * nicht kennt, wird von der normalen index.html dorthin geschickt, bevor er
 * ein Skript laden muss, das er nicht versteht. Die Adresse in der Leiste
 * bleibt dieselbe: ANKUNFT stellt sie gleich wieder her.
 */
import { createHash } from "node:crypto";
import { readdirSync, readFileSync, writeFileSync } from "node:fs";
import { join } from "node:path";

import type { Plugin } from "vite";

import { leereListe, leseToken, NULLSTELLUNG, schreibeUm } from "./css";

export const KOMPAT = "kompat";

/* ES5, denn genau dieses Skript muss auch der älteste Browser verstehen. */
const WEICHE = `
      (function () {
        var c = window.CSS;
        if (c && c.supports && c.supports("color", "light-dark(#000, #fff)")) return;
        var l = window.location;
        l.replace("/${KOMPAT}/#" + encodeURIComponent(l.pathname + l.search + l.hash));
      })();
    `;

const ANKUNFT = `
      (function () {
        var weg = "/";
        try { weg = decodeURIComponent(window.location.hash.slice(1)) || "/"; } catch (e) {}
        // Nur Wege auf dieser Seite - "//fremd.example" waere eine andere.
        if (!/^\\/(?!\\/)/.test(weg)) weg = "/";
        window.history.replaceState(null, "", weg);
      })();
    `;

/** In der normalen Fassung: alte Browser auf die andere schicken. */
export function weiche(): Plugin {
  return {
    name: "homepi-weiche",
    apply: "build",
    transformIndexHtml: () => [
      { tag: "script", children: WEICHE, injectTo: "head-prepend" },
    ],
  };
}

/** Ändert sich der Übersetzer, müssen auch die Dateinamen andere sein:
 *  nginx liefert sie mit einem Jahr Haltbarkeit aus. */
export function fassung(): string {
  const text = readFileSync(join(import.meta.dirname, "css.ts"));
  return createHash("sha1").update(text).digest("hex").slice(0, 6);
}

/** In der Kompatibilitätsfassung: eigener Einstieg, übersetztes CSS. */
export function kompat(): Plugin {
  return {
    name: "homepi-kompat",
    apply: "build",
    transformIndexHtml: {
      order: "pre",
      handler: (html) => ({
        html: html.replace("/src/main.tsx", "/src/kompat/main.ts"),
        tags: [{ tag: "script", children: ANKUNFT, injectTo: "head-prepend" }],
      }),
    },
    // Unicode-Klassen kamen erst mit Chrome 64. Für deutsche Titel genügen die
    // lateinischen, griechischen und kyrillischen Buchstaben.
    transform(code, datei) {
      if (!/\/src\/.*\.tsx?$/.test(datei) || !code.includes("\\p{")) return null;
      const neu = code
        .replace(
          /\[\^\\p\{L\}\\p\{N\}\]/g,
          "[^0-9A-Za-z\\u00aa-\\u00ba\\u00c0-\\u02af\\u0370-\\u052f]",
        )
        .replace(/\\p\{M\}/g, "[\\u0300-\\u036f]");
      if (neu.includes("\\p{")) this.error(`${datei}: \\p{...} kennt Chrome 63 nicht.`);
      return { code: neu, map: null };
    },
    writeBundle({ dir }) {
      if (!dir) throw new Error("Ohne Zielordner kein CSS zum Übersetzen.");
      const assets = join(dir, "assets");
      const dateien = readdirSync(assets).filter((n) => n.endsWith(".css"));
      const texte = new Map(
        dateien.map((n) => [n, readFileSync(join(assets, n), "utf8")]),
      );
      const tabellen = leseToken([...texte.values()].join("\n"));
      const liste = leereListe();
      const offen = new Set<string>();
      for (const [name, text] of texte) {
        const neu = schreibeUm(text, tabellen, liste);
        neu.offen.forEach((f) => offen.add(f));
        writeFileSync(join(assets, name), neu.css);
      }
      for (const f of offen) this.info(`Farbe nur angenähert: ${f}`);

      const seite = join(dir, "index.html");
      const daten = JSON.stringify(liste).replace(/</g, "\\u003c");
      writeFileSync(
        seite,
        readFileSync(seite, "utf8").replace(
          "</head>",
          `  <style>${NULLSTELLUNG}</style>\n` +
            `  <script>window.__kompat = ${daten};</script>\n  </head>`,
        ),
      );
    },
  };
}
