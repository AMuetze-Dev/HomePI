import type { Budgetstatus, Verdeckt, Zuordnungsart } from "./api";
import { alsEuro } from "./geld";

/**
 * Wörter für das, was der Überblick und die Buchungen zeigen.
 *
 * Eigene Datei, damit beide Flächen dieselben Wörter benutzen: "zügig" auf
 * der einen und "knapp" auf der anderen wären zwei Zustände für den Leser.
 */

/** Ein Betrag, oder ein Platzhalter, wenn die Zahlen ausgeblendet sind. */
export function euro(betrag: Verdeckt): string {
  return betrag === null ? "•••" : alsEuro(betrag);
}

export const STATUSWORT: Record<Budgetstatus, string> = {
  im_rahmen: "im Rahmen",
  zuegig: "zügig",
  drueber: "drüber",
  ohne_budget: "ohne Budget",
};

/** Warum eine Buchung dort steht - steht neben ihr, damit man es glaubt. */
export const ZUORDNUNGSWORT: Record<Zuordnungsart, string> = {
  glaeubiger: "Gläubiger-ID",
  regel: "eigene Regel",
  umbuchung: "Umbuchung",
  vermutlich: "vermutlich, nach Betrag und Tag",
  haendler: "Händlerliste",
  hand: "von Hand",
  offen: "offen",
};

/** "2026-12-12" → "12.12." - das Jahr steht schon im Titel. */
export function kurzdatum(iso: string): string {
  const [, monat, tag] = iso.split("-");
  return `${tag}.${monat}.`;
}

/** "2026-12-12" → "12.12.2026". */
export function datum(iso: string): string {
  const [jahr, monat, tag] = iso.split("-");
  return `${tag}.${monat}.${jahr}`;
}

/** DE02120300000000202051 → DE02 1203 0000 0000 2020 51 */
export function ibanLesbar(iban: string): string {
  return iban.replace(/(.{4})/g, "$1 ").trim();
}

/**
 * "150,50" → "150.50"; "1.200" → "1200". null heißt: kein Betrag.
 *
 * Ein Punkt mit genau drei Ziffern dahinter ist ein Tausenderpunkt, wie auf
 * jedem deutschen Kontoauszug.
 */
export function betragAusEingabe(eingabe: string): string | null {
  let text = eingabe.trim().replace(/\s|€/g, "");
  if (text === "") return null;
  if (text.includes(",")) text = text.replace(/\./g, "").replace(",", ".");
  else if (/^\d{1,3}(\.\d{3})+$/.test(text)) text = text.replace(/\./g, "");
  if (!/^\d+(\.\d{1,2})?$/.test(text)) return null;
  const [ganz, rest = ""] = text.split(".");
  return `${ganz}.${rest.padEnd(2, "0")}`;
}
