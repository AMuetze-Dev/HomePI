import { schnittstelle } from "../../api/schnittstelle";

/**
 * Pfade und Typen der Gute-Nacht-Geschichten - gespiegelt aus
 * `modules/kinderzimmer/src/homepi_kinderzimmer/geschichten/schemas.py`.
 */
const { anfrage, sende, adresse } = schnittstelle("/kinderzimmer/geschichten");

export type GeschichtenArt = "fachwissen" | "fantasie" | "alltag" | "reim";
export type Stimmwahl = "a" | "b";
export type Geschichtenzustand =
  | "schreiben"
  | "pruefen"
  | "ueberarbeiten"
  | "vertonen"
  | "entwurf"
  | "fertig"
  | "gescheitert"
  | "unterbrochen";

export interface Stimme {
  name: string;
  google: string;
}

export interface Geschichteneinstellungen {
  geburtsdatum: string | null;
  stimme_a: Stimme;
  stimme_b: Stimme;
}

export interface GeschichteKurz {
  id: string;
  thema: string;
  art: GeschichtenArt;
  laenge_min: number;
  stimme: Stimmwahl;
  alter: string;
  titel: string | null;
  zustand: Geschichtenzustand;
  fehler: string | null;
  bestanden: boolean | null;
  dauer_ms: number | null;
  angelegt: string;
}

export interface Kriterium {
  id: string;
  titel: string;
  ok: boolean;
  anmerkung: string;
}

export interface Bericht {
  pruefer: string;
  zeit: string;
  kriterien: Kriterium[];
  aenderungen: string[];
  fazit: string;
  bestanden: boolean;
}

export interface Geschichte extends GeschichteKurz {
  text: string | null;
  botschaft: string | null;
  tatsachen: string[];
  berichte: Bericht[];
  ueberarbeitungen: number;
  von_hand: boolean;
  geprueft: boolean;
}

export interface Geschichtenuebersicht {
  einstellungen: Geschichteneinstellungen;
  stufe: { alter: string; empfehlung: string; laenge_min: number } | null;
  arten: { id: GeschichtenArt; titel: string; beschreibung: string }[];
  stimmenangebot: { google: string; geschlecht: "weiblich" | "männlich" }[];
  fehlende_zugaenge: string[];
  geschichten: GeschichteKurz[];
}

export interface GeschichteEingabe {
  thema: string;
  art: GeschichtenArt;
  laenge_min: number;
  stimme: Stimmwahl;
}

const pfad = (id: string) => `/${encodeURIComponent(id)}`;

export function ladeGeschichten(signal?: AbortSignal): Promise<Geschichtenuebersicht> {
  return anfrage<Geschichtenuebersicht>("", {}, signal);
}

export function ladeGeschichte(id: string, signal?: AbortSignal): Promise<Geschichte> {
  return anfrage<Geschichte>(pfad(id), {}, signal);
}

export function bestelleGeschichte(werte: GeschichteEingabe): Promise<Geschichte> {
  return sende<Geschichte>("POST", "", werte);
}

export function aendereGeschichte(
  id: string,
  werte: { titel: string; text: string },
): Promise<Geschichte> {
  return sende<Geschichte>("PUT", pfad(id), werte);
}

export function lasseGegenlesen(id: string): Promise<Geschichte> {
  return sende<Geschichte>("POST", `${pfad(id)}/gegenlesen`);
}

export function gibFrei(id: string, stimme: Stimmwahl): Promise<Geschichte> {
  return sende<Geschichte>("POST", `${pfad(id)}/freigeben`, { stimme });
}

export function macheWeiter(id: string): Promise<Geschichte> {
  return sende<Geschichte>("POST", `${pfad(id)}/weiter`);
}

export function entferneGeschichte(id: string): Promise<void> {
  return sende<void>("DELETE", pfad(id));
}

export function speichereGeschichteneinstellungen(
  werte: Geschichteneinstellungen,
): Promise<Geschichteneinstellungen> {
  return sende<Geschichteneinstellungen>("PUT", "/einstellungen", werte);
}

/** Beides für `<audio src>` - der Browser lädt selbst. */
export function geschichteAdresse(id: string): string {
  return adresse(`${pfad(id)}/datei`);
}

export function stimmprobeAdresse(google: string): string {
  return adresse(`/stimmen/${encodeURIComponent(google)}/probe`);
}

const IN_ARBEIT: ReadonlySet<Geschichtenzustand> = new Set([
  "schreiben",
  "pruefen",
  "ueberarbeiten",
  "vertonen",
]);

export function inArbeit(geschichte: { zustand: Geschichtenzustand }): boolean {
  return IN_ARBEIT.has(geschichte.zustand);
}
