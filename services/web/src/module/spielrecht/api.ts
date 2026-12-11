import { schnittstelle } from "../../api/schnittstelle";

/**
 * Zugriff auf das Backend der Spielrechtsprüfung.
 *
 * Geprüft wird nicht hier und nicht im Backend, sondern im Prüfdienst - mit
 * denselben Regeldateien wie beim StaffelPilot. Hier steht nur, was der
 * Trainer anlegt und was zurückkommt.
 */
const API = schnittstelle("/spielrecht");

export type Schwere = "hinweis" | "warnung" | "kritisch";
export type Urteil = "spielberechtigt" | "pruefen" | "nicht_spielberechtigt";
export type Gesamt = "zulaessig" | "pruefen" | "nicht_zulaessig" | "keine_aufstellung";
export type AuftragZustand = "angefordert" | "laeuft" | "fertig" | "gescheitert";

export interface Altersklasse {
  schluessel: string;
  name: string;
  bereich: string;
  freigegeben: boolean;
  hinweis: string;
}

export interface Mannschaft {
  id: string;
  name: string;
  altersklasse: string;
  spieltage: number | null;
  hoehere: string[];
  hoehere_bestaetigt: boolean;
  /** Was der letzte Abruf als höhere Mannschaften gefunden hat. */
  vorschlag: string[];
}

export interface Befund {
  regel: string;
  regelname: string;
  schwere: Schwere;
  paragraf: string;
  text: string;
  person: string;
  erklaerung: string;
}

export interface Spieler {
  name: string;
  pass_nr: string;
  trikot: string;
  aufstellung: "startelf" | "bank";
  urteil: Urteil;
  hinweis: string;
  befunde: Befund[];
}

export interface Regel {
  schluessel: string;
  name: string;
  paragraf: string;
  beschreibung: string;
  schwere: string;
  quelle: string;
}

export interface Pruefung {
  gesamt: Gesamt;
  zusammenfassung: string;
  spieler: Spieler[];
  mannschaft: Befund[];
  unvollstaendig: boolean;
  vorlaeufig: boolean;
  /** Geprüft wurde eine in DFBnet noch nicht freigegebene Aufstellung. */
  entwurf: boolean;
  hoehere: string[];
  regeln: Regel[];
  geprueft: string;
}

export type GegnerGesamt = "sauber" | "pruefen" | "verstoss" | "keine_aufstellung";

/** Die Gegenprüfung nach dem Spiel: nur Befunde, keine Aufstellung. */
export interface Gegner {
  gegner: string;
  gesamt: GegnerGesamt;
  zusammenfassung: string;
  befunde: Befund[];
  /** Aus den Namen abgeleitet - bestätigen kann sie hier niemand. */
  hoehere: string[];
  /** Was sich nicht prüfen ließ. */
  luecken: string[];
  geprueft: string;
}

export interface Spiel {
  id: string;
  mannschaft_id: string;
  kennung: string;
  heim: string;
  gast: string;
  datum: string | null;
  uhrzeit: string;
  spieltag: number | null;
  spielklasse: string;
  wettbewerb: string;
  pruefung: Pruefung | null;
  gegner: Gegner | null;
}

export interface Auftrag {
  id: string;
  art: "spiele" | "pruefung" | "gegner" | "kader" | "simulation";
  mannschaft_id: string;
  spiel_id: string | null;
  zustand: AuftragZustand;
  schritt: string;
  fortschritt: number;
  meldung: string;
  angelegt: string;
  geaendert: string;
}

export type Pruefdienst = "bereit" | "still" | "fehlt";

export interface Ueberblick {
  zugang: string | null;
  mannschaften: Mannschaft[];
  spiele: Spiel[];
  /** Mannschaft -> ihr nächstes Spiel. */
  naechste: Record<string, string>;
  auftraege: Auftrag[];
  pruefdienst: Pruefdienst;
  altersklassen: Altersklasse[];
}

export interface MannschaftEingabe {
  name: string;
  altersklasse: string;
  spieltage: number | null;
}

export interface MannschaftAenderung {
  name?: string;
  altersklasse?: string;
  spieltage?: number | null;
  hoehere?: string[];
  hoehere_bestaetigt?: boolean;
}

export function ladeUeberblick(signal?: AbortSignal): Promise<Ueberblick> {
  return API.anfrage<Ueberblick>("/", {}, signal);
}

export function setzeZugang(benutzer: string, passwort: string): Promise<Ueberblick> {
  return API.sende<Ueberblick>("PUT", "/zugang", { benutzer, passwort });
}

export function loescheZugang(): Promise<void> {
  return API.sende<void>("DELETE", "/zugang");
}

export function legeMannschaftAn(daten: MannschaftEingabe): Promise<Mannschaft> {
  return API.sende<Mannschaft>("POST", "/mannschaften", daten);
}

export function aendereMannschaft(
  id: string,
  daten: MannschaftAenderung,
): Promise<Mannschaft> {
  return API.sende<Mannschaft>("PATCH", `/mannschaften/${encodeURIComponent(id)}`, daten);
}

export function loescheMannschaft(id: string): Promise<void> {
  return API.sende<void>("DELETE", `/mannschaften/${encodeURIComponent(id)}`);
}

export function fuegeSpielHinzu(mannschaftId: string, link: string): Promise<Spiel> {
  return API.sende<Spiel>(
    "POST",
    `/mannschaften/${encodeURIComponent(mannschaftId)}/spiele`,
    { link },
  );
}

export function holeSpiele(mannschaftId: string): Promise<Auftrag> {
  return API.sende<Auftrag>(
    "POST",
    `/mannschaften/${encodeURIComponent(mannschaftId)}/abrufen`,
  );
}

export function pruefeSpiel(spielId: string): Promise<Auftrag> {
  return API.sende<Auftrag>("POST", `/spiele/${encodeURIComponent(spielId)}/pruefen`);
}

export function pruefeGegner(spielId: string): Promise<Auftrag> {
  return API.sende<Auftrag>("POST", `/spiele/${encodeURIComponent(spielId)}/gegner`);
}

export function loescheSpiel(spielId: string): Promise<void> {
  return API.sende<void>("DELETE", `/spiele/${encodeURIComponent(spielId)}`);
}

export function ladeAuftrag(id: string, signal?: AbortSignal): Promise<Auftrag> {
  return API.anfrage<Auftrag>(`/auftraege/${encodeURIComponent(id)}`, {}, signal);
}

// ── Kaderplaner ───────────────────────────────────────────────────────────

export interface PlanerMannschaft {
  id: string;
  name: string;
  /** Die geholte Spielerliste. `veraltet`: seitdem wurde gespielt. */
  kader: { anzahl: number; geholt: string; veraltet: boolean } | null;
  /** Der letzte Abruf der Spielerliste. */
  auftrag: Auftrag | null;
}

export interface PlanerSpieler {
  pass_nr: string;
  name: string;
  mannschaften: string[];
}

export interface PlanerSpiel {
  id: string;
  mannschaft_id: string;
  kennung: string;
  heim: string;
  gast: string;
  datum: string;
  uhrzeit: string;
  spieltag: number | null;
}

export interface Planer {
  zugang: boolean;
  mannschaften: PlanerMannschaft[];
  spieler: PlanerSpieler[];
  /** Die kommenden Spiele aller Mannschaften, das nächste zuerst. */
  spiele: PlanerSpiel[];
  hinweise: string[];
  pruefdienst: Pruefdienst;
}

export interface SimulationSpiel {
  spiel_id: string;
  urteil: Urteil;
  befunde: Befund[];
  hinweise: string[];
  /** Ab wann er hier wieder darf. Fehlt es, ist es nicht absehbar. */
  frei_ab: string | null;
}

export interface Simulation {
  name: string;
  u23: boolean;
  /** Ab diesem Tag gelten die Angaben je Mannschaft. */
  ab: string;
  spiele: SimulationSpiel[];
  mannschaften: { mannschaft_id: string; frei_ab: string | null }[];
}

export function ladePlaner(signal?: AbortSignal): Promise<Planer> {
  return API.anfrage<Planer>("/planer", {}, signal);
}

export function holeSpielerlisten(): Promise<Planer> {
  return API.sende<Planer>("POST", "/planer/kader");
}

export function starteSimulation(passNr: string, spiele: string[]): Promise<Auftrag> {
  return API.sende<Auftrag>("POST", "/planer/simulation", { pass_nr: passNr, spiele });
}

export function ladeSimulation(id: string, signal?: AbortSignal): Promise<Simulation> {
  return API.anfrage<Simulation>(
    `/planer/simulation/${encodeURIComponent(id)}`,
    {},
    signal,
  );
}

export function verwerfeSimulation(id: string): Promise<void> {
  return API.sende<void>("DELETE", `/planer/simulation/${encodeURIComponent(id)}`);
}
