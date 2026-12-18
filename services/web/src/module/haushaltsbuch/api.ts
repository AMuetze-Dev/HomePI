import { schnittstelle } from "../../api/schnittstelle";

const { anfrage, sende } = schnittstelle("/haushaltsbuch");

/**
 * Geldbeträge kommen als Zeichenkette, nicht als Zahl.
 *
 * Das Backend rechnet in Decimal und gibt genau das aus, was es gerechnet
 * hat. Würde die Oberfläche daraus ein `number` machen, wären 0,1 + 0,2
 * wieder 0,30000000000000004 — und zwar ausgerechnet bei der einen Zahl, die
 * jemand gegen seinen Kontoauszug hält. Zum Rechnen gibt es `alsZahl`, zum
 * Anzeigen `alsEuro`; beides steht in geld.ts.
 */
export type Betrag = string;

export type Kontoart = "verteiler" | "verbrauch" | "sparen" | "ruecklage";
export type Postenart = "einnahme" | "ausgabe";
export type Knotenart =
  "einnahme" | "fehlbetrag" | "summe" | "kategorie" | "rest" | "posten";

export interface Person {
  id: string;
  name: string;
  reihenfolge: number;
  /** Was auf dem Konto liegen bleibt, bevor angelegt wird. */
  sockel: Betrag;
}

export interface Konto {
  id: string;
  name: string;
  art: Kontoart;
  /** null heißt gemeinschaftlich. */
  inhaber_id: string | null;
  notiz: string;
  reihenfolge: number;
}

export interface Kategorie {
  id: string;
  name: string;
  zaehlt_als_sparen: boolean;
  reihenfolge: number;
}

export interface Anteil {
  person_id: string;
  gewicht: number;
}

export interface Posten {
  id: string;
  name: string;
  art: Postenart;
  betrag: Betrag;
  intervall_monate: number;
  faelligkeitsmonat: number;
  abbuchungstag: number | null;
  konto_id: string;
  kategorie_id: string | null;
  variabel: boolean;
  aktiv: boolean;
  anteile: Anteil[];
  /**
   * Gesetzt heißt: kein fester Betrag, sondern dieser Anteil an dem, was der
   * Person übrig bleibt. 10/50/30/10 sind vier Posten mit diesen Gewichten.
   */
  anlage_gewicht: number | null;
}

export interface PostenZeile {
  id: string;
  name: string;
  art: Postenart;
  konto: string;
  kategorie: string;
  betrag: Betrag;
  monatsrate: Betrag;
  intervall_monate: number;
  faelligkeitsmonat: number;
  abbuchungstag: number | null;
  faellige_monate: number[];
  faellig_im_monat: boolean;
  ruecklagenstand: Betrag;
  anteile: Record<string, Betrag>;
}

export interface Kategoriesumme {
  kategorie: string;
  betrag: Betrag;
  zaehlt_als_sparen: boolean;
}

export interface PersonBilanz {
  person_id: string;
  name: string;
  einnahmen: Betrag;
  eigene_ausgaben: Betrag;
  einzahlung_gemeinschaft: Betrag;
  gutschrift_gemeinschaft: Betrag;
  ausgaben_gesamt: Betrag;
  feste_kosten: Betrag;
  sparen: Betrag;
  variabel: Betrag;
  moeglich: Betrag;
  rest: Betrag;
  sparquote: Betrag;
  moegliche_sparquote: Betrag;
  /** Davon aus dem Überschuss angelegt. */
  anlage: Betrag;
  /** Der Puffer, der dabei liegen bleibt. */
  sockel: Betrag;
  nach_kategorie: Kategoriesumme[];
}

export interface Gemeinschaftsbilanz {
  einnahmen: Betrag;
  ausgaben: Betrag;
  bedarf: Betrag;
  ohne_aufteilung: string[];
}

/** Eine Überweisung im Monat, damit jedes Konto seine Abbuchungen deckt. */
export interface Umbuchung {
  person_id: string;
  person: string;
  /** null: Die Person hat kein eigenes Konto, von dem sie überweisen könnte. */
  von_konto: string | null;
  nach_konto: string;
  betrag: Betrag;
}

export interface Uebersicht {
  jahr: number;
  monat: number;
  personen: PersonBilanz[];
  gemeinschaft: Gemeinschaftsbilanz;
  faellig: PostenZeile[];
  ruecklagen: PostenZeile[];
  ruecklagen_summe: Betrag;
  alle: PostenZeile[];
  umbuchungen: Umbuchung[];
}

export interface Knoten {
  id: string;
  beschriftung: string;
  art: Knotenart;
  ebene: number;
  betrag: Betrag;
}

export interface Fluss {
  von: string;
  nach: string;
  betrag: Betrag;
}

export interface Flussbild {
  knoten: Knoten[];
  fluesse: Fluss[];
  ebenen: number;
}

export interface NeuePerson {
  name: string;
  sockel?: string;
}

export interface NeuesKonto {
  name: string;
  art: Kontoart;
  inhaber_id: string | null;
  notiz?: string;
}

export interface NeueKategorie {
  name: string;
  zaehlt_als_sparen: boolean;
}

export interface NeuerPosten {
  name: string;
  art: Postenart;
  betrag: string;
  intervall_monate: number;
  faelligkeitsmonat: number;
  abbuchungstag: number | null;
  konto_id: string;
  kategorie_id: string | null;
  variabel: boolean;
  anteile: Anteil[];
  anlage_gewicht?: number | null;
}

/** Was sich an einem Posten ändern lässt, ohne ihn neu anzulegen. */
export type PostenAenderung = Partial<NeuerPosten> & {
  aktiv?: boolean;
  kategorie_loeschen?: boolean;
  tag_loeschen?: boolean;
  /** Zurück zum festen Betrag. `anlage_gewicht: null` hieße "nicht angegeben". */
  anlage_loeschen?: boolean;
};

export function ladeUebersicht(
  zeitraum?: { jahr: number; monat: number },
  signal?: AbortSignal,
): Promise<Uebersicht> {
  const pfad = zeitraum ? `/?jahr=${zeitraum.jahr}&monat=${zeitraum.monat}` : "/";
  return anfrage<Uebersicht>(pfad, {}, signal);
}

export function ladeFlussbild(signal?: AbortSignal): Promise<Flussbild> {
  return anfrage<Flussbild>("/flussbild", {}, signal);
}

export function ladePersonen(signal?: AbortSignal): Promise<Person[]> {
  return anfrage<Person[]>("/personen", {}, signal);
}

export function legePersonAn(daten: NeuePerson): Promise<Person> {
  return sende<Person>("POST", "/personen", daten);
}

export function aenderePerson(id: string, daten: Partial<NeuePerson>): Promise<Person> {
  return sende<Person>("PATCH", `/personen/${id}`, daten);
}

export function entfernePerson(id: string): Promise<void> {
  return sende<void>("DELETE", `/personen/${id}`);
}

export function ladeKonten(signal?: AbortSignal): Promise<Konto[]> {
  return anfrage<Konto[]>("/konten", {}, signal);
}

export function legeKontoAn(daten: NeuesKonto): Promise<Konto> {
  return sende<Konto>("POST", "/konten", daten);
}

export function aendereKonto(
  id: string,
  daten: Partial<NeuesKonto> & { gemeinschaftlich?: boolean },
): Promise<Konto> {
  return sende<Konto>("PATCH", `/konten/${id}`, daten);
}

export function entferneKonto(id: string): Promise<void> {
  return sende<void>("DELETE", `/konten/${id}`);
}

export function ladeKategorien(signal?: AbortSignal): Promise<Kategorie[]> {
  return anfrage<Kategorie[]>("/kategorien", {}, signal);
}

export function legeKategorieAn(daten: NeueKategorie): Promise<Kategorie> {
  return sende<Kategorie>("POST", "/kategorien", daten);
}

export function aendereKategorie(
  id: string,
  daten: Partial<NeueKategorie>,
): Promise<Kategorie> {
  return sende<Kategorie>("PATCH", `/kategorien/${id}`, daten);
}

/** Legt die üblichen Kategorien an - und nur die, die noch fehlen. */
export function legeGrundgeruestAn(): Promise<Kategorie[]> {
  return sende<Kategorie[]>("POST", "/kategorien/grundgeruest");
}

export function entferneKategorie(id: string): Promise<void> {
  return sende<void>("DELETE", `/kategorien/${id}`);
}

export function ladePosten(signal?: AbortSignal): Promise<Posten[]> {
  return anfrage<Posten[]>("/posten", {}, signal);
}

export function legePostenAn(daten: NeuerPosten): Promise<Posten> {
  return sende<Posten>("POST", "/posten", daten);
}

export function aenderePosten(id: string, daten: PostenAenderung): Promise<Posten> {
  return sende<Posten>("PATCH", `/posten/${id}`, daten);
}

export function entfernePosten(id: string): Promise<void> {
  return sende<void>("DELETE", `/posten/${id}`);
}

// ============================================================ Buchungen

/** Warum eine Buchung dort steht, wo sie steht - steht neben jeder Buchung. */
export type Zuordnungsart =
  "glaeubiger" | "regel" | "umbuchung" | "vermutlich" | "haendler" | "hand" | "offen";

export type Regelfeld = "glaeubiger" | "iban" | "text";
export type Ansichtsart = "einfach" | "detailliert";
export type Budgetstatus = "im_rahmen" | "zuegig" | "drueber" | "ohne_budget";

/**
 * Bei "Zahlen ausblenden" sind alle Eurobeträge null - und zwar schon in der
 * Antwort des Servers, nicht erst auf dem Bildschirm.
 */
export type Verdeckt = Betrag | null;

export interface KategorieStand {
  kategorie_id: string | null;
  name: string;
  budget: Verdeckt;
  ist: Verdeckt;
  anteil: number | null;
  prognose: Verdeckt;
  status: Budgetstatus;
  buchungen: number;
}

export interface FesterPostenStand {
  posten_id: string;
  name: string;
  plan: Verdeckt;
  gebucht: Verdeckt;
  tag: number | null;
  status: "gebucht" | "offen" | "abweichend";
}

export interface Monatsstand {
  jahr: number;
  monat: number;
  tag: number;
  tage: number;
  fortschritt: number;
  hat_buchungen: boolean;
  zahlen: boolean;
  einnahmen_ist: Verdeckt;
  einnahmen_plan: Verdeckt;
  feste_plan: Verdeckt;
  feste_gebucht: Verdeckt;
  alltag_budget: Verdeckt;
  alltag_ist: Verdeckt;
  alltag_prognose: Verdeckt;
  frei_plan: Verdeckt;
  frei_prognose: Verdeckt;
  sparquote: Betrag;
  alltag_anteil: number | null;
  kategorien: KategorieStand[];
  feste: FesterPostenStand[];
  offene_buchungen: number;
}

export interface Ansicht {
  ansicht: Ansichtsart;
  zahlen: boolean;
}

export interface Bankkonto {
  id: string;
  name: string;
  bank: string;
  iban: string;
  konto_id: string | null;
  saldo: Betrag | null;
  saldo_am: string | null;
  buchungen: number;
  letzte_buchung: string | null;
}

export interface Buchung {
  id: string;
  bankkonto_id: string;
  tag: string;
  betrag: Verdeckt;
  name: string;
  iban: string;
  zweck: string;
  glaeubiger_id: string;
  mandat: string;
  kategorie_id: string | null;
  posten_id: string | null;
  zuordnung: Zuordnungsart;
}

export interface Einleseergebnis {
  bankkonto_id: string;
  bankkonto: string;
  format: string;
  neu: number;
  doppelt: number;
  uebersprungen: number;
  zugeordnet: number;
  offen: number;
  von: string | null;
  bis: string | null;
}

export interface Regel {
  id: string;
  feld: Regelfeld;
  muster: string;
  mandat: string;
  kategorie_id: string | null;
  posten_id: string | null;
}

export interface Budget {
  kategorie_id: string;
  betrag: Betrag;
}

type Zeitraum = { jahr: number; monat: number };

function monatsfrage(zeitraum: Zeitraum, zahlen = true): string {
  const teile = [`jahr=${zeitraum.jahr}`, `monat=${zeitraum.monat}`];
  if (!zahlen) teile.push("zahlen=false");
  return teile.join("&");
}

export function ladeMonat(
  zeitraum: Zeitraum,
  zahlen: boolean,
  signal?: AbortSignal,
): Promise<Monatsstand> {
  return anfrage<Monatsstand>(`/monat?${monatsfrage(zeitraum, zahlen)}`, {}, signal);
}

export function ladeAnsicht(signal?: AbortSignal): Promise<Ansicht> {
  return anfrage<Ansicht>("/ansicht", {}, signal);
}

export function setzeAnsicht(daten: Partial<Ansicht>): Promise<Ansicht> {
  return sende<Ansicht>("PUT", "/ansicht", daten);
}

export function ladeBankkonten(signal?: AbortSignal): Promise<Bankkonto[]> {
  return anfrage<Bankkonto[]>("/bankkonten", {}, signal);
}

export function legeBankkontoAn(daten: {
  name: string;
  bank?: string;
  iban?: string;
  konto_id?: string | null;
}): Promise<Bankkonto> {
  return sende<Bankkonto>("POST", "/bankkonten", daten);
}

export function aendereBankkonto(
  id: string,
  daten: Partial<Pick<Bankkonto, "name" | "bank" | "iban" | "konto_id">>,
): Promise<Bankkonto> {
  return sende<Bankkonto>("PATCH", `/bankkonten/${id}`, daten);
}

export function entferneBankkonto(id: string): Promise<void> {
  return sende<void>("DELETE", `/bankkonten/${id}`);
}

export function liesAuszugEin(daten: {
  dateiname: string;
  inhalt: string;
  bankkonto_id?: string | null;
}): Promise<Einleseergebnis> {
  return sende<Einleseergebnis>("POST", "/buchungen/einlesen", daten);
}

export function ladeBuchungen(
  zeitraum: Zeitraum,
  zahlen: boolean,
  signal?: AbortSignal,
): Promise<Buchung[]> {
  return anfrage<Buchung[]>(`/buchungen?${monatsfrage(zeitraum, zahlen)}`, {}, signal);
}

export function ladeOffeneBuchungen(signal?: AbortSignal): Promise<Buchung[]> {
  return anfrage<Buchung[]>("/buchungen?offen=true", {}, signal);
}

export function ordneBuchungZu(
  id: string,
  daten: {
    kategorie_id?: string | null;
    posten_id?: string | null;
    merken?: Regelfeld | null;
  },
): Promise<Buchung> {
  return sende<Buchung>("PATCH", `/buchungen/${id}`, daten);
}

export function ladeRegeln(signal?: AbortSignal): Promise<Regel[]> {
  return anfrage<Regel[]>("/regeln", {}, signal);
}

export function entferneRegel(id: string): Promise<void> {
  return sende<void>("DELETE", `/regeln/${id}`);
}

export function ladeBudgets(signal?: AbortSignal): Promise<Budget[]> {
  return anfrage<Budget[]>("/budgets", {}, signal);
}

export function setzeBudget(kategorieId: string, betrag: string): Promise<Budget> {
  return sende<Budget>("PUT", `/budgets/${kategorieId}`, { betrag });
}

export function entferneBudget(kategorieId: string): Promise<void> {
  return sende<void>("DELETE", `/budgets/${kategorieId}`);
}

// ------------------------------------------------------ Vorschläge, Jahr, Statistik

export type Vorschlagsart = "neu" | "geaendert" | "entfallen";

export interface Beleg {
  tag: string;
  betrag: Betrag | null;
}

/** Ein fester Posten, den die Buchungen nahelegen - erkannt an Rhythmus und Betrag. */
export interface Vorschlag {
  schluessel: string;
  art: Vorschlagsart;
  name: string;
  richtung: Postenart;
  intervall_monate: 1 | 3 | 6 | 12;
  faelligkeitsmonat: number;
  abbuchungstag: number | null;
  betrag: Betrag | null;
  bisher: Betrag | null;
  monatsrate: Betrag | null;
  abweichung: number | null;
  streuung: number;
  abstand_tage: number | null;
  posten_id: string | null;
  kategorie_id: string | null;
  bankkonto_id: string | null;
  /** Die Regel in Worten - ohne Beträge, bleibt also auch ohne Zahlen stehen. */
  begruendung: string;
  belege: Beleg[];
}

export interface VorschlagErgebnis {
  art: Vorschlagsart;
  posten_id: string;
  neu_zugeordnet: number;
}

export interface Jahresmonat {
  monat: number;
  hat_buchungen: boolean;
  einnahmen: Betrag | null;
  ausgaben: Betrag | null;
  feste: Betrag | null;
  alltag: Betrag | null;
  sparen: Betrag | null;
  /** Ausgaben in Prozent der Einnahmen - bleibt auch ohne Zahlen. */
  ausgabenquote: number | null;
  vorjahr_einnahmen: Betrag | null;
  vorjahr_ausgaben: Betrag | null;
}

export interface Heatzeile {
  kategorie_id: string | null;
  name: string;
  budget: Betrag | null;
  ist: (Betrag | null)[];
  /** Prozent des Budgets je Monat. */
  anteil: (number | null)[];
}

export interface Jahresstand {
  jahr: number;
  zahlen: boolean;
  monate_mit_buchungen: number;
  einnahmen: Betrag | null;
  ausgaben: Betrag | null;
  feste: Betrag | null;
  sparen: Betrag | null;
  vorjahr_ausgaben: Betrag | null;
  veraenderung_ausgaben: number | null;
  sparquote: number | null;
  fixkostenquote: number | null;
  monate: Jahresmonat[];
  heatmap: Heatzeile[];
}

export interface KategorieStatistik {
  kategorie_id: string | null;
  name: string;
  monate: number;
  median: Betrag | null;
  p90: Betrag | null;
  maximum: Betrag | null;
  schwankung: number | null;
}

export interface Wochentag {
  tag: number;
  name: string;
  anzahl: number;
  summe: Betrag | null;
  anteil: number;
}

export interface Quotenmonat {
  jahr: number;
  monat: number;
  fixkostenquote: number | null;
}

export type Auffaelligkeitsart = "budget" | "trend" | "einzel" | "posten";

export interface Auffaelligkeit {
  art: Auffaelligkeitsart;
  titel: string;
  regel: string;
  kategorie_id: string | null;
  buchung_id: string | null;
  posten_id: string | null;
  betrag: Betrag | null;
  wert: number | null;
}

export interface Statistik {
  zahlen: boolean;
  von: string | null;
  bis: string | null;
  monate: number;
  kategorien: KategorieStatistik[];
  wochentage: Wochentag[];
  fixkosten: Quotenmonat[];
  auffaellig: Auffaelligkeit[];
}

function nurZahlen(zahlen: boolean): string {
  return zahlen ? "" : "zahlen=false";
}

export function ladeVorschlaege(
  zahlen: boolean,
  signal?: AbortSignal,
): Promise<Vorschlag[]> {
  const frage = nurZahlen(zahlen);
  return anfrage<Vorschlag[]>(`/vorschlaege${frage ? `?${frage}` : ""}`, {}, signal);
}

export function nimmVorschlagAn(daten: {
  schluessel: string;
  konto_id?: string | null;
  kategorie_id?: string | null;
  name?: string | null;
}): Promise<VorschlagErgebnis> {
  return sende<VorschlagErgebnis>("POST", "/vorschlaege/annehmen", daten);
}

export function ignoriereVorschlag(schluessel: string): Promise<void> {
  return sende<void>("POST", "/vorschlaege/ignorieren", { schluessel });
}

export function ladeJahr(
  jahr: number,
  zahlen: boolean,
  signal?: AbortSignal,
): Promise<Jahresstand> {
  const teile = [`jahr=${jahr}`, nurZahlen(zahlen)].filter(Boolean).join("&");
  return anfrage<Jahresstand>(`/jahr?${teile}`, {}, signal);
}

export function ladeStatistik(zahlen: boolean, signal?: AbortSignal): Promise<Statistik> {
  const frage = nurZahlen(zahlen);
  return anfrage<Statistik>(`/statistik${frage ? `?${frage}` : ""}`, {}, signal);
}

// ---------------------------------------------------------------- Bankabruf

export type Freigabe = "wartet" | "aktiv" | "laeuft_ab" | "abgelaufen";

export interface Bankzugang {
  id: string;
  bank: string;
  /** Wer freigegeben hat - nur diese Person kann erneuern. */
  inhaber: string;
  eigen: boolean;
  freigabe: Freigabe;
  gueltig_bis: string | null;
  tage: number | null;
  letzter_abruf: string | null;
  letzter_fehler: string;
  konten: string[];
}

export interface Bankstand {
  app: { app_id: string } | null;
  /** Warum sich gerade kein Schlüssel speichern lässt. */
  hindernis: string | null;
  zugaenge: Bankzugang[];
}

export interface Bank {
  name: string;
  land: string;
  beta: boolean;
  hoechstdauer: number | null;
}

export interface Kontoabruf {
  bank: string;
  bankkonto_id: string | null;
  bankkonto: string;
  neu: number;
  doppelt: number;
  offen: number;
  fehler: string;
}

export interface Rueckkehr {
  bank: string;
  konten: string[];
  abruf: Kontoabruf[];
}

export function ladeBankstand(signal?: AbortSignal): Promise<Bankstand> {
  return anfrage<Bankstand>("/bank", {}, signal);
}

export function setzeBankApp(daten: {
  app_id: string;
  schluessel: string;
}): Promise<{ app_id: string }> {
  return sende<{ app_id: string }>("PUT", "/bank/app", daten);
}

export function entferneBankApp(): Promise<void> {
  return sende<void>("DELETE", "/bank/app");
}

export function ladeBanken(signal?: AbortSignal): Promise<Bank[]> {
  return anfrage<Bank[]>("/bank/banken", {}, signal);
}

export function verbindeBank(daten: {
  bank: string;
  land: string;
  herkunft: string;
  hoechstdauer?: number | null;
}): Promise<{ adresse: string }> {
  return sende<{ adresse: string }>("POST", "/bank/verbinden", daten);
}

export function loeseFreigabeEin(daten: {
  code: string;
  zustand: string;
}): Promise<Rueckkehr> {
  return sende<Rueckkehr>("POST", "/bank/rueckkehr", daten);
}

export function rufeBankenAb(): Promise<Kontoabruf[]> {
  return sende<Kontoabruf[]>("POST", "/bank/abrufen");
}

export function trenneBank(id: string): Promise<void> {
  return sende<void>("DELETE", `/bank/zugaenge/${id}`);
}
