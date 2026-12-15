import { schnittstelle } from "../../api/schnittstelle";

/**
 * Zugriff auf das eigene Backend - Pfade und Typen, sonst nichts.
 *
 * Sitzungscookie, JSON und Fehlermeldungen aus problem+json erledigt
 * `schnittstelle`.
 */
const { anfrage, sende } = schnittstelle("/einkaufsliste");

export type KetteId = "penny" | "aldi_nord" | "kaufland" | "netto";

export interface Eintrag {
  id: string;
  text: string;
  anzahl: number;
  erledigt: boolean;
}

export interface Angebot {
  kette: KetteId;
  titel: string;
  menge: string;
  preis: number;
  streichpreis: number | null;
  /** "statt" oder "UVP" - wogegen die Kette ihre Ersparnis rechnet. */
  streichpreis_art: string | null;
  grundpreis: number | null;
  grundeinheit: string | null;
  /** "Kaufland Card", "Penny App", "Netto-App" - null heißt: für jeden. */
  bedingung: string | null;
  gueltig_von: string;
  gueltig_bis: string;
  bild: string | null;
  link: string | null;
}

export interface Treffer {
  eintrag_id: string;
  eintrag: string;
  begriff: string;
  anzahl: number;
  angebot: Angebot;
  ersparnis: number | null;
  gemeldet: boolean;
}

export interface Kettenwertung {
  kette: KetteId;
  name: string;
  ersparnis: number;
  ohne_ersparnis: number;
  treffer: Treffer[];
}

export interface Empfehlung {
  tag: string;
  empfohlen: KetteId | null;
  rangliste: Kettenwertung[];
  ohne_rangliste: Kettenwertung[];
  ohne_treffer: string[];
}

export interface Abruf {
  kette: KetteId;
  name: string;
  letzter_versuch: string | null;
  letzter_erfolg: string | null;
  anzahl: number;
  fehler: string | null;
}

/** Wie der letzte Abgleich mit der Alexa-Einkaufsliste ausging. */
export interface Alexa {
  letzter_versuch: string | null;
  letzter_erfolg: string | null;
  fehler: string | null;
  /** Seit über 30 Minuten kein gelungener Abgleich. */
  gestoert: boolean;
}

export interface Stand {
  tag: string;
  eintraege: Eintrag[];
  empfehlung: Empfehlung;
  abrufe: Abruf[];
  offene_meldungen: number;
  /** null: nicht angebunden. Fehlt in Ständen, die vorher abgelegt wurden. */
  alexa?: Alexa | null;
}

export type Meldungsstatus = "offen" | "bestaetigt" | "abgelehnt";

export interface Meldung {
  id: string;
  begriff: string;
  produkt: string;
  kette: string;
  status: Meldungsstatus;
  gemeldet_von: string;
  gemeldet_am: string;
  entschieden_von: string | null;
  entschieden_am: string | null;
}

export interface Begriff {
  id: string;
  name: string;
  unterbegriffe: string[];
  ausschluesse: string[];
}

export type BegriffEingabe = Omit<Begriff, "id">;

export interface Abhaken {
  erledigt: boolean;
  /** Uhrzeit des Geräts - offline Abgehaktes gilt, wann es abgehakt wurde. */
  geaendert_am: string;
}

export interface MeldungAnlegen {
  begriff: string;
  produkt: string;
  kette: string;
}

export function ladeStand(tag: string, signal?: AbortSignal): Promise<Stand> {
  return anfrage<Stand>(`/stand?tag=${encodeURIComponent(tag)}`, {}, signal);
}

export function legeEintragAn(text: string, anzahl: number): Promise<Eintrag> {
  return sende<Eintrag>("POST", "/eintraege", { text, anzahl });
}

export function aendereAnzahl(id: string, anzahl: number): Promise<Eintrag> {
  return sende<Eintrag>("PATCH", `/eintraege/${encodeURIComponent(id)}`, {
    anzahl,
    geaendert_am: new Date().toISOString(),
  });
}

export function hakeAb(id: string, daten: Abhaken): Promise<Eintrag> {
  return sende<Eintrag>("PATCH", `/eintraege/${encodeURIComponent(id)}`, daten);
}

export function entferneEintrag(id: string): Promise<void> {
  return sende<void>("DELETE", `/eintraege/${encodeURIComponent(id)}`);
}

export function entferneErledigte(): Promise<{ entfernt: number }> {
  return sende<{ entfernt: number }>("POST", "/eintraege/erledigte-entfernen");
}

export function rufeNeuAb(): Promise<Abruf[]> {
  return sende<Abruf[]>("POST", "/abruf");
}

/** Scheitert er, steht der Grund in `fehler`. */
export function gleicheAlexaAb(): Promise<Alexa> {
  return sende<Alexa>("POST", "/alexa/abgleich");
}

export function melde(daten: MeldungAnlegen): Promise<Meldung> {
  return sende<Meldung>("POST", "/meldungen", daten);
}

export function ladeMeldungen(
  status: Meldungsstatus,
  signal?: AbortSignal,
): Promise<Meldung[]> {
  return anfrage<Meldung[]>(`/meldungen?status=${status}`, {}, signal);
}

export function entscheide(
  id: string,
  wie: "bestaetigen" | "ablehnen",
): Promise<Meldung> {
  return sende<Meldung>("POST", `/meldungen/${encodeURIComponent(id)}/${wie}`);
}

export function ladeBegriffe(signal?: AbortSignal): Promise<Begriff[]> {
  return anfrage<Begriff[]>("/begriffe", {}, signal);
}

export function legeBegriffAn(daten: BegriffEingabe): Promise<Begriff> {
  return sende<Begriff>("POST", "/begriffe", daten);
}

export function aendereBegriff(id: string, daten: BegriffEingabe): Promise<Begriff> {
  return sende<Begriff>("PUT", `/begriffe/${encodeURIComponent(id)}`, daten);
}

export function entferneBegriff(id: string): Promise<void> {
  return sende<void>("DELETE", `/begriffe/${encodeURIComponent(id)}`);
}
