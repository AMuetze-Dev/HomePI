import { schnittstelle } from "../../api/schnittstelle";

/**
 * Zugriff auf das eigene Backend.
 *
 * Sitzungscookie, JSON und Fehlermeldungen aus problem+json erledigt
 * `schnittstelle`. Das gilt auch für das Spielertoken: Es ist ein
 * httponly-Cookie, das der Browser bei `credentials: "include"` selbst
 * mitschickt - diese Datei sieht es nie, und ein Skript auf der Seite auch
 * nicht.
 */
const { anfrage, sende, adresse } = schnittstelle("/quiz");

// ------------------------------------------------------------- Fragen

export type Fragetyp =
  | "freitext"
  | "zahl"
  | "schaetzung"
  | "auswahl"
  | "buzzer"
  | "bild"
  | "hotspot"
  | "sortieren"
  | "zuordnen"
  | "bildauswahl";

export interface Option {
  text: string;
  richtig: boolean;
}

export interface Paar {
  links: string;
  rechts: string;
}

export interface BildOption {
  text: string;
  richtig: boolean;
}

export interface Ziel {
  x: number;
  y: number;
  radius: number;
}

export type FrageDaten =
  | { typ: "freitext"; loesungen: string[] }
  | { typ: "zahl"; loesung: number; toleranz: number; einheit: string }
  | {
      typ: "schaetzung";
      minimum: number;
      maximum: number;
      schritt: number;
      loesung: number;
      einheit: string;
    }
  | { typ: "auswahl"; optionen: Option[] }
  | { typ: "buzzer"; loesung: string }
  | { typ: "bild"; loesungen: string[] }
  | { typ: "hotspot"; ziele: Ziel[] }
  | { typ: "sortieren"; elemente: string[] }
  | { typ: "zuordnen"; paare: Paar[] }
  | { typ: "bildauswahl"; optionen: BildOption[] };

export interface FrageEingabe {
  text: string;
  kategorie: string;
  punkte: number;
  zeitlimit: number | null;
  daten: FrageDaten;
}

export interface Frage extends FrageEingabe {
  id: string;
  position: number;
  hat_bild: boolean;
  /** Weitere Medien: "ton" und "option-<n>" (Bildauswahl). */
  medien: string[];
  /** Verlinkt aus einem anderen Katalog - dort wird sie bearbeitet. */
  verlinkt_aus: { katalog_id: string; titel: string } | null;
  /** Eine Kopie, die beim Löschen ihrer Quelle aus einem Verweis wurde. */
  herkunft: { quelle: string; seit: string } | null;
  /** Zuletzt in einer (anderen) Runde aufgelöst. */
  gespielt: string | null;
}

export interface Katalog {
  id: string;
  titel: string;
  beschreibung: string;
  anzahl_fragen: number;
  geaendert: string;
  freigegeben: boolean;
}

/** Was ohne Konto von einem freigegebenen Katalog zu sehen ist. */
export interface FreierKatalog {
  id: string;
  titel: string;
  beschreibung: string;
  anzahl_fragen: number;
}

export interface RundeGestartet {
  runde: Runde;
  moderatorcode: string;
  hinweise: string[];
}

export interface KatalogDetail extends Katalog {
  fragen: Frage[];
}

// ------------------------------------------------------------- Runden

export type Rundenstatus = "lobby" | "laeuft" | "beendet";
export type Phase = "keine" | "bereit" | "offen" | "gesperrt" | "aufgeloest";
export type Urteil = "wartet" | "richtig" | "falsch";

export interface Runde {
  id: string;
  code: string;
  katalog_id: string;
  katalog_titel: string;
  status: Rundenstatus;
  anzahl_spieler: number;
  angelegt: string;
  beitritt_offen: boolean;
}

export interface TeamPlatz {
  id: string;
  name: string;
  punkte: number;
  rang: number;
  mitglieder: number;
}

export interface AntwortSicht {
  id: string;
  spieler_id: string;
  spieler: string;
  anzeige: string;
  eingeloggt: boolean;
  punkte: number | null;
  richtig: boolean | null;
  wert: Record<string, unknown>;
  /** Bild antippen: Pixel bis zur Mitte des nächsten Ziels. */
  abweichung?: number | null;
}

export interface SpielerSicht {
  id: string;
  name: string;
  punkte: number;
  rang: number;
  zuletzt_gesehen: string;
  verbunden: boolean;
  team_id: string | null;
}

export interface BuzzerSicht {
  spieler_id: string;
  spieler: string;
  position: number;
  urteil: Urteil;
  /** Die Zeit, nach der der Druck zählt (auf dem Handy gemessen, begrenzt). */
  reaktion_ms?: number | null;
  /** So viel Netz wurde ihm gutgeschrieben. */
  ausgleich_ms?: number | null;
}

export interface Steuerung {
  runde: Runde;
  phase: Phase;
  frage: Frage | null;
  fragen: Frage[];
  beantwortet: string[];
  bild_sichtbar: boolean;
  frist: string | null;
  jetzt: string;
  spieler: SpielerSicht[];
  antworten: AntwortSicht[];
  buzzer: BuzzerSicht[];
  /** Seit wann der Buzzer frei ist. `null`: Die Leitung hat ihn noch zu. */
  buzzer_frei_seit: string | null;
  /** Gedrückt, aber ein späterer Druck könnte noch vorbeiziehen. */
  buzzer_wertet?: boolean;
  teams: TeamPlatz[];
  joker: string[];
  joker_einsaetze: JokerSicht[];
  reaktionen_an?: boolean;
  /** Joker nur zum Verdienen - und wer welchen geschenkt bekam. */
  joker_verdienen?: string[];
  joker_gaben?: JokerGabe[];
  tafel?: Tafelansicht;
  block_ende?: BlockSicht | null;
  /** Die Frage, wie die Spieler sie sehen - zum Vorlesen, schon vor dem Zeigen. */
  vorlesen?: OeffentlicheFrage | null;
  /** Ohne Moderator: Bis zum Ende fehlen hier Fragen, Lösungen und Antworten. */
  ohne_leitung?: boolean;
  /** So viele Fragen lassen sich ohne Moderator spielen. */
  ohne_leitung_fragen?: number;
}

export interface JokerGabe {
  id: string;
  joker: string;
  /** Wer ihn bekam - mit Teams der Teamname. */
  an: string;
  angelegt: string;
}

export interface AuswertungAntwort {
  spieler: string;
  anzeige: string;
  punkte: number | null;
  richtig: boolean | null;
}

export interface FrageAuswertung {
  frage_id: string;
  nummer: number;
  text: string;
  typ: Fragetyp;
  loesung: string;
  antworten: AuswertungAntwort[];
  richtig: number;
  gesamt: number;
}

export interface ImportErgebnis {
  katalog: KatalogDetail;
  hinweise: string[];
}

export interface Wiederkehrcode {
  code: string;
  gueltig_bis: string;
}

// ------------------------------------------------------------- Spieler

export interface Element {
  kennung: string;
  text: string;
}

export interface Loesung {
  anzeige: string;
  texte: string[];
  zahl: number | null;
  toleranz: number | null;
  optionen: number[];
  ziele: Ziel[];
  reihenfolge: string[];
  zuordnung: Record<string, string>;
}

export interface OeffentlicheFrage {
  /** Die Stelle im Katalog - auch die Kennung der Bilder im Vorrat. */
  nummer: number;
  /** Ohne Moderator fallen Fragen weg: die Stelle unter den gespielten. */
  laufend?: number | null;
  anzahl: number;
  kategorie: string;
  typ: Fragetyp;
  punkte: number;
  text: string | null;
  hat_bild: boolean;
  optionen: string[];
  mehrfach: boolean;
  elemente: Element[];
  minimum: number | null;
  maximum: number | null;
  schritt: number | null;
  einheit: string;
  links: string[];
  rechts: Element[];
  bildoptionen: string[];
  hat_ton: boolean;
  loesung: Loesung | null;
  /** Je Option, wie viele sie angekreuzt haben - erst nach dem Auflösen. */
  verteilung: number[];
}

export interface Platz {
  name: string;
  punkte: number;
  rang: number;
  team: string | null;
}

export interface EigeneAntwort {
  wert: Record<string, unknown>;
  /** Die eigene Antwort als Text - fehlt bei einem älteren Gateway. */
  anzeige?: string;
  eingeloggt: boolean;
  punkte: number | null;
  richtig: boolean | null;
}

export interface JokerEintrag {
  kennung: string;
  name: string;
  beschreibung: string;
  gruppe: string;
  /** Braucht ein Ziel - einen anderen Mitspieler. */
  ziel: boolean;
  /** Braucht einen Einsatz (Wette). */
  einsatz: boolean;
}

export interface JokerSicht {
  name: string;
  joker: string;
  ziel: string | null;
  geblockt: boolean;
}

export interface JokerHilfe {
  weg: number[];
  spion: number[];
  buchstabe: string | null;
  laenge: number | null;
  bereich: number[] | null;
  richtung: string | null;
  fest: Element | null;
  paar: { links: string; rechts: string } | null;
  freilos: boolean;
  abschreiben: boolean;
}

export interface JokerMeins {
  verfuegbar: string[];
  /** Wie oft - ein verdienter Joker kann ein zweites Mal da sein. */
  anzahl?: Record<string, number>;
  passend: string[];
  eingesetzt: string[];
  hilfe: JokerHilfe;
  frist: string | null;
  nachspielzeit_bis: string | null;
  schild: boolean;
}

export type Tafelansicht = "live" | "bloecke" | "statistik" | "qr" | "ohne_qr";

export interface BlockPlatz {
  name: string;
  punkte: number;
  rang: number;
  /** Wem ein Joker fürs Gewinnen geschenkt werden kann. */
  spieler_id: string | null;
}

/** Ein Themenblock: Fragen gleicher Kategorie in Folge. */
export interface BlockSicht {
  titel: string;
  anzahl: number;
  gespielt: number;
  fertig: boolean;
  rangliste: BlockPlatz[];
}

export interface FrageQuote {
  nummer: number;
  text: string;
  kategorie: string;
  richtig: number;
  antworten: number;
  quote: number | null;
}

export interface StatistikSicht {
  je_frage: FrageQuote[];
  quote: number | null;
  schwerste: FrageQuote | null;
  leichteste: FrageQuote | null;
  /** Name -> Punkte nach jeder gespielten Frage. */
  verlauf: Record<string, number[]>;
  joker: number;
}

/** Der eigene Abend in Zahlen - erst, wenn die Runde beendet ist. */
export interface Zusammenfassung {
  platz: number;
  von: number;
  punkte: number;
  richtig: number;
  gespielt: number;
  serie: number;
  beste_kategorie: string | null;
  verlauf: ("richtig" | "falsch" | "offen")[];
  joker: number;
  team: string | null;
}

export interface Ich {
  name: string;
  punkte: number;
  rang: number;
  antwort: EigeneAntwort | null;
  buzzer_position: number | null;
  buzzer_urteil: Urteil | null;
  /** Punkte bei dieser Frage, weil andere falsch gebuzzert haben. */
  buzzer_trost?: number;
  team: string | null;
  joker: JokerMeins;
  zusammenfassung?: Zusammenfassung | null;
}

/** Eine falsch gewertete freie Antwort - vielleicht nur ein Tippfehler. */
export interface Strittig {
  id: string;
  name: string;
  anzeige: string;
}

export interface Rundenstand {
  code: string;
  titel: string;
  status: Rundenstatus;
  phase: Phase;
  frage: OeffentlicheFrage | null;
  bild_sichtbar: boolean;
  frist: string | null;
  jetzt: string;
  rangliste: Platz[];
  anzahl_antworten: number;
  buzzer: string | null;
  /** Seit wann der Buzzer frei ist - jede Freigabe hat ihre eigene Zeit. */
  buzzer_frei_seit: string | null;
  /** Gedrückt ist, aber wer dran ist, steht noch nicht fest. */
  buzzer_wertet?: boolean;
  /** Schlüssel zum Vorrat, je Teil der gezeigten Frage - nur, was offen ist. */
  schluessel?: Record<string, string>;
  ich: Ich | null;
  teams: TeamPlatz[];
  beitritt_offen: boolean;
  joker: string[];
  joker_einsaetze: JokerSicht[];
  /** Die Auswahl an Reaktionen - und ob die Leitung sie zulässt. */
  reaktionen?: string[];
  reaktionen_an?: boolean;
  /** Was die Tafel zeigt - die Leitung schaltet um. */
  tafel?: Tafelansicht;
  /** Der Block, den die aufgelöste Frage gerade abgeschlossen hat. */
  block_ende?: BlockSicht | null;
  /** Nur für die Tafel geladen. */
  bloecke?: BlockSicht[];
  statistik?: StatistikSicht | null;
  /** Ohne Moderator: Die Runde löst sich auf, sobald alle abgegeben haben. */
  ohne_leitung?: boolean;
  /** Die Kennung der Runde - nur auf dem Gerät, das sie gestartet hat. */
  leitung?: string | null;
  wartet_auf?: string[];
  letzte_frage?: boolean;
  strittig?: Strittig[];
}

export interface AntwortEingabe {
  text?: string;
  zahl?: number;
  auswahl?: number[];
  x?: number;
  y?: number;
  reihenfolge?: string[];
  zuordnung?: Record<string, string>;
  eingeloggt?: boolean;
}

// ------------------------------------------------------------- offen

const code = (wert: string) => `/runden/${encodeURIComponent(wert)}`;

/** Mit `tafel` dazu Blöcke und Statistik - die braucht nur die Anzeigetafel. */
export function ladeRundenstand(
  rundencode: string,
  { tafel = false, signal }: { tafel?: boolean; signal?: AbortSignal } = {},
): Promise<Rundenstand> {
  return anfrage<Rundenstand>(
    `${code(rundencode)}${tafel ? "?tafel=1" : ""}`,
    {},
    signal,
  );
}

export function trittBei(
  rundencode: string,
  name: string,
  wiederkehrcode?: string,
  teamId?: string,
): Promise<Rundenstand> {
  return sende<Rundenstand>("POST", `${code(rundencode)}/beitreten`, {
    name,
    ...(wiederkehrcode ? { wiederkehrcode } : {}),
    ...(teamId ? { team_id: teamId } : {}),
  });
}

export function wechsleTeam(rundencode: string, teamId: string): Promise<Rundenstand> {
  return sende<Rundenstand>("PUT", `${code(rundencode)}/team`, { team_id: teamId });
}

/** Ton oder Antwortbild der gezeigten Frage. */
export function rundenmediumAdresse(
  rundencode: string,
  schluessel: string,
  frage: number,
  groesse: "voll" | "klein" = "voll",
): string {
  const klein = groesse === "klein" ? "&groesse=klein" : "";
  return adresse(`${code(rundencode)}/medien/${schluessel}?frage=${frage}${klein}`);
}

export function antworte(
  rundencode: string,
  eingabe: AntwortEingabe,
): Promise<Rundenstand> {
  return sende<Rundenstand>("PUT", `${code(rundencode)}/antwort`, eingabe);
}

/**
 * `reaktionMs`: vom Anzeigen des Buzzers bis zum Druck, auf diesem Gerät
 * gemessen - ohne Netz. Der Server rechnet damit, wer zuerst war.
 */
export function buzzere(rundencode: string, reaktionMs?: number): Promise<Rundenstand> {
  return sende<Rundenstand>(
    "POST",
    `${code(rundencode)}/buzzer`,
    reaktionMs === undefined ? undefined : { reaktion_ms: reaktionMs },
  );
}

/** Ein Bild, das sich vorab verschlüsselt laden lässt. */
export interface Vorratsteil {
  frage: number;
  teil: string;
  mime: string;
  version: string;
}

export function ladeVorrat(
  rundencode: string,
  signal?: AbortSignal,
): Promise<Vorratsteil[]> {
  return anfrage<Vorratsteil[]>(`${code(rundencode)}/vorrat`, {}, signal);
}

export function vorratsAdresse(rundencode: string, teil: Vorratsteil): string {
  return adresse(
    `${code(rundencode)}/vorrat/${teil.frage}/${encodeURIComponent(teil.teil)}?v=${teil.version}`,
  );
}

/** Adresse fürs `<img>`; die Frage hängt daran, damit ein neues Bild auch
 *  neu geladen wird und nicht das der vorigen Frage stehen bleibt. */
export function rundenbildAdresse(
  rundencode: string,
  frage: number,
  groesse: "voll" | "klein" = "voll",
): string {
  const klein = groesse === "klein" ? "&groesse=klein" : "";
  return adresse(`${code(rundencode)}/bild?frage=${frage}${klein}`);
}

// ------------------------------------------------------------- Kataloge

export function ladeKataloge(signal?: AbortSignal): Promise<Katalog[]> {
  return anfrage<Katalog[]>("/kataloge", {}, signal);
}

export function ladeKatalog(id: string, signal?: AbortSignal): Promise<KatalogDetail> {
  return anfrage<KatalogDetail>(`/kataloge/${id}`, {}, signal);
}

export function legeKatalogAn(titel: string, beschreibung = ""): Promise<KatalogDetail> {
  return sende<KatalogDetail>("POST", "/kataloge", { titel, beschreibung });
}

export function aendereKatalog(
  id: string,
  titel: string,
  beschreibung: string,
): Promise<KatalogDetail> {
  return sende<KatalogDetail>("PUT", `/kataloge/${id}`, { titel, beschreibung });
}

export function loescheKatalog(id: string): Promise<void> {
  return sende<void>("DELETE", `/kataloge/${id}`);
}

export function legeFrageAn(katalogId: string, frage: FrageEingabe): Promise<Frage> {
  return sende<Frage>("POST", `/kataloge/${katalogId}/fragen`, frage);
}

export function aendereFrage(id: string, frage: FrageEingabe): Promise<Frage> {
  return sende<Frage>("PUT", `/fragen/${id}`, frage);
}

/** Kopie direkt hinter dem Original - samt Bild und Medien. */
export function dupliziereFrage(id: string): Promise<Frage> {
  return sende<Frage>("POST", `/fragen/${id}/kopie`);
}

/** Die Vorlage für den Import aus einer Tabelle. */
export function csvVorlageAdresse(): string {
  return adresse("/kataloge/vorlage.csv");
}

export function loescheFrage(id: string): Promise<void> {
  return sende<void>("DELETE", `/fragen/${id}`);
}

export function sortiereFragen(
  katalogId: string,
  fragen: string[],
): Promise<KatalogDetail> {
  return sende<KatalogDetail>("PUT", `/kataloge/${katalogId}/reihenfolge`, { fragen });
}

/** Das Bild geht roh hinaus, mit seinem eigenen Content-Type - kein
 *  Formular-Upload, damit das Backend keine weitere Abhängigkeit braucht. */
export function ladeBildHoch(frageId: string, datei: Blob): Promise<Frage> {
  return anfrage<Frage>(`/fragen/${frageId}/bild`, {
    method: "PUT",
    body: datei,
    headers: { "Content-Type": datei.type || "application/octet-stream" },
  });
}

export function entferneBild(frageId: string): Promise<void> {
  return sende<void>("DELETE", `/fragen/${frageId}/bild`);
}

/**
 * Der Titel aus dem Dateinamen - eine Tabelle hat keinen eigenen. Bei einem
 * Blob ohne Namen bleibt die Adresse ohne Zusatz.
 */
function mitTitel(pfad: string, datei: Blob): string {
  const name = datei instanceof File ? datei.name.replace(/\.[^.]+$/, "").trim() : "";
  return name ? `${pfad}?titel=${encodeURIComponent(name)}` : pfad;
}

export function importiereKatalog(datei: Blob): Promise<ImportErgebnis> {
  return anfrage<ImportErgebnis>(mitTitel("/kataloge/import", datei), {
    method: "POST",
    body: datei,
    headers: { "Content-Type": datei.type || "application/zip" },
  });
}

export function exportAdresse(katalogId: string): string {
  return adresse(`/kataloge/${katalogId}/export`);
}

export function ladeMediumHoch(
  frageId: string,
  schluessel: string,
  datei: Blob,
): Promise<Frage> {
  return anfrage<Frage>(`/fragen/${frageId}/medien/${schluessel}`, {
    method: "PUT",
    body: datei,
    headers: { "Content-Type": datei.type || "application/octet-stream" },
  });
}

export function entferneMedium(frageId: string, schluessel: string): Promise<void> {
  return sende<void>("DELETE", `/fragen/${frageId}/medien/${schluessel}`);
}

export function mediumAdresse(
  frageId: string,
  schluessel: string,
  stand: string,
): string {
  return adresse(
    `/fragen/${frageId}/medien/${schluessel}?stand=${encodeURIComponent(stand)}`,
  );
}

export function bildAdresse(frageId: string, stand: string): string {
  return adresse(`/fragen/${frageId}/bild?stand=${encodeURIComponent(stand)}`);
}

// ------------------------------------------------------------- Leitung

export function ladeRunden(signal?: AbortSignal): Promise<Runde[]> {
  return anfrage<Runde[]>("/leitung", {}, signal);
}

export function eroeffneRunde(katalogId: string): Promise<Runde> {
  return sende<Runde>("POST", "/leitung", { katalog_id: katalogId });
}

export function loescheRunde(id: string): Promise<void> {
  return sende<void>("DELETE", `/leitung/${id}`);
}

export function ladeSteuerung(id: string, signal?: AbortSignal): Promise<Steuerung> {
  return anfrage<Steuerung>(`/leitung/${id}`, {}, signal);
}

export type Aktion =
  | { art: "frage"; frage_id: string }
  | { art: "zeigen"; timer: boolean; sekunden?: number }
  | { art: "sperren" }
  | { art: "oeffnen" }
  | { art: "aufloesen" }
  | { art: "bild"; sichtbar: boolean }
  | { art: "buzzer"; richtig: boolean }
  | { art: "buzzer/freigeben"; timer: boolean; sekunden?: number }
  | { art: "buzzer/zuruecksetzen" }
  | { art: "beenden" }
  | { art: "beitritt"; offen: boolean };

export function steuere(rundeId: string, aktion: Aktion): Promise<Steuerung> {
  const { art, ...daten } = aktion;
  return sende<Steuerung>("POST", `/leitung/${rundeId}/${art}`, daten);
}

/** Von Hand: richtig oder falsch - dann rechnet der Dienst - oder eigene Punkte. */
export type Handwertung = { richtig: boolean } | { punkte: number };

export function bewerteAntwort(
  rundeId: string,
  antwortId: string,
  wertung: Handwertung,
): Promise<Steuerung> {
  return sende<Steuerung>("PUT", `/leitung/${rundeId}/antworten/${antwortId}`, wertung);
}

export function korrigiere(
  rundeId: string,
  spielerId: string,
  punkte: number,
  grund = "",
): Promise<Steuerung> {
  return sende<Steuerung>("POST", `/leitung/${rundeId}/spieler/${spielerId}/korrektur`, {
    punkte,
    grund,
  });
}

export function stelleWiederkehrAus(
  rundeId: string,
  spielerId: string,
): Promise<Wiederkehrcode> {
  return sende<Wiederkehrcode>(
    "POST",
    `/leitung/${rundeId}/spieler/${spielerId}/wiederkehr`,
  );
}

export function entferneSpieler(rundeId: string, spielerId: string): Promise<void> {
  return sende<void>("DELETE", `/leitung/${rundeId}/spieler/${spielerId}`);
}

export function legeTeamAn(rundeId: string, name: string): Promise<Steuerung> {
  return sende<Steuerung>("POST", `/leitung/${rundeId}/teams`, { name });
}

export function loescheTeam(rundeId: string, teamId: string): Promise<Steuerung> {
  return sende<Steuerung>("DELETE", `/leitung/${rundeId}/teams/${teamId}`);
}

export function weiseTeamZu(
  rundeId: string,
  spielerId: string,
  teamId: string | null,
): Promise<Steuerung> {
  return sende<Steuerung>("PUT", `/leitung/${rundeId}/spieler/${spielerId}/team`, {
    team_id: teamId,
  });
}

export function ladeAuswertung(
  rundeId: string,
  signal?: AbortSignal,
): Promise<FrageAuswertung[]> {
  return anfrage<FrageAuswertung[]>(`/leitung/${rundeId}/auswertung`, {}, signal);
}

/** Alle Urkunden einer Runde, eine Seite je Spieler. */
export function urkundenAdresse(rundeId: string): string {
  return adresse(`/leitung/${rundeId}/urkunden.pdf`);
}

/** Die eigene Urkunde - am Handy, mit dem Spieler-Cookie. */
export function urkundeAdresse(rundencode: string): string {
  return adresse(`${code(rundencode)}/urkunde.pdf`);
}

export function ergebnisAdresse(rundeId: string): string {
  return adresse(`/leitung/${rundeId}/ergebnis.csv`);
}

// ------------------------------------------------------------- ohne Konto leiten

export function ladeFreieKataloge(signal?: AbortSignal): Promise<FreierKatalog[]> {
  return anfrage<FreierKatalog[]>("/kataloge/frei", {}, signal);
}

export function starteRunde(katalogId: string): Promise<RundeGestartet> {
  return sende<RundeGestartet>("POST", "/starten", { katalog_id: katalogId });
}

export function starteEigenes(datei: Blob): Promise<RundeGestartet> {
  return anfrage<RundeGestartet>(mitTitel("/starten/eigenes", datei), {
    method: "POST",
    body: datei,
    headers: { "Content-Type": datei.type || "application/zip" },
  });
}

/** Mit dem Moderatorcode eine Runde übernehmen - auf einem anderen Gerät. */
export function uebernimmLeitung(moderatorcode: string): Promise<Runde> {
  return sende<Runde>("POST", "/leitung/zugang", { code: moderatorcode });
}

export function neuerModeratorcode(rundeId: string): Promise<RundeGestartet> {
  return sende<RundeGestartet>("POST", `/leitung/${rundeId}/moderatorcode`);
}

export function gibFrei(katalogId: string, frei: boolean): Promise<KatalogDetail> {
  return sende<KatalogDetail>("PUT", `/kataloge/${katalogId}/freigabe`, { frei });
}

/** Bild oder Ton der aktuellen Frage - für die Leitung, auch ohne Konto. */
export function leitungsmediumAdresse(
  rundeId: string,
  schluessel: string,
  stand: string,
): string {
  return adresse(
    `/leitung/${rundeId}/medien/${schluessel}?stand=${encodeURIComponent(stand)}`,
  );
}

/** Runden, deren Moderatorcode dieses Gerät im Cookie hat - auch ohne Konto. */
export function ladeMeineRunden(signal?: AbortSignal): Promise<Runde[]> {
  return anfrage<Runde[]>("/leitung/meine", {}, signal);
}

/**
 * Der Stream der Runde für Handy und Tafel: meldet jede Änderung sofort.
 * Mit `reaktionen` (nur die Tafel) kommen die Reaktionen der Spieler mit.
 */
export function rundenEreignisAdresse(
  rundencode: string,
  { reaktionen = false }: { reaktionen?: boolean } = {},
): string {
  return adresse(`${code(rundencode)}/ereignisse${reaktionen ? "?reaktionen=1" : ""}`);
}

/** Eine Reaktion an die Tafel - nur das Zeichen, kein Name. */
export function reagiere(rundencode: string, zeichen: string): Promise<void> {
  return sende<void>("POST", `${code(rundencode)}/reaktion`, { zeichen });
}

/** Umschalten, was die Anzeigetafel zeigt. */
export function schalteTafel(rundeId: string, ansicht: Tafelansicht): Promise<Steuerung> {
  return sende<Steuerung>("PUT", `/leitung/${rundeId}/tafel`, { ansicht });
}

/** Reaktionen der Spieler zulassen oder abschalten. */
export function schalteReaktionen(rundeId: string, an: boolean): Promise<Steuerung> {
  return sende<Steuerung>("PUT", `/leitung/${rundeId}/reaktionen`, { an });
}

/** Ohne Moderator spielen - nur vor der ersten Frage umschaltbar. */
export function schalteOhneLeitung(rundeId: string, an: boolean): Promise<Steuerung> {
  return sende<Steuerung>("PUT", `/leitung/${rundeId}/ohne-leitung`, { an });
}

/** Ohne Moderator: die Frage nach dieser zeigen, nach der letzten den Endstand. */
export function geheWeiter(rundeId: string, nach: number | null): Promise<Steuerung> {
  return sende<Steuerung>("POST", `/leitung/${rundeId}/weiter`, { nach });
}

/** Der Stream der Runde für die Leitung. */
export function leitungsEreignisAdresse(rundeId: string): string {
  return adresse(`/leitung/${rundeId}/ereignisse`);
}

/** Fragen anderer Kataloge verlinken - bearbeitet werden sie an der Quelle. */
export function verlinkeFragen(
  katalogId: string,
  fragen: string[],
): Promise<KatalogDetail> {
  return sende<KatalogDetail>("POST", `/kataloge/${katalogId}/verweise`, { fragen });
}

/** Einen Verweis entfernen - die Frage bleibt in ihrem Katalog. */
export function entferneVerweis(katalogId: string, frageId: string): Promise<void> {
  return sende<void>("DELETE", `/kataloge/${katalogId}/verweise/${frageId}`);
}

/** Alle Joker mit Namen und Erklärung - ändert sich nicht, einmal laden genügt. */
export function ladeJokerKatalog(signal?: AbortSignal): Promise<JokerEintrag[]> {
  return anfrage<JokerEintrag[]>("/joker", {}, signal);
}

/** Die Joker der Runde wählen. */
export function waehleJoker(
  rundeId: string,
  joker: string[],
  verdienen: string[] = [],
): Promise<Steuerung> {
  return sende<Steuerung>("PUT", `/leitung/${rundeId}/joker`, { joker, verdienen });
}

/** Einen Joker verschenken - verdient im Lauf der Runde. */
export function schenkeJoker(
  rundeId: string,
  joker: string,
  spielerId: string,
): Promise<Steuerung> {
  return sende<Steuerung>("POST", `/leitung/${rundeId}/joker/gaben`, {
    joker,
    spieler_id: spielerId,
  });
}

export function nimmJokerZurueck(rundeId: string, gabeId: string): Promise<Steuerung> {
  return sende<Steuerung>("DELETE", `/leitung/${rundeId}/joker/gaben/${gabeId}`);
}

/** Einen Joker einsetzen - mit Ziel oder Einsatz, wo er eines braucht. */
export function setzeJoker(
  rundencode: string,
  einsatz: { joker: string; ziel?: string; einsatz?: number },
): Promise<Rundenstand> {
  return sende<Rundenstand>("POST", `${code(rundencode)}/joker`, einsatz);
}
