import { ApiError } from "../../api/client";
import { schnittstelle } from "../../api/schnittstelle";

const { anfrage, sende, adresse } = schnittstelle("/bestellungen");

export interface Produkt {
  id: string;
  name: string;
  /** Kiste, Kilo, Bund - was in der Liste steht. */
  packung: string;
  menge: number;
}

export interface Verkaeufer {
  id: string;
  name: string;
  kundennummer: string;
  telefon: string;
  produkte: Produkt[];
}

export interface Ueberblick {
  verkaeufer: Verkaeufer[];
  /** Warum Kundennummern fehlen, sonst leer. */
  zugang_fehler: string;
  /** Hat dieses Konto die Einführung schon durchgeklickt? */
  eingefuehrt: boolean;
}

export interface Zugangsdaten {
  kundennummer: string;
  telefon: string;
  benutzername: string;
  passwort: string;
  webadresse: string;
  notiz: string;
}

/** Die Mengen vor einer Änderung - damit geht „Rückgängig". */
export interface Mengenstand {
  mengen: Record<string, number>;
  bestellung_id: string | null;
}

export interface BestellungKurz {
  id: string;
  verkaeufer_id: string;
  verkaeufer: string;
  /** JJJJ-MM-TT */
  datum: string;
  anzahl: number;
}

export interface Bestellung extends BestellungKurz {
  offen: boolean;
  verkaeufer_aktiv: boolean;
}

export interface ImportBlatt {
  blatt: string;
  verkaeufer: string;
  neu: boolean;
  kundennummer: boolean;
  produkte_neu: { name: string; packung: string }[];
  produkte_wieder: number;
  produkte_vorhanden: number;
  hinweise: string[];
}

const k = encodeURIComponent;

export function ladeUeberblick(signal?: AbortSignal): Promise<Ueberblick> {
  return anfrage<Ueberblick>("/", {}, signal);
}

export function merkeEinfuehrung(): Promise<void> {
  return sende<void>("PUT", "/einfuehrung");
}

// ── Verkäufer ──────────────────────────────────────────────────────────

export function legeVerkaeuferAn(daten: {
  name: string;
  kundennummer: string;
}): Promise<Verkaeufer> {
  return sende<Verkaeufer>("POST", "/verkaeufer", daten);
}

export function benenneVerkaeuferUm(id: string, name: string): Promise<void> {
  return sende<void>("PATCH", `/verkaeufer/${k(id)}`, { name });
}

export function entferneVerkaeufer(id: string): Promise<void> {
  return sende<void>("DELETE", `/verkaeufer/${k(id)}`);
}

export function holeVerkaeuferZurueck(id: string): Promise<void> {
  return sende<void>("POST", `/verkaeufer/${k(id)}/zurueckholen`);
}

export function ladeZugang(id: string, signal?: AbortSignal): Promise<Zugangsdaten> {
  return anfrage<Zugangsdaten>(`/verkaeufer/${k(id)}/zugang`, {}, signal);
}

export function speichereZugang(id: string, daten: Zugangsdaten): Promise<void> {
  return sende<void>("PUT", `/verkaeufer/${k(id)}/zugang`, daten);
}

// ── Produkte ───────────────────────────────────────────────────────────

export interface ProduktEingabe {
  name: string;
  packung: string;
}

export function legeProduktAn(
  verkaeuferId: string,
  daten: ProduktEingabe,
): Promise<Produkt> {
  return sende<Produkt>("POST", `/verkaeufer/${k(verkaeuferId)}/produkte`, daten);
}

export function aendereProdukt(id: string, daten: ProduktEingabe): Promise<void> {
  return sende<void>("PATCH", `/produkte/${k(id)}`, daten);
}

export function entferneProdukt(id: string): Promise<void> {
  return sende<void>("DELETE", `/produkte/${k(id)}`);
}

export function holeProduktZurueck(id: string): Promise<void> {
  return sende<void>("POST", `/produkte/${k(id)}/zurueckholen`);
}

export function setzeMenge(id: string, menge: number): Promise<void> {
  return anfrage<void>(`/produkte/${k(id)}/menge`, {
    method: "PUT",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ menge }),
    // Der letzte Tipp vor dem Zuklappen des Tablets soll noch ankommen.
    keepalive: true,
  });
}

// ── Bestellen ──────────────────────────────────────────────────────────

export function bestelle(verkaeuferId: string): Promise<Bestellung> {
  return sende<Bestellung>("POST", `/verkaeufer/${k(verkaeuferId)}/bestellung`);
}

export function setzeZurueck(verkaeuferId: string): Promise<Mengenstand> {
  return sende<Mengenstand>("POST", `/verkaeufer/${k(verkaeuferId)}/zuruecksetzen`);
}

export function stelleMengenHer(verkaeuferId: string, stand: Mengenstand): Promise<void> {
  return sende<void>("PUT", `/verkaeufer/${k(verkaeuferId)}/mengen`, stand);
}

// ── Letzte Bestellungen ────────────────────────────────────────────────

export function ladeArchiv(
  verkaeuferId: string,
  signal?: AbortSignal,
): Promise<BestellungKurz[]> {
  return anfrage<BestellungKurz[]>(
    `/archiv?verkaeufer_id=${k(verkaeuferId)}`,
    {},
    signal,
  );
}

export function ladeBestellung(id: string, signal?: AbortSignal): Promise<Bestellung> {
  return anfrage<Bestellung>(`/archiv/${k(id)}`, {}, signal);
}

export function uebernimmBestellung(id: string): Promise<Mengenstand> {
  return sende<Mengenstand>("POST", `/archiv/${k(id)}/uebernehmen`);
}

export function zettelAdresse(bestellungId: string): string {
  return adresse(`/archiv/${k(bestellungId)}/pdf`);
}

export const BEISPIELZETTEL = adresse("/einfuehrung/zettel");

export async function ladeZettel(
  url: string,
  signal?: AbortSignal,
): Promise<ArrayBuffer> {
  const antwort = await fetch(url, { credentials: "include", signal: signal ?? null });
  if (!antwort.ok) throw new ApiError("Das PDF ließ sich nicht laden.", antwort.status);
  return antwort.arrayBuffer();
}

// ── Excel ──────────────────────────────────────────────────────────────

function excel(pfad: string, datei: File): Promise<ImportBlatt[]> {
  return anfrage<{ blaetter: ImportBlatt[] }>(pfad, {
    method: "POST",
    headers: { "Content-Type": "application/octet-stream" },
    body: datei,
  }).then((antwort) => antwort.blaetter);
}

export function pruefeExcel(datei: File): Promise<ImportBlatt[]> {
  return excel("/import/vorschau", datei);
}

export function liesExcelEin(datei: File, blaetter: string[]): Promise<ImportBlatt[]> {
  return excel(`/import?${blaetter.map((b) => `blatt=${k(b)}`).join("&")}`, datei);
}
