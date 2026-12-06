import { schnittstelle } from "../../api/schnittstelle";

/**
 * Zugriff auf das Backend der Schiri-Quittung.
 *
 * Geld kommt als Text ("12.30") und geht als Text zurück - so verliert kein
 * Cent im Fließkomma. Gerechnet wird ausschließlich im Backend.
 */
const API = schnittstelle("/schiedsrichter");

export type Rolle = "SR" | "SRA1" | "SRA2";
export type Verkehrsmittel = "oepnv" | "kfz" | "mitfahrer";

export interface Gespannmitglied {
  rolle: Rolle;
  name: string;
  strasse: string;
  plz: string;
  ort: string;
}

export interface Spiel {
  id: string;
  kennung: string;
  datum: string;
  uhrzeit: string;
  heim: string;
  gast: string;
  spielklasse: string;
  mannschaftsart: string;
  spielstaette: { name: string; strasse: string; plz: string; ort: string };
  gespann: Gespannmitglied[];
}

export type AuftragZustand = "angefordert" | "laeuft" | "fertig" | "gescheitert";

export interface Auftrag {
  id: string;
  zustand: AuftragZustand;
  schritt: string;
  fortschritt: number;
  meldung: string;
  angelegt: string;
  geaendert: string;
}

export interface Ueberblick {
  zugang: string | null;
  spiele_geholt: string | null;
  spiele: Spiel[];
  auftrag: Auftrag | null;
  pruefdienst: "bereit" | "still" | "fehlt";
}

export interface Saetze {
  fahrer_km: string;
  mitfahrer_km: string;
}

export interface Vorgaben {
  km_abrechnung: boolean;
  spesen: { klasse: string; sr: string; sra: string } | null;
  saetze: Saetze;
  ort_und_datum: string;
}

export interface Strecke {
  rolle: Rolle;
  start: string;
  ziel: string;
  km: string | null;
  oepnv: {
    betrag: string;
    text: string;
    stufe: string;
    zonen: number;
    minuten: number;
    grund: string;
  } | null;
  hinweis: string;
  google_kfz: string;
  google_oepnv: string;
}

export interface PersonEingabe {
  rolle: Rolle;
  name: string;
  strasse: string;
  wohnort: string;
  verkehrsmittel: Verkehrsmittel;
  oepnv_betrag: string;
  oepnv_text: string;
  km_selbst: string;
  mitfahrt_bei: Rolle | null;
  km_mit: string;
  fahrtkosten_von_hand: string | null;
  spesen: string;
}

export interface Kopf {
  datum: string;
  spielort: string;
  heim: string;
  gast: string;
  ort_und_datum: string;
}

export interface QuittungEingabe {
  kopf: Kopf;
  saetze: Saetze;
  personen: PersonEingabe[];
}

export interface Posten {
  rolle: Rolle;
  fahrtkosten: string;
  berechnet: string;
  von_hand: boolean;
  mitfahrer_km: string;
  mitfahrer_betrag: string;
  spesen: string;
  gesamt: string;
  zeile: string[];
}

export interface Abrechnung {
  personen: Posten[];
  gesamt: string;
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

export function holeSpiele(): Promise<Auftrag> {
  return API.sende<Auftrag>("POST", "/auftraege");
}

export function ladeAuftrag(id: string, signal?: AbortSignal): Promise<Auftrag> {
  return API.anfrage<Auftrag>(`/auftraege/${encodeURIComponent(id)}`, {}, signal);
}

export function ladeVorgaben(spielId: string, signal?: AbortSignal): Promise<Vorgaben> {
  return API.anfrage<Vorgaben>(
    `/spiele/${encodeURIComponent(spielId)}/vorgaben`,
    {},
    signal,
  );
}

export function ladeStrecken(
  spielId: string,
  neu = false,
  signal?: AbortSignal,
): Promise<Strecke[]> {
  const frage = neu ? "?neu=true" : "";
  return API.anfrage<Strecke[]>(
    `/spiele/${encodeURIComponent(spielId)}/strecken${frage}`,
    {},
    signal,
  );
}

export function berechne(
  eingabe: QuittungEingabe,
  signal?: AbortSignal,
): Promise<Abrechnung> {
  return API.anfrage<Abrechnung>(
    "/quittung/berechnen",
    {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(eingabe),
    },
    signal,
  );
}

export function quittungPdf(eingabe: QuittungEingabe): Promise<Blob> {
  return API.datei("POST", "/quittung/pdf", eingabe);
}
