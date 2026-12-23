import type { ZeichenName } from "../ui";

export type Kennfarbe =
  | "blau"
  | "indigo"
  | "violett"
  | "pink"
  | "rot"
  | "orange"
  | "amber"
  | "gruen"
  | "mint"
  | "cyan"
  | "koralle"
  | "grau";

export interface Kennzeichen {
  farbe: Kennfarbe;
  zeichen?: ZeichenName;
}

/*
 * Farbe und Symbol der bekannten Artefakte. In der Reihenfolge der
 * Startseite liegen keine zwei ähnlichen Töne nebeneinander.
 *
 * Ein Artefakt, das hier fehlt, bekommt trotzdem ein Zeichen: sein Kürzel
 * auf einer Farbe, die aus seinem Namen folgt. Damit erscheint ein neues
 * Artefakt weiterhin ohne Änderung am Frontend - nur eben mit Buchstaben
 * statt Bild, bis jemand ihm eines gibt.
 */
const BEKANNT: Record<string, Kennzeichen> = {
  bestellungen: { farbe: "cyan", zeichen: "paket" },
  einkaufsliste: { farbe: "gruen", zeichen: "korb" },
  haushaltsbuch: { farbe: "amber", zeichen: "geldboerse" },
  ihk: { farbe: "indigo", zeichen: "doktorhut" },
  kinderzimmer: { farbe: "pink", zeichen: "baer" },
  quiz: { farbe: "violett", zeichen: "gluehbirne" },
  schiedsrichter: { farbe: "rot", zeichen: "pfeife" },
  spielrecht: { farbe: "blau", zeichen: "schild" },
  staffelpilot: { farbe: "mint", zeichen: "kalender" },
  tischtennis: { farbe: "orange", zeichen: "schlaeger" },
  verwaltung: { farbe: "grau", zeichen: "schluessel" },
  vorkochen: { farbe: "koralle", zeichen: "topf" },
};

const REIHUM: Kennfarbe[] = [
  "blau",
  "indigo",
  "violett",
  "pink",
  "rot",
  "orange",
  "amber",
  "gruen",
  "mint",
  "cyan",
  "koralle",
];

export function kennzeichenFuer(id: string): Kennzeichen {
  const bekannt = BEKANNT[id];
  if (bekannt) return bekannt;
  let summe = 0;
  for (const zeichen of id) summe = (summe * 31 + zeichen.charCodeAt(0)) >>> 0;
  return { farbe: REIHUM[summe % REIHUM.length] ?? "grau" };
}
