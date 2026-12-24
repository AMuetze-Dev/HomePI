import type { ZeichenName } from "../ui";

export interface Kennzeichen {
  zeichen?: ZeichenName;
}

/*
 * Das Symbol der bekannten Artefakte. Eine eigene Farbe hat keines mehr:
 * Alle Zeichen tragen die Grundfarbe aus den Einstellungen.
 *
 * Ein Artefakt, das hier fehlt, bekommt trotzdem ein Zeichen: sein Kürzel.
 * Damit erscheint ein neues Artefakt weiterhin ohne Änderung am Frontend -
 * nur eben mit Buchstaben statt Bild, bis jemand ihm eines gibt.
 */
const BEKANNT: Record<string, Kennzeichen> = {
  bestellungen: { zeichen: "paket" },
  einkaufsliste: { zeichen: "korb" },
  haushaltsbuch: { zeichen: "geldboerse" },
  ihk: { zeichen: "doktorhut" },
  kinderzimmer: { zeichen: "baer" },
  quiz: { zeichen: "gluehbirne" },
  schiedsrichter: { zeichen: "pfeife" },
  spielrecht: { zeichen: "schild" },
  staffelpilot: { zeichen: "kalender" },
  tischtennis: { zeichen: "schlaeger" },
  verwaltung: { zeichen: "schluessel" },
  vorkochen: { zeichen: "topf" },
};

export function kennzeichenFuer(id: string): Kennzeichen {
  return BEKANNT[id] ?? {};
}
