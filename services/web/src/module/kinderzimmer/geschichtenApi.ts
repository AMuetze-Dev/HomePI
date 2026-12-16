import { schnittstelle } from "../../api/schnittstelle";

/**
 * Pfade und Typen der Gute-Nacht-Geschichten - gespiegelt aus
 * `modules/kinderzimmer/src/homepi_kinderzimmer/geschichten/schemas.py`.
 */
const { anfrage, sende, adresse } = schnittstelle("/kinderzimmer/geschichten");

export type GeschichtenArt = "fachwissen" | "fantasie" | "alltag" | "reim";
export type Stimmwahl = "a" | "b";
export type Geschichtenzustand =
  | "wartet"
  | "schreiben"
  | "pruefen"
  | "ueberarbeiten"
  | "vertonen"
  | "entwurf"
  | "fertig"
  | "gescheitert";

export interface Stimme {
  name: string;
  google: string;
}

export interface Geschichteneinstellungen {
  geburtsdatum: string | null;
  stimme_a: Stimme;
  stimme_b: Stimme;
  /** Wer aus der Familie vorliest. */
  vorleser: string[];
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
  /** Der wievielte in der Warteschlange. */
  platz: number | null;
  fehler: string | null;
  bestanden: boolean | null;
  dauer_ms: number | null;
  /** Wer sie schon vorgelesen hat. */
  vorleser: string[];
  angelegt: string;
}

/** Jemand aus der Familie hat die Geschichte vorgelesen. */
export interface Lesung {
  id: string;
  vorleser: string;
  dauer_ms: number;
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
  /** Worauf sie gerade wartet. */
  hindernis: string | null;
  lesungen: Lesung[];
}

export interface Geschichtenuebersicht {
  einstellungen: Geschichteneinstellungen;
  stufe: { alter: string; empfehlung: string; laenge_min: number } | null;
  arten: { id: GeschichtenArt; titel: string; beschreibung: string }[];
  stimmenangebot: {
    google: string;
    geschlecht: "weiblich" | "männlich";
    /** Die Hörprobe liegt schon auf dem Server. */
    probe: boolean;
  }[];
  /** Der Schlüssel für Gemini ist hinterlegt. */
  eingerichtet: boolean;
  /** Warum die Warteschlange gerade steht. */
  hindernis: string | null;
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

export function speichereLesung(
  id: string,
  vorleser: string,
  wav: Blob,
): Promise<Geschichte> {
  const suche = new URLSearchParams({ vorleser });
  return anfrage<Geschichte>(`${pfad(id)}/lesungen?${suche.toString()}`, {
    method: "POST",
    headers: { "Content-Type": "audio/wav" },
    body: wav,
  });
}

export function entferneLesung(id: string, lesung: string): Promise<void> {
  return sende<void>("DELETE", `${pfad(id)}/lesungen${pfad(lesung)}`);
}

export function speichereGeschichteneinstellungen(
  werte: Geschichteneinstellungen,
): Promise<Geschichteneinstellungen> {
  return sende<Geschichteneinstellungen>("PUT", "/einstellungen", werte);
}

/** Alles für `<audio src>` - der Browser lädt selbst. */
export function geschichteAdresse(id: string): string {
  return adresse(`${pfad(id)}/datei`);
}

export function lesungAdresse(id: string, lesung: string): string {
  return adresse(`${pfad(id)}/lesungen${pfad(lesung)}/datei`);
}

export function stimmprobeAdresse(google: string): string {
  return adresse(`/stimmen/${encodeURIComponent(google)}/probe`);
}

const IN_ARBEIT: ReadonlySet<Geschichtenzustand> = new Set([
  "wartet",
  "schreiben",
  "pruefen",
  "ueberarbeiten",
  "vertonen",
]);

/** In Arbeit oder in der Warteschlange: Es lohnt sich, wieder nachzusehen. */
export function inArbeit(geschichte: { zustand: Geschichtenzustand }): boolean {
  return IN_ARBEIT.has(geschichte.zustand);
}
