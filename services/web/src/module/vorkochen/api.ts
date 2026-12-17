import { schnittstelle } from "../../api/schnittstelle";

/**
 * Zugriff auf das Backend des Vorkochens - und auf die Einkaufsliste, in die
 * der Wocheneinkauf geht. Beides mit dem eigenen Konto: Wer die Woche
 * einkauft, braucht auch das Recht auf die Liste.
 */
const { anfrage, sende, adresse: url } = schnittstelle("/vorkochen");
const einkaufsliste = schnittstelle("/einkaufsliste");

export type Art = "eiweiss" | "beilage" | "gemuese" | "sosse" | "gericht";
export type Status = "neu" | "probe" | "bewaehrt" | "verworfen";
export type Geraet =
  | "ofen"
  | "herd"
  | "schnellkochtopf"
  | "airfryer"
  | "mixer"
  | "mikrowelle"
  | "wasserkocher"
  | "hand";
export type PlanStatus = "entwurf" | "einkauf" | "gekocht";

export const ARTNAME: Record<Art, string> = {
  eiweiss: "Eiweiß",
  beilage: "Beilage",
  gemuese: "Gemüse",
  sosse: "Soße",
  gericht: "Gericht",
};

export const GERAETNAME: Record<Geraet, string> = {
  ofen: "Ofen",
  herd: "Herd",
  schnellkochtopf: "Schnellkochtopf",
  airfryer: "Airfryer",
  mixer: "Mixer",
  mikrowelle: "Mikrowelle",
  wasserkocher: "Wasserkocher",
  hand: "Von Hand",
};

export interface Naehrwerte {
  kcal: number;
  eiweiss: number;
  fett: number;
  kh: number;
}

export interface Person {
  name: string;
  art: "baukasten" | "gerichte";
  portionen: number;
  kcal: number | null;
  eiweiss: number | null;
}

export interface Einstellungen {
  personen: Person[];
  kochtag: number;
  geraete: Geraet[];
  herdplatten: number;
  bleche: number;
  koeche: number;
  budget_monat: number;
  zeit_max_min: number;
  ideen_selbst: boolean;
  /** IPP-Drucker für die Etiketten; leer heißt: nur PDF. */
  drucker: string;
}

export interface Schritt {
  text: string;
  geraet: Geraet;
  aktiv_min: number;
  passiv_min: number;
  temperatur: number | null;
}

export interface Rezept {
  id: string;
  name: string;
  art: Art;
  kueche: string;
  beschreibung: string;
  status: Status;
  portionen: number;
  ertrag_faktor: number;
  herkunft: string;
  zutaten: { zutat_id: string; name: string; gramm: number; zugeordnet: boolean }[];
  schritte: Schritt[];
  naehrwerte: Naehrwerte | null;
  kosten: number | null;
  dauer_min: number;
  gut: number;
  schlecht: number;
}

export interface Teil {
  art: Art;
  rezept_id: string;
  name: string;
  gramm: number;
}

export interface Box {
  nummer: number;
  tag: number;
  person: string;
  probe: boolean;
  teile: Teil[];
  naehrwerte: Naehrwerte | null;
  kosten: number;
  preise_fehlen: boolean;
}

export interface Gericht {
  person: string;
  rezept_id: string;
  name: string;
  portionen: number;
  probe: boolean;
  naehrwerte: Naehrwerte | null;
  kosten: number;
  preise_fehlen: boolean;
}

export interface Posten {
  zutat_id: string;
  name: string;
  gramm: number;
  packungen: number;
  text: string;
  kosten: number | null;
  vorrat: boolean;
}

export interface Plan {
  id: string;
  kochtag: string;
  status: PlanStatus;
  boxen: Box[];
  gerichte: Gericht[];
  luecken: { person: string; art: Art; text: string }[];
  einkauf: Posten[];
  kosten_einkauf: number;
  preise_fehlen: boolean;
  budget_woche: number;
  dauer_min: number;
  zeit_max_min: number;
  schritt: number;
}

export interface Auftrag {
  id: string;
  wuensche: { art: Art; anzahl: number }[];
  freitext: string;
  zustand: "wartet" | "arbeitet" | "fertig" | "gescheitert";
  fehler: string | null;
  selbst: boolean;
  ergebnis: number;
  angelegt: string;
}

export interface Stand {
  eingerichtet: boolean;
  schluessel: boolean;
  plan: Plan | null;
  woche: Plan | null;
  bewerten: { plan_id: string; rezept: Rezept; probe: boolean }[];
  ideen: Rezept[];
  proben: Rezept[];
  auftraege: Auftrag[];
  hindernis: string | null;
  bewaehrt: Record<Art, number>;
  quelle_naehrwerte: string;
  drucker: boolean;
}

export interface Druck {
  etiketten: number;
  blaetter: number;
}

export interface Drucker {
  modell: string;
  /** Was der Pi ihm schickt: PDF, sonst ein selbst gerechnetes Rasterbild. */
  format: string | null;
}

/** Je Blatt A4: 3 × 8 Etiketten zu 70 × 37 mm. */
export const JE_BLATT = 24;

export interface Kochschritt {
  nummer: number;
  start: number;
  uhr: string;
  rezept_id: string;
  rezept: string;
  text: string;
  geraet: Geraet;
  temperatur: number | null;
  aktiv_min: number;
  passiv_min: number;
  timer_min: number | null;
  zutaten: string[];
}

export interface Packteil {
  rezept_id: string;
  name: string;
  art: Art;
  geplant_g: number;
  gewogen_g: number | null;
  portionen: number[];
}

export interface Ablauf {
  schritte: Kochschritt[];
  dauer_min: number;
  packen: Packteil[];
  schritt: number;
}

export interface Lebensmittel {
  code: string;
  name: string;
  naehrwerte: Naehrwerte | null;
  quelle: "bls" | "off" | "hand";
  packung_g: number | null;
}

export interface Zutat {
  id: string;
  name: string;
  lebensmittel: Lebensmittel | null;
  geprueft: boolean;
  packung_g: number | null;
  packung_preis: number | null;
  preis_netto: boolean;
  vorrat: boolean;
  preis_je_kg: number | null;
  rezepte: number;
}

export interface RezeptEingabe {
  name: string;
  art: Art;
  kueche: string;
  beschreibung: string;
  portionen: number;
  ertrag_faktor: number;
  zutaten: { name: string; gramm: number }[];
  schritte: Schritt[];
}

const p = encodeURIComponent;

export const ladeStand = (signal?: AbortSignal) => anfrage<Stand>("/stand", {}, signal);
export const ladeEinstellungen = () => anfrage<Einstellungen>("/einstellungen");
export const speichereEinstellungen = (werte: Einstellungen) =>
  sende<Einstellungen>("PUT", "/einstellungen", werte);

export const wuerfle = (plan: string) => sende<Plan>("POST", `/plaene/${p(plan)}/neu`);
export const tausche = (plan: string, rezept_id: string) =>
  sende<Plan>("POST", `/plaene/${p(plan)}/tauschen`, { rezept_id });
export const setzePlanStatus = (plan: string, status: PlanStatus) =>
  sende<Plan>("POST", `/plaene/${p(plan)}/status`, { status });
export const ladeAblauf = (plan: string, signal?: AbortSignal) =>
  anfrage<Ablauf>(`/plaene/${p(plan)}/ablauf`, {}, signal);
export const merkeSchritt = (plan: string, schritt: number) =>
  sende<void>("PUT", `/plaene/${p(plan)}/schritt`, { schritt });
export const wiege = (plan: string, rezept_id: string, gramm: number | null) =>
  sende<Ablauf>("PUT", `/plaene/${p(plan)}/gewogen`, { rezept_id, gramm });

export const ladePlan = (plan: string, signal?: AbortSignal) =>
  anfrage<Plan>(`/plaene/${p(plan)}`, {}, signal);

/**
 * Wohin die QR-Codes zeigen, falls am Pi keine öffentliche Adresse steht:
 * dorthin, wo diese Seite gerade läuft.
 */
const basis = () => window.location.origin;

export const wochenEtiketten = (plan: string) =>
  url(`/plaene/${p(plan)}/etiketten.pdf?basis=${p(basis())}`);
export const rezeptEtiketten = (id: string, anzahl: number) =>
  url(`/rezepte/${p(id)}/etiketten.pdf?anzahl=${anzahl}&basis=${p(basis())}`);
export const druckeWoche = (plan: string) =>
  sende<Druck>("POST", `/plaene/${p(plan)}/drucken`, { basis: basis() });
export const druckeRezept = (id: string, anzahl: number) =>
  sende<Druck>("POST", `/rezepte/${p(id)}/drucken`, { basis: basis(), anzahl });
export const pruefeDrucker = (adresse: string) =>
  sende<Drucker>("POST", "/drucker/pruefen", { adresse });

export const ladeRezept = (id: string, signal?: AbortSignal) =>
  anfrage<Rezept>(`/rezepte/${p(id)}`, {}, signal);
export const ladeRezepte = (signal?: AbortSignal) =>
  anfrage<Rezept[]>("/rezepte", {}, signal);
export const legeRezeptAn = (r: RezeptEingabe) => sende<Rezept>("POST", "/rezepte", r);
export const aendereRezept = (id: string, r: RezeptEingabe) =>
  sende<Rezept>("PUT", `/rezepte/${p(id)}`, r);
export const loescheRezept = (id: string) => sende<void>("DELETE", `/rezepte/${p(id)}`);
export const setzeStatus = (id: string, status: Status) =>
  sende<Rezept>("POST", `/rezepte/${p(id)}/status`, { status });
export const bewerte = (id: string, gut: boolean, plan_id: string | null) =>
  sende<Rezept>("POST", `/rezepte/${p(id)}/bewertung`, { gut, plan_id });

export const bestelle = (wuensche: { art: Art; anzahl: number }[], freitext: string) =>
  sende<Auftrag>("POST", "/auftraege", { wuensche, freitext });
export const nochmal = (id: string) =>
  sende<Auftrag>("POST", `/auftraege/${p(id)}/nochmal`);

export const ladeZutaten = (signal?: AbortSignal) =>
  anfrage<Zutat[]>("/zutaten", {}, signal);
export const aendereZutat = (
  id: string,
  daten: Partial<Omit<Zutat, "lebensmittel">> & { lebensmittel?: string | null },
) => sende<Zutat>("PATCH", `/zutaten/${p(id)}`, daten);
export const sucheLebensmittel = (q: string) =>
  anfrage<Lebensmittel[]>(`/lebensmittel?q=${p(q)}`);
export const holeProdukt = (ean: string) =>
  sende<Lebensmittel>("POST", `/lebensmittel/ean/${p(ean)}`);
export const legeLebensmittelAn = (daten: { name: string } & Naehrwerte) =>
  sende<Lebensmittel>("POST", "/lebensmittel", daten);

/** Ein Posten auf die Einkaufsliste - so, wie man ihn von Hand eintragen würde. */
export const aufDieListe = (text: string, anzahl: number) =>
  einkaufsliste.sende<unknown>("POST", "/eintraege", { text, anzahl });
