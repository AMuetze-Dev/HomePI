/** Zahlen, Mengen und Zeiten, wie man sie in der Küche liest. */

import type { Naehrwerte } from "./api";

const EURO = new Intl.NumberFormat("de-DE", { style: "currency", currency: "EUR" });
const TAG = new Intl.DateTimeFormat("de-DE", {
  weekday: "short",
  day: "2-digit",
  month: "2-digit",
});

export const WOCHENTAGE = [
  "Montag",
  "Dienstag",
  "Mittwoch",
  "Donnerstag",
  "Freitag",
  "Samstag",
  "Sonntag",
] as const;

export function euro(betrag: number): string {
  return EURO.format(betrag);
}

/** "2026-12-20" -> "So., 20.12." - als lokaler Tag. */
export function tagLesbar(iso: string): string {
  const [jahr, monat, tag] = iso.split("-").map(Number);
  return TAG.format(new Date(jahr ?? 0, (monat ?? 1) - 1, tag ?? 1));
}

export function gramm(g: number): string {
  if (g < 1000) return `${Math.round(g)} g`;
  return `${(Math.round(g / 10) / 100).toLocaleString("de-DE")} kg`;
}

/** 95 -> "1:35 h", 40 -> "40 min" */
export function dauer(min: number): string {
  if (min < 60) return `${min} min`;
  return `${Math.floor(min / 60)}:${String(min % 60).padStart(2, "0")} h`;
}

export function makros(n: Naehrwerte | null): string {
  if (!n) return "Nährwerte fehlen";
  return `${Math.round(n.kcal)} kcal · ${Math.round(n.eiweiss)} g Eiweiß`;
}

/** Restzeit eines Timers: "4:07" */
export function restzeit(ms: number): string {
  const s = Math.max(0, Math.ceil(ms / 1000));
  return `${Math.floor(s / 60)}:${String(s % 60).padStart(2, "0")}`;
}

export function meldung(fehler: unknown): string {
  return fehler instanceof Error ? fehler.message : "Unbekannter Fehler";
}
