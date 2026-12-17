/** Rezepte als Text: eine Zeile je Zutat, eine je Schritt. */

import { GERAETNAME, type Geraet, type Schritt } from "./api";

const GERAETE = Object.keys(GERAETNAME) as Geraet[];
/** Bei diesen Geräten arbeitet die Zeit von allein. */
const VON_ALLEIN: Geraet[] = ["ofen", "schnellkochtopf", "airfryer"];

/** "Hähnchenbrust 1,5 kg" oder "Reis 600 g" -> Name und Gramm. */
export function leseZutat(zeile: string): { name: string; gramm: number } | null {
  const treffer = /^(.+?)\s+(\d+(?:[.,]\d+)?)\s*(kg|g)?$/i.exec(zeile.trim());
  if (!treffer?.[1] || !treffer[2]) return null;
  const zahl = Number(treffer[2].replace(",", "."));
  const g = treffer[3]?.toLowerCase() === "kg" ? zahl * 1000 : zahl;
  return g > 0 ? { name: treffer[1].trim(), gramm: g } : null;
}

/** "Ofen 200 °C 25 min: Backen." -> ein Schritt. Ohne Angabe: von Hand, 5 min. */
export function leseSchritt(zeile: string): Schritt | null {
  const text = zeile.trim();
  if (!text) return null;
  const kopf = /^([^:]{2,40}):\s*(.+)$/.exec(text);
  const vorne = kopf?.[1]?.toLowerCase() ?? "";
  const geraet = GERAETE.find(
    (g) => vorne.startsWith(g) || vorne.startsWith(GERAETNAME[g].toLowerCase()),
  );
  if (!kopf?.[2] || !geraet) {
    return { text, geraet: "hand", aktiv_min: 5, passiv_min: 0, temperatur: null };
  }
  const minuten = Number(/(\d+)\s*min/.exec(vorne)?.[1] ?? 5);
  const grad = /(\d+)\s*°/.exec(vorne)?.[1];
  const allein = VON_ALLEIN.includes(geraet);
  return {
    text: kopf[2],
    geraet,
    aktiv_min: allein ? 2 : minuten,
    passiv_min: allein ? minuten : 0,
    temperatur:
      grad && (geraet === "ofen" || geraet === "airfryer") ? Number(grad) : null,
  };
}
