import { schnittstelle } from "../../api/schnittstelle";

const API = schnittstelle("/staffelpilot");

export type Schwere = "kritisch" | "warnung" | "hinweis";
export type Entscheidung = "offen" | "kenntnis" | "verworfen";
/** Wohin ein Befund fuehrt, wenn er stehen bleibt. Sagt der Prueflauf. */
export type Weg = "kein" | "mahnung" | "sportgericht";
export type VorgangArt = "mahnung" | "sportgericht";
export type VorgangZustand = "entwurf" | "versandt" | "erledigt";
export type Altersklasse = "maenner" | "frauen" | "ue32" | "ue35" | "ue40" | "ue50";

export interface Staffel {
  id: string;
  name: string;
  altersklasse: Altersklasse;
  spielklasse: string;
  saison: string;
  /** 0 heißt *nicht bekannt* — nicht "keine". */
  spieltage: number;
  /** Das zustaendige Sportgericht, wortgleich mit der Auswahl in DFBnet. */
  sportgericht: string;
  aktiv: boolean;
}

export interface Befund {
  id: string;
  regel: string;
  schwere: Schwere;
  titel: string;
  text: string;
  person: string;
  mannschaft: string;
  entscheidung: Entscheidung;
  grund: string;
  weg: Weg;
  /** Gesetzt, sobald ein Entwurf dazu besteht. */
  vorgang_id: string | null;
}

/** Eine Zeile der Warteschlange - ohne die Befunde selbst. */
export interface SpielZeile {
  id: string;
  dfbnet_id: string;
  datum: string;
  heim: string;
  gast: string;
  ergebnis: string;
  abgehakt: boolean;
  offene_befunde: number;
  kritische_befunde: number;
  /** Ob das Spiel im Prüfzeitraum liegt. Berechnet, nicht gespeichert. */
  faellig: boolean;
}

/** Was an einer Regel einstellbar ist -- gemeldet vom Prüfdienst. */
export interface Parameter {
  schluessel: string;
  name: string;
  art: "uhrzeit" | "minuten" | "stunden" | "zahl";
  vorgabe: number | string;
  kleinst: number | null;
  groesst: number | null;
  erklaerung: string;
  /** Der eigene Wert. `null`: die Vorgabe gilt. */
  wert: number | string | null;
}

export interface Regel {
  id: string;
  schluessel: string;
  name: string;
  beschreibung: string;
  schwere: Schwere;
  weg: Weg;
  aktiv: boolean;
  /** Eigener Satz fuers Schreiben. Leer heisst: der mitgelieferte gilt. */
  sachverhalt: string;
  hinweis: string;
  /** Der mitgelieferte. Steht im Feld als Platzhalter, nicht als Inhalt. */
  vorgabe_sachverhalt: string;
  vorgabe_hinweis: string;
  parameter: Parameter[];
  /** Ob hier etwas anders ist als die Vorgabe -- Schalter oder Werte. */
  angepasst: boolean;
}

// `faellig` faellt weg: der einzelne Bericht wird geoeffnet, weil jemand ihn
// sehen will - ob er im Pruefzeitraum liegt, entscheidet nur die Liste.
export interface Spiel extends Omit<
  SpielZeile,
  "offene_befunde" | "kritische_befunde" | "faellig"
> {
  staffel_id: string;
  abgehakt_am: string | null;
  befunde: Befund[];
}

export interface Zusammenfassung {
  spiele: number;
  offen: number;
  abgehakt: number;
  befunde_offen: number;
  befunde_kritisch: number;
  staffeln_aktiv: number;
  vorgaenge_entwurf: number;
}

export interface Einstellungen {
  staffelleiter: string;
  verband: string;
  absender: string;
  pruefzeitraum_tage: number;
  frist_tage: number;
  /** Ob der DFBnet-Dienst gerade etwas eintragen darf. Frisch: pausiert. */
  uebertragung_pausiert: boolean;
  /** Ob der Prüfdienst sein Browserfenster zeigt. Frisch: aus. */
  browser_sichtbar: boolean;
  /** Ob erfundene Spiele in die Listen dürfen. Frisch: aus. */
  beispieldaten: boolean;
  /** Ob die Einrichtung abgehakt ist. Frisch: aus. */
  einrichtung_erledigt: boolean;
  /** Der Satz unter jeder Mahnung. Leer heisst: der mitgelieferte gilt. */
  folgesatz: string;
  /** Der mitgelieferte. Platzhalter, nicht Inhalt. */
  vorgabe_folgesatz: string;
}

/** Eine Zeile der Auswertung. */
export interface Posten {
  name: string;
  anzahl: number;
  offen: number;
}

export interface Auswertung {
  befunde: number;
  offen: number;
  spiele: number;
  abgehakt: number;
  /** Spiele, bei denen nichts aufgefallen ist. */
  ohne_befund: number;
  vorgaenge: number;
  nach_schwere: Posten[];
  nach_regel: Posten[];
  nach_mannschaft: Posten[];
  nach_monat: Posten[];
}

export type AuftragArt =
  | "pruflauf"
  | "initialisierung"
  | "staffeln"
  /** Anmelden und sonst nichts. Für die Einrichtung: ein falsches Passwort
      soll als falsches Passwort dastehen. */
  | "anmeldeprobe"
  /** Die Fallanlage bis vor das Speichern -- und dann nicht. Ein
      Aktenzeichen ist dauerhaft. */
  | "fallprobe"
  /** Nur die Karten der Saison, auch aus freigegebenen Berichten. Keine
      Befunde, kein Haken. */
  | "karten"
  /** Die Einsatzübersicht einer Mannschaft zu einem Spiel, als PDF. */
  | "einsaetze";
export type AuftragZustand =
  "angefordert" | "laeuft" | "fertig" | "abgebrochen" | "gescheitert";

export interface AuftragZeile {
  id: string;
  art: AuftragArt;
  staffel_id: string | null;
  /** Bei der Fallprobe der Vorgang, bei der Einsatzübersicht Spiel und
      Seite, sonst leer. */
  referenz: string;
  zustand: AuftragZustand;
  schritt: string;
  fortschritt: number;
  gepruefte: number;
  befunde: number;
  meldung: string;
  gestartet_am: string | null;
  beendet_am: string | null;
  angelegt: string;
}

export interface Auftrag extends AuftragZeile {
  protokoll: { zeit: string; text: string }[];
  /** Wie viele Aufträge anderer Konten vorher drankommen. */
  vor_dir: number;
  /** Ob ihn jemand abholt. „fehlt": es ist kein Prüfdienst benannt. */
  pruefdienst: "bereit" | "still" | "fehlt";
}

export type UebertragungAktion = "prueferfreigabe" | "fallanlage";
/** `selbst`: gescheitert, und der Staffelleiter hat es in DFBnet selbst geregelt. */
export type UebertragungZustand = "offen" | "laeuft" | "fertig" | "fehler" | "selbst";

export interface Uebertragung {
  id: string;
  aktion: UebertragungAktion;
  referenz: string;
  spiel_id: string | null;
  zustand: UebertragungZustand;
  versuche: number;
  letzter_fehler: string;
  erledigt_am: string | null;
  angelegt: string;
}

/** Mit dem Spiel dazu — eine Kennung sagt niemandem, worum es geht. */
export interface GescheiterteUebertragung extends Uebertragung {
  heim: string;
  gast: string;
  datum: string;
  staffel: string;
  grund: string;
  /** Knöpfe, Adressen, Wortlaut — für die Fehlersuche. Leer, wenn es nichts gibt. */
  einzelheiten: string;
  dfbnet_adresse: string;
}

export interface UebertragungStand {
  pausiert: boolean;
  offen: number;
  laeuft: number;
  fertig: number;
  fehler: number;
  /** Vom Staffelleiter in DFBnet selbst geregelt. */
  selbst: number;
  fehlerhafte: GescheiterteUebertragung[];
  /**
   * Ob der Prüfdienst in DFBnet eintragen darf (`PRUEFDIENST_DARF_SCHREIBEN`).
   * `null`: er hat es noch nicht gesagt.
   */
  darf_schreiben?: boolean | null;
}

/**
 * Wo die Einrichtung steht — in einer Antwort statt in dreien.
 *
 * Ohne DFBnet-Zugang und ohne Staffel bleibt jede Liste leer. Ohne diesen
 * Abruf stünde dort „keine Spielberichte" statt „hier fehlt noch etwas".
 */
export interface Einrichtungsstand {
  /** "zugang", "staffeln" oder "fertig". */
  schritt: "zugang" | "staffeln" | "fertig";
  zugang: boolean;
  staffeln: number;
  erledigt: boolean;
  /** Ohne Schlüssel in der Umgebung lässt sich kein Passwort ablegen. */
  schluessel_vorhanden: boolean;
}

export interface ZugangStand {
  gespeichert: boolean;
  benutzer: string;
  /** Ohne Schlüssel in der Umgebung lässt sich nichts ablegen. */
  schluessel_vorhanden: boolean;
}

/** Ein Befund mit dem Spiel, zu dem er gehört. */
export interface BefundZeile {
  id: string;
  spiel_id: string;
  staffel_id: string;
  dfbnet_id: string;
  datum: string;
  heim: string;
  gast: string;
  regel: string;
  schwere: Schwere;
  titel: string;
  person: string;
  mannschaft: string;
  entscheidung: Entscheidung;
  grund: string;
  weg: Weg;
  vorgang_id: string | null;
}

export interface Mannschaft {
  id: string;
  name: string;
  verein: string;
  nummer: number;
  ist_sg: boolean;
  hoehere: string[];
  bestaetigt: boolean;
  /** Berechnet: ob der geratene Aufbau einen zweiten Blick wert ist. */
  unsicher: boolean;
  /**
   * Aus dem Namen abgeleitete höherklassige Mannschaften — Vorschläge, keine
   * Zuordnung. Bei einer Spielgemeinschaft leer: dort rät der Name falsch.
   */
  vorschlaege: string[];
}

export interface VorgangZeile {
  id: string;
  befund_id: string;
  art: VorgangArt;
  /** Das des Sportgerichts. Leer, solange es keines vergeben hat. */
  dfbnet_aktenzeichen: string;
  verein: string;
  betroffener: string;
  betreff: string;
  zustand: VorgangZustand;
}

export interface Vorgang extends VorgangZeile {
  grund: string;
  empfaenger: string;
  text: string;
  versandt_am: string | null;
  /** Das Spiel dahinter. Der Vorgang hängt am Befund, der am Spiel. */
  spiel_id: string | null;
  /** Beilagen der Mail, in Worten. Leer lässt die Zeile weg. */
  anlagen: string;
  /** Der Satz am Ende. Leer erlaubt. */
  hinweis: string;
}

/** Was in ein Mailfenster gehört — und nichts, was es abschickt. */
export interface Mailentwurf {
  /** Vorschlag. Wer die Mail bekommt, entscheidet der Staffelleiter. */
  empfaenger: string;
  betreff: string;
  text: string;
  /** Adresse des gefüllten Formulars, leer bei einem Sportgerichtsfall. */
  anhang: string;
  /** Felder des Vordrucks, die niemand kennt. */
  fehlende_felder: string[];
}

export interface NeueStaffel {
  name: string;
  altersklasse: Altersklasse;
  spielklasse: string;
  saison?: string;
  spieltage?: number;
  sportgericht?: string;
}

const { anfrage } = API;

function mitKoerper(methode: string, daten: unknown): RequestInit {
  return {
    method: methode,
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(daten),
  };
}

export function ladeStaffeln(signal?: AbortSignal): Promise<Staffel[]> {
  return anfrage<Staffel[]>("/staffeln", {}, signal);
}

export function legeStaffelAn(daten: NeueStaffel): Promise<Staffel> {
  return anfrage<Staffel>("/staffeln", mitKoerper("POST", daten));
}

export function ladeWarteschlange(
  staffelId?: string,
  signal?: AbortSignal,
  nurFaellig = false,
): Promise<SpielZeile[]> {
  const teile = [];
  if (staffelId) teile.push(`staffel_id=${encodeURIComponent(staffelId)}`);
  if (nurFaellig) teile.push("nur_faellig=true");
  const frage = teile.length > 0 ? `?${teile.join("&")}` : "";
  return anfrage<SpielZeile[]>(`/${frage}`, {}, signal);
}

export function ladeZusammenfassung(signal?: AbortSignal): Promise<Zusammenfassung> {
  return anfrage<Zusammenfassung>("/zusammenfassung", {}, signal);
}

export function ladeSpiel(id: string, signal?: AbortSignal): Promise<Spiel> {
  return anfrage<Spiel>(`/spiele/${id}`, {}, signal);
}

export function entscheide(
  befundId: string,
  art: "kenntnis" | "verworfen",
  grund = "",
): Promise<Befund> {
  return anfrage<Befund>(
    `/befunde/${befundId}/entscheidung`,
    mitKoerper("POST", { art, grund }),
  );
}

export function hakeAb(spielId: string): Promise<Spiel> {
  return anfrage<Spiel>(`/spiele/${spielId}/haken`, { method: "POST" });
}

export function loeseHaken(spielId: string): Promise<Spiel> {
  return anfrage<Spiel>(`/spiele/${spielId}/haken`, { method: "DELETE" });
}

/** Wie viele erfundene Spiele noch in den Listen stehen — oder weg sind. */
export interface Beispieldatenstand {
  anzahl: number;
  entfernt: number;
}

export function ladeBeispieldaten(signal?: AbortSignal): Promise<Beispieldatenstand> {
  return anfrage<Beispieldatenstand>("/beispieldaten", {}, signal);
}

/**
 * Alles weg, was mit der Attrappe hereingekommen ist.
 *
 * Echte Spiele bleiben: die Bedingung steht auf der Kennung, die der
 * Prüfdienst seinen erfundenen Spielen gibt.
 */
export function entferneBeispieldaten(): Promise<Beispieldatenstand> {
  return anfrage<Beispieldatenstand>("/beispieldaten", { method: "DELETE" });
}

// ── Einstellungen ────────────────────────────────────────────────────────

export function ladeEinstellungen(signal?: AbortSignal): Promise<Einstellungen> {
  return anfrage<Einstellungen>("/einstellungen", {}, signal);
}

/** Nur die mitgeschickten Felder. Ausgelassene bleiben, wie sie waren. */
export function speichereEinstellungen(
  daten: Partial<Einstellungen>,
): Promise<Einstellungen> {
  return anfrage<Einstellungen>("/einstellungen", mitKoerper("PUT", daten));
}

// ── Mannschaften ─────────────────────────────────────────────────────────

export function ladeMannschaften(
  staffelId: string,
  signal?: AbortSignal,
): Promise<Mannschaft[]> {
  return anfrage<Mannschaft[]>(`/staffeln/${staffelId}/mannschaften`, {}, signal);
}

/**
 * Die Meldung als Ganzes. Wer `hoehere` mitschickt, bestaetigt sie damit -
 * ein spaeteres Einspielen aus DFBnet ueberschreibt sie dann nicht mehr.
 */
export function speichereMannschaften(
  staffelId: string,
  mannschaften: {
    name: string;
    ist_sg?: boolean;
    hoehere?: string[];
    bestaetigt?: boolean;
  }[],
): Promise<Mannschaft[]> {
  return anfrage<Mannschaft[]>(
    `/staffeln/${staffelId}/mannschaften`,
    mitKoerper("PUT", { mannschaften }),
  );
}

// ── Vorgaenge ────────────────────────────────────────────────────────────

export function ladeVorgaenge(
  zustand?: VorgangZustand,
  signal?: AbortSignal,
): Promise<VorgangZeile[]> {
  const frage = zustand ? `?zustand=${zustand}` : "";
  return anfrage<VorgangZeile[]>(`/vorgaenge${frage}`, {}, signal);
}

export function ladeVorgang(id: string, signal?: AbortSignal): Promise<Vorgang> {
  return anfrage<Vorgang>(`/vorgaenge/${id}`, {}, signal);
}

export function ladeMailentwurf(id: string, signal?: AbortSignal): Promise<Mailentwurf> {
  return anfrage<Mailentwurf>(`/vorgaenge/${id}/mail`, {}, signal);
}

/**
 * Die Adresse des ausgefüllten Mahnungsformulars.
 *
 * Als Link und nicht als Abruf: das PDF geht in den Download-Ordner oder in
 * den Viewer des Browsers, und beides kann die Seite nicht besser.
 */
export function mahnungAdresse(id: string): string {
  return API.adresse(`/vorgaenge/${id}/mahnung.pdf`);
}

/** Erzeugt den Entwurf aus der Vorlage - und verschickt ihn nicht. */
export function legeVorgangAn(
  befundId: string,
  daten: { verein?: string; betroffener?: string; grund?: string } = {},
): Promise<Vorgang> {
  return anfrage<Vorgang>(`/befunde/${befundId}/vorgang`, mitKoerper("POST", daten));
}

export function aendereVorgang(
  id: string,
  daten: {
    empfaenger?: string;
    betreff?: string;
    text?: string;
    verein?: string;
    betroffener?: string;
    dfbnet_aktenzeichen?: string;
    anlagen?: string;
    hinweis?: string;
  },
): Promise<Vorgang> {
  return anfrage<Vorgang>(`/vorgaenge/${id}`, mitKoerper("PATCH", daten));
}

/**
 * "versandt" heisst: ein Mensch hat es abgeschickt. Dieses Programm
 * verschickt nichts und hat auch keinen Weg dorthin.
 */
export function setzeVorgangZustand(
  id: string,
  zustand: VorgangZustand,
): Promise<Vorgang> {
  return anfrage<Vorgang>(`/vorgaenge/${id}/zustand`, mitKoerper("POST", { zustand }));
}

export function verwerfeVorgang(id: string): Promise<void> {
  return anfrage<void>(`/vorgaenge/${id}`, { method: "DELETE" });
}

// ── Regelkatalog ─────────────────────────────────────────────────────────

export function ladeRegeln(signal?: AbortSignal): Promise<Regel[]> {
  return anfrage<Regel[]>("/regeln", {}, signal);
}

/** Der Schalter gehört dem Staffelleiter; geprüft wird trotzdem im Prüfdienst. */
export function schalteRegel(id: string, aktiv: boolean): Promise<Regel> {
  return anfrage<Regel>(`/regeln/${id}`, mitKoerper("PATCH", { aktiv }));
}

/**
 * Die Werte einer Regel, als Ganzes: was fehlt oder leer ist, gilt mit der
 * Vorgabe. `{}` setzt alle zurück.
 */
export function stelleRegelEin(
  id: string,
  werte: Record<string, string>,
): Promise<Regel> {
  return anfrage<Regel>(`/regeln/${id}`, mitKoerper("PATCH", { werte }));
}

/**
 * Die Sätze, die später im Schreiben stehen.
 *
 * Leer heisst: der mitgelieferte Satz gilt — und eine spätere Korrektur am
 * Paragrafen kommt an. Deshalb wird die Vorgabe nie ins Feld geschrieben.
 */
export function formuliereRegel(
  id: string,
  saetze: { sachverhalt?: string; hinweis?: string },
): Promise<Regel> {
  return anfrage<Regel>(`/regeln/${id}`, mitKoerper("PATCH", saetze));
}

// ── Eine Staffel ändern ──────────────────────────────────────────────────

/** Nur die mitgeschickten Felder. Ausgelassene bleiben stehen. */
export function aendereStaffel(
  id: string,
  daten: Partial<Omit<Staffel, "id">>,
): Promise<Staffel> {
  return anfrage<Staffel>(`/staffeln/${id}`, mitKoerper("PATCH", daten));
}

export function loescheStaffel(id: string): Promise<void> {
  return anfrage<void>(`/staffeln/${id}`, { method: "DELETE" });
}

// ── Eine Entscheidung zurücknehmen ───────────────────────────────────────

/**
 * Der Befund ist danach wieder offen und das Spiel nicht mehr abgehakt.
 * Ist zu dem Befund schon ein Schreiben hinaus, antwortet das Backend mit
 * 409 — dann erst den Vorgang zurückholen.
 */
export function nimmEntscheidungZurueck(befundId: string): Promise<Befund> {
  return anfrage<Befund>(`/befunde/${befundId}/entscheidung`, { method: "DELETE" });
}

// ── Alle Befunde ─────────────────────────────────────────────────────────

export function ladeAlleBefunde(
  optionen: { staffelId?: string | undefined; nurOffen?: boolean } = {},
  signal?: AbortSignal,
): Promise<BefundZeile[]> {
  const teile = [];
  if (optionen.staffelId)
    teile.push(`staffel_id=${encodeURIComponent(optionen.staffelId)}`);
  if (optionen.nurOffen) teile.push("nur_offen=true");
  const frage = teile.length > 0 ? `?${teile.join("&")}` : "";
  return anfrage<BefundZeile[]>(`/befunde${frage}`, {}, signal);
}

// ── Aufträge: Prüflauf und Initialisierung ───────────────────────────────

export function ladeAuftraege(signal?: AbortSignal): Promise<AuftragZeile[]> {
  return anfrage<AuftragZeile[]>("/auftraege", {}, signal);
}

/** `null`, wenn keiner unterwegs ist — kein 404, das wird im Takt abgefragt. */
export function ladeOffenenAuftrag(signal?: AbortSignal): Promise<Auftrag | null> {
  return anfrage<Auftrag | null>("/auftraege/offen", {}, signal);
}

export function ladeAuftrag(id: string, signal?: AbortSignal): Promise<Auftrag> {
  return anfrage<Auftrag>(`/auftraege/${id}`, {}, signal);
}

/**
 * Fordert an — startet nicht. Gearbeitet wird im DFBnet-Dienst; solange der
 * nicht läuft, bleibt der Auftrag auf „angefordert" stehen.
 */
export function fordereAuftragAn(
  art: AuftragArt = "pruflauf",
  staffelId?: string,
): Promise<Auftrag> {
  return anfrage<Auftrag>(
    "/auftraege",
    mitKoerper("POST", { art, staffel_id: staffelId ?? null }),
  );
}

export function brichAuftragAb(id: string): Promise<Auftrag> {
  return anfrage<Auftrag>(
    `/auftraege/${id}/abschluss`,
    mitKoerper("POST", { zustand: "abgebrochen" }),
  );
}

// ── Übertragung nach DFBnet ──────────────────────────────────────────────

export function ladeUebertragung(signal?: AbortSignal): Promise<UebertragungStand> {
  return anfrage<UebertragungStand>("/uebertragungen", {}, signal);
}

/** Der eine Schalter, der entscheidet, ob draußen etwas passiert. */
export function setzeUebertragungPause(pausiert: boolean): Promise<UebertragungStand> {
  return anfrage<UebertragungStand>(
    "/uebertragungen/pause",
    mitKoerper("POST", { pausiert }),
  );
}

/** Ohne Kennung alle gescheiterten. */
export function wiederholeUebertragung(id?: string): Promise<UebertragungStand> {
  const frage = id ? `?uebertragung_id=${encodeURIComponent(id)}` : "";
  return anfrage<UebertragungStand>(`/uebertragungen/wiederholen${frage}`, {
    method: "POST",
  });
}

/** Der Staffelleiter hat den Bericht in DFBnet selbst geregelt. */
export function bestaetigeSelbstGeprueft(id: string): Promise<UebertragungStand> {
  return anfrage<UebertragungStand>(`/uebertragungen/${id}/selbst-geprueft`, {
    method: "POST",
  });
}

// ── Einrichtung ──────────────────────────────────────────────────────────

export function ladeEinrichtung(signal?: AbortSignal): Promise<Einrichtungsstand> {
  return anfrage<Einrichtungsstand>("/einrichtung", {}, signal);
}

// ── DFBnet-Zugang ────────────────────────────────────────────────────────

export function ladeZugang(signal?: AbortSignal): Promise<ZugangStand> {
  return anfrage<ZugangStand>("/zugang", {}, signal);
}

/** Das Passwort kommt hier nie zurück. */
export function speichereZugang(benutzer: string, passwort: string): Promise<void> {
  return anfrage<void>("/zugang", mitKoerper("PUT", { benutzer, passwort }));
}

export function loescheZugang(): Promise<void> {
  return anfrage<void>("/zugang", { method: "DELETE" });
}

// ── Ergebnisse: die Auswertung ───────────────────────────────────────────

/** Die Karten eines Spielers, nach Passnummer gezählt. */
export interface SpielerKarten {
  person: string;
  pass_nr: string;
  gelb: number;
  gelbrot: number;
  rot: number;
  /** Verwarnungen in der Meisterschaft seit der letzten Sperre (§ 58 SpO). */
  verwarnungen: number;
  /** Die nächste Gelbe sperrt. */
  vorwarnung: boolean;
}

/** Die erfassten Karten einer Mannschaft, die meisten zuerst. */
export interface MannschaftKarten {
  mannschaft: string;
  gelb: number;
  gelbrot: number;
  rot: number;
  /** Gespielte Spiele. Ausgefallene zählen nicht. */
  spiele: number;
  /** Gelb 1, Gelb-Rot 3, Rot 5 - weniger ist fairer. */
  fairness: number;
  spieler: SpielerKarten[];
}

export interface Kartenzahl {
  gelb: number;
  gelbrot: number;
  rot: number;
}

export interface Partie {
  datum: string;
  heim: string;
  gast: string;
  ergebnis: string;
}

/** Spiele, Tore und Karten - `mit_ergebnis` ohne die abgebrochenen. */
export interface SpieleZahlen extends Kartenzahl {
  spiele: number;
  mit_ergebnis: number;
  tore: number;
}

export interface Saison extends SpieleZahlen {
  heimsiege: number;
  remis: number;
  auswaertssiege: number;
  ohne_karte: number;
  torreichstes: Partie | null;
  hoechster_sieg: Partie | null;
  monate: (SpieleZahlen & { monat: string })[];
  abschnitte: (Kartenzahl & { wort: string })[];
  mannschaften: { mannschaft: string; spiele: number; tore: number; gegentore: number }[];
  staffeln: (SpieleZahlen & { staffel: string; befunde: number })[];
}

export function ladeSaison(staffelId?: string, signal?: AbortSignal): Promise<Saison> {
  const frage = staffelId ? `?staffel_id=${encodeURIComponent(staffelId)}` : "";
  return anfrage<Saison>(`/statistik/saison${frage}`, {}, signal);
}

export function ladeKartenstatistik(
  staffelId?: string,
  signal?: AbortSignal,
): Promise<MannschaftKarten[]> {
  const frage = staffelId ? `?staffel_id=${encodeURIComponent(staffelId)}` : "";
  return anfrage<MannschaftKarten[]>(`/statistik/karten${frage}`, {}, signal);
}

export function ladeErgebnisse(
  staffelId?: string,
  signal?: AbortSignal,
): Promise<Auswertung> {
  const frage = staffelId ? `?staffel_id=${encodeURIComponent(staffelId)}` : "";
  return anfrage<Auswertung>(`/ergebnisse${frage}`, {}, signal);
}

/**
 * Einen Sportgerichtsfall in DFBnet vormerken.
 *
 * **Das eröffnet ein Verfahren gegen eine benannte Person.** Deshalb ein
 * eigener Aufruf an einem eigenen Knopf — nie nebenbei beim Abhaken, anders
 * als die Prüferfreigabe.
 *
 * Vorgemerkt, nicht getan: angelegt wird es vom Prüfdienst, und der arbeitet
 * nur, wenn die Übertragung nicht pausiert ist.
 */
export function merkeFallAn(vorgangId: string): Promise<Uebertragung> {
  return anfrage<Uebertragung>(`/vorgaenge/${vorgangId}/fallanlage`, { method: "POST" });
}

/**
 * Die Fallanlage proben, ohne etwas anzulegen.
 *
 * Derselbe Weg bis vor das Speichern: Menü, Suche, Treffer, Formular, Felder.
 * **Ein Aktenzeichen ist dauerhaft** — wer die Anlage ausprobieren will, legt
 * sonst ein Verfahren gegen eine benannte Person an und löscht es nicht
 * wieder.
 */
export function probeFallanlage(vorgangId: string): Promise<Auftrag> {
  return anfrage<Auftrag>(`/vorgaenge/${vorgangId}/fallprobe`, { method: "POST" });
}

// ── Die Einsatzübersicht ─────────────────────────────────────────────────
//
// Wer aus einer Mannschaft wo wie oft gespielt hat — für das Sportgericht
// oder eine Mannschaft, die nachfragt. Selten gebraucht.

/** Um welche der beiden Mannschaften eines Spiels es geht. */
export type Seite = "heim" | "gast";

/** Dass es zu einer Mannschaft ein PDF gibt, und von wann. */
export interface Einsatzuebersicht {
  seite: Seite;
  mannschaft: string;
  erstellt: string;
}

export function ladeEinsatzuebersichten(
  spielId: string,
  signal?: AbortSignal,
): Promise<Einsatzuebersicht[]> {
  return anfrage<Einsatzuebersicht[]>(
    `/spiele/${spielId}/einsatzuebersichten`,
    {},
    signal,
  );
}

/** Fordert an. Gelesen und gedruckt wird im Prüfdienst. */
export function fordereEinsatzuebersichtAn(
  spielId: string,
  seite: Seite,
): Promise<Auftrag> {
  return anfrage<Auftrag>(`/spiele/${spielId}/einsatzuebersicht/${seite}`, {
    method: "POST",
  });
}

export function einsatzuebersichtAdresse(spielId: string, seite: Seite): string {
  return API.adresse(`/spiele/${spielId}/einsatzuebersicht/${seite}.pdf`);
}

// ── Das Vorschaufenster ──────────────────────────────────────────────────
//
// Der Prüfdienst fährt einen Browser in einem Container ohne Bildschirm. Ein
// sichtbares Chromium kann es dort nie geben, und auf Windows soll er nicht
// laufen müssen. Also schickt er Abbilder.

/** Welche Abbilder es zu einem Auftrag gibt. */
export interface Ansichten {
  arten: string[];
  /** Je Art, wann das Bild zuletzt ersetzt wurde. Neu laden nur, wenn sich das ändert. */
  stand?: Record<string, string>;
}

export function ladeAnsichten(
  auftragId: string,
  signal?: AbortSignal,
): Promise<Ansichten> {
  return anfrage<Ansichten>(`/auftraege/${auftragId}/ansichten`, {}, signal);
}

/**
 * Die Adresse eines Abbilds.
 *
 * Mit einem Zeitstempel daran: dieselbe Adresse liefert alle zwei Sekunden
 * ein anderes Bild, und ohne ihn zeigt mancher Browser trotz `no-store` das
 * alte weiter — eine Ansicht von vor zwei Minuten, die aussieht wie eine
 * aktuelle.
 */
export function ansichtAdresse(auftragId: string, art: string, stand: string): string {
  return API.adresse(
    `/auftraege/${auftragId}/ansicht/${art}?t=${encodeURIComponent(stand)}`,
  );
}

// ── Regeldateien ─────────────────────────────────────────────────────────
//
// Der Quelltext der Prüfungen. **Das ist ausführbarer Code** — er läuft im
// Prüfdienst. Schreiben darf nur ein Verwalter; das Gateway weist alles
// andere ab, und die Oberfläche zeigt die Knöpfe gar nicht erst.

/** Eine Regeldatei ohne Quelltext — für die Liste. */
export interface Regeldatei {
  id: string;
  name: string;
  aktiv: boolean;
  /** Wie viele Zeilen sie hat. Der Quelltext kommt erst beim Öffnen. */
  zeilen: number;
  geaendert: string | null;
}

export interface RegeldateiInhalt extends Regeldatei {
  inhalt: string;
}

export function ladeRegeldateien(signal?: AbortSignal): Promise<Regeldatei[]> {
  return anfrage<Regeldatei[]>("/regeldateien", {}, signal);
}

export function ladeRegeldatei(
  id: string,
  signal?: AbortSignal,
): Promise<RegeldateiInhalt> {
  return anfrage<RegeldateiInhalt>(`/regeldateien/${id}`, {}, signal);
}

/**
 * Eine Regeldatei anlegen oder überschreiben — am Dateinamen erkannt.
 *
 * Der Name wird zu einem Pfad im Ordner des Prüfdienstes; erlaubt sind nur
 * Ziffern, Buchstaben, Unterstrich und `.py`.
 */
export function speichereRegeldatei(
  name: string,
  inhalt: string,
  aktiv = true,
): Promise<Regeldatei> {
  return anfrage<Regeldatei>("/regeldateien", mitKoerper("PUT", { name, inhalt, aktiv }));
}

export function aendereRegeldatei(
  id: string,
  felder: { inhalt?: string; aktiv?: boolean },
): Promise<Regeldatei> {
  return anfrage<Regeldatei>(`/regeldateien/${id}`, mitKoerper("PATCH", felder));
}

export function entferneRegeldatei(id: string): Promise<void> {
  return anfrage<void>(`/regeldateien/${id}`, { method: "DELETE" });
}
