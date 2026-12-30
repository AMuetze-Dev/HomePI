import { schnittstelle } from "../../api/schnittstelle";
import type { OeffentlicheFrage } from "../quiz/api";

/**
 * Zugriff auf das eigene Backend.
 *
 * Der Platz am Tisch ist ein httponly-Cookie, das der Browser selbst
 * mitschickt - diese Datei sieht es nie. Was verdeckt ist (die eigenen
 * Schiffe), schickt der Server nur dem Gerät mit dem passenden Cookie; die
 * Oberfläche hat nichts, was sie verstecken müsste.
 */
const { anfrage, sende, adresse } = schnittstelle("/spiele");

/** Wie viele gegen wen - die erste Ebene der Übersicht. */
export type Modus = "einzel" | "duell" | "gemeinsam" | "teams";
/** Welche Art Spiel - die zweite Ebene. */
export type Familie = "brett" | "karten" | "raten";

/** Wie schwer ein Rätsel ist, das der Computer legt. */
export type Stufe = "leicht" | "mittel" | "schwer";

export interface StufeInfo {
  wert: Stufe;
  /** Was die Stufe ausmacht, in einem Satz. */
  text: string;
}

export interface SpielInfo {
  kennung: string;
  titel: string;
  beschreibung: string;
  /** Die Spielanleitung hinter dem i: worum es geht ... */
  ziel: string;
  /** ... und wie gespielt wird. */
  ablauf: string[];
  /** Zusammen gegen das Rätsel statt gegeneinander. */
  gemeinsam: boolean;
  modus: Modus;
  familie: Familie;
  /** Dasselbe Rätsel für beide, jeden Tag ein neues - steht zuerst. */
  tagesgebunden?: boolean;
  /** Leicht, mittel, schwer - fehlt, wo es nichts einzustellen gibt. */
  stufen?: StufeInfo[];
}

export interface Sitz {
  nummer: number;
  name: string | null;
  verbunden: boolean;
}

export interface Ergebnis {
  /** 1 oder 2 - bei 2 gegen 2 das Team; `null` ist unentschieden. */
  gewinner: number | null;
  grund: string;
  /** Zusammen gespielt - dann zählt nur, ob es geschafft ist. */
  gemeinsam: boolean;
  geschafft: boolean;
}

export interface Bilanz {
  siege: number[];
  remis: number;
  partien: number;
}

// ------------------------------------------------------ Schiffe versenken

export type Schussergebnis = "wasser" | "treffer" | "versenkt";

export interface SchiffSicht {
  name: string;
  laenge: number;
  x: number;
  y: number;
  waagrecht: boolean;
}

export interface SchussSicht {
  x: number;
  y: number;
  ergebnis: Schussergebnis;
}

export interface FeldSicht {
  schiffe: SchiffSicht[];
  schuesse: SchussSicht[];
}

export interface FlottenEintrag {
  name: string;
  laenge: number;
  versenkt: boolean;
  /** Nur für die eigene Flotte beim Aufstellen. */
  gesetzt: boolean | null;
}

export interface SchiffeSicht {
  spiel: "schiffe";
  phase: "aufstellen" | "gefecht" | "ende";
  groesse: number;
  /** `felder[0]` gehört Spieler 1, `felder[1]` Spieler 2. */
  felder: FeldSicht[];
  flotten: FlottenEintrag[][];
  bereit: boolean[];
  dran: number | null;
  letzter_schuss: { sitz: number; x: number; y: number; ergebnis: Schussergebnis } | null;
}

// ------------------------------------------------------------ Vier gewinnt

export interface VierSicht {
  spiel: "vier";
  breite: number;
  hoehe: number;
  /** Zeile 0 ist oben; 0 = leer, sonst der Platz. */
  brett: number[][];
  dran: number | null;
  letzter: number[] | null;
  /** Die Siegerreihe als [x, y]. */
  gewinnreihe: number[][];
}

// ------------------------------------------------------------------ Schach

export interface SchachSicht {
  spiel: "schach";
  /** 64 Felder, a1 zuerst: "wK", "bP" oder leer. */
  felder: string[];
  /** Der Platz, der Weiß spielt. */
  weiss: number;
  dran: number | null;
  schach: boolean;
  /** Der letzte Zug als zwei Feldnamen, etwa ["e2", "e4"]. */
  letzter: string[] | null;
  /** Nur für den, der dran ist: von welchem Feld wohin es geht. */
  zuege: Record<string, string[]>;
  geschlagen: string[];
  notation: string[];
  remis_angeboten: number | null;
}

// ------------------------------------------------------------------- Halma

export interface HalmaSicht {
  spiel: "halma";
  /** [Spalte 0-24, Zeile 0-16] je Loch; Spieler 1 sitzt unten. */
  orte: [number, number][];
  /** Je Loch: 0 frei, sonst der Platz. */
  steine: number[];
  /** Wessen Startlager ein Loch ist - das Ziel des anderen. */
  lager: number[];
  dran: number | null;
  /** Der Weg des letzten Zugs: Start, Sprungpunkte, Ziel. */
  letzter: number[] | null;
  /** Nur für den, der dran ist: jeder bewegliche Stein mit seinen Zielen. */
  zuege: { von: number; nach: number[] }[];
  im_ziel: number[];
  zugzahl: number;
}

// ------------------------------------------------------------------- Mühle

export interface MuehleSicht {
  spiel: "muehle";
  /** [Spalte, Zeile] je Punkt im Raster 7 x 7, Zeile 0 oben. */
  orte: [number, number][];
  /** "a7" bis "g1". */
  namen: string[];
  /** Je Punkt: 0 frei, sonst der Platz. */
  steine: number[];
  dran: number | null;
  /** Nur für den, der dran ist. */
  aktion: "setzen" | "ziehen" | "schlagen" | null;
  /** Beim Setzen die freien Punkte, beim Schlagen die nehmbaren Steine. */
  ziele: number[];
  zuege: { von: number; nach: number[] }[];
  zu_setzen: number[];
  auf_dem_brett: number[];
  springen: boolean[];
  muss_schlagen: boolean;
  letzter: number[] | null;
  geschlagen: number | null;
  muehle: number[];
}

// ------------------------------------------------------------------- Dame

export interface DameStein {
  feld: number;
  sitz: number;
  dame: boolean;
}

export interface DameSicht {
  spiel: "dame";
  steine: DameStein[];
  dran: number | null;
  /** Jeder erlaubte Weg, Feld für Feld - nur für den, der dran ist. */
  zuege: number[][];
  schlagzwang: boolean;
  letzter: number[] | null;
  geschlagen: number[];
  anzahl: number[];
}

// ---------------------------------------------------------------- Reversi

export interface ReversiSicht {
  spiel: "reversi";
  brett: number[];
  dran: number | null;
  ziele: number[];
  letzter: number | null;
  gedreht: number[];
  ausgesetzt: number | null;
  zaehler: number[];
}

// ----------------------------------------------------- Fünf in einer Reihe

export interface FuenfSicht {
  spiel: "fuenf";
  groesse: number;
  brett: number[];
  dran: number | null;
  letzter: number | null;
  reihe: number[];
}

// ----------------------------------------------------------- Käsekästchen

export interface KaeseSicht {
  spiel: "kaese";
  kaestchen_zahl: number;
  /** `waagrecht[y][x]`: Strich von Punkt (x, y) nach (x + 1, y). */
  waagrecht: number[][];
  /** `senkrecht[y][x]`: Strich von Punkt (x, y) nach (x, y + 1). */
  senkrecht: number[][];
  kaestchen: number[][];
  dran: number | null;
  letzter: ["h" | "v", number, number] | null;
  punkte: number[];
}

// ----------------------------------------------------------------- Kalaha

export interface KalahaSicht {
  spiel: "kalaha";
  /** `mulden[p][i]`: Mulde i von Platz p + 1, von links aus seiner Sicht. */
  mulden: number[][];
  speicher: number[];
  dran: number | null;
  letzter: number[] | null;
  nochmal: boolean;
  gefangen: number;
}

// ------------------------------------------------------------ Codeknacker

export interface Versuch {
  code: number[];
  schwarz: number;
  weiss: number;
}

export interface CodeSicht {
  spiel: "code";
  farben: number;
  laenge: number;
  phase: "verstecken" | "raten" | "ende";
  eigener_code: number[] | null;
  /** Je Platz der Code - nur der eigene, am Ende beide. */
  codes: (number[] | null)[];
  versteckt: boolean[];
  /** `versuche[p]`: was Platz p + 1 auf den Code des anderen geraten hat. */
  versuche: Versuch[][];
  grenze: number;
  am_zug: number[];
}

// ---------------------------------------------------------- Nebelschlacht

export interface NebelFigur {
  feld: number;
  sitz: number;
  /** `null`: verdeckt. 0 ist die Krone. */
  staerke: number | null;
  enttarnt: boolean;
}

export interface NebelSicht {
  spiel: "nebel";
  breite: number;
  hoehe: number;
  phase: "aufstellen" | "gefecht" | "ende";
  figuren: NebelFigur[];
  bereit: boolean[];
  dran: number | null;
  zuege: { von: number; nach: number[] }[];
  reihen: number[];
  letzter: number[] | null;
  kampf: {
    angreifer: number;
    verteidiger: number;
    sitz: number;
    ausgang: "angreifer" | "verteidiger" | "beide" | "krone";
  } | null;
  gefallen: number[][];
}

// ------------------------------------------------------------- Backgammon

export type BackgammonOrt = number | "bar" | "aus";

export interface BackgammonSicht {
  spiel: "backgammon";
  /** Positiv: Steine von Platz 1, negativ: von Platz 2. Index 0 ist Zunge 1 von Platz 1. */
  brett: number[];
  bar: number[];
  ab: number[];
  dran: number | null;
  wurf: number[];
  wuerfel: number[];
  zuege: { von: number | "bar"; nach: (number | "aus")[] }[];
  letzte: BackgammonOrt[][];
  verfallen: number[];
}

// ------------------------------------------------------ Gemeinsame Rätsel

export interface SudokuSicht {
  spiel: "sudoku";
  vorgabe: number[];
  eintraege: number[];
  /** Wer zuletzt in das Feld geschrieben hat: 1, 2 oder 0. */
  von: number[];
  notizen: number[][];
  /** Felder, deren Zahl in Zeile, Spalte oder Block doppelt vorkommt. */
  konflikte: number[];
  /** Was beim Prüfen falsch war. */
  markiert: number[];
  pruefungen: number;
  offen: number;
  loesung: number[] | null;
}

export type TatortDing = "stuhl" | "bett" | "teppich" | "tisch" | "pflanze" | "regal";

export interface TatortSicht {
  spiel: "tatort";
  groesse: number;
  personen: string[];
  opfer: number;
  /** Je Feld die Nummer seines Raums. */
  raeume: number[];
  raumnamen: string[];
  dinge: (TatortDing | null)[];
  hinweise: string[];
  abgehakt: number[];
  /** Je Person das Feld, auf das ihr sie gestellt habt. */
  platz: (number | null)[];
  kreuze: number[];
  /** Bleistift: [Feld, Person] - wer hier gewesen sein könnte. */
  notizen: number[][];
  angeklagt: number[];
  versuche: number;
  loesung: number[] | null;
  taeter: number | null;
}

export interface KreuzWort {
  nummer: number;
  x: number;
  y: number;
  richtung: "waagrecht" | "senkrecht";
  laenge: number;
  /** Wer den Hinweis hat. */
  sitz: number;
  hinweis: string | null;
  richtig: boolean;
}

export interface KreuzSicht {
  spiel: "kreuzwort";
  breite: number;
  hoehe: number;
  /** `null` ist ein schwarzes Feld, `""` ein leeres. */
  felder: (string | null)[];
  von: number[];
  woerter: KreuzWort[];
  loesung: (string | null)[] | null;
}

export type PokerFeld =
  | "einer"
  | "zweier"
  | "dreier"
  | "vierer"
  | "fuenfer"
  | "sechser"
  | "dreierpasch"
  | "viererpasch"
  | "fullhouse"
  | "kleine"
  | "grosse"
  | "poker"
  | "chance";

export interface PokerSicht {
  spiel: "wuerfelpoker";
  wuerfel: number[];
  gehalten: boolean[];
  /** Wie oft der, der dran ist, schon gewürfelt hat. */
  wurf: number;
  wuerfe: number;
  dran: number | null;
  bloecke: Record<PokerFeld, number | null>[];
  /** Was der aktuelle Wurf in jedem freien Feld brächte. */
  moeglich: Partial<Record<PokerFeld, number>>;
  oben: number[];
  bonus: number[];
  summen: number[];
  letzter: [number, PokerFeld, number] | null;
}

export interface HexSicht {
  spiel: "hex";
  groesse: number;
  brett: number[];
  dran: number | null;
  letzter: number | null;
  darf_tauschen: boolean;
  getauscht: boolean;
  /** Die siegreiche Kette. */
  weg: number[];
}

export interface GoSicht {
  spiel: "go";
  groesse: number;
  komi: number;
  brett: number[];
  /** Welcher Platz Schwarz spielt. */
  schwarz: number;
  dran: number | null;
  letzter: number | null;
  gepasst: number;
  gefangen: number[];
  gebiet: number[] | null;
  punkte: number[] | null;
}

export interface MauSicht {
  spiel: "maumau";
  /** Die eigene Hand; die Tafel bekommt keine. */
  hand: string[] | null;
  spielbar: string[];
  karten: number[];
  oben: string;
  wunsch: string | null;
  strafe: number;
  stapel: number;
  dran: number | null;
  gezogen: boolean;
  letztes: [number, string] | null;
}

export interface SchwimmSicht {
  spiel: "schwimmen";
  /** Je Platz die Hand - die eigene immer, beide erst bei der Auswertung. */
  haende: (string[] | null)[];
  werte: (number | null)[];
  mitte: string[];
  stapel: number;
  dran: number | null;
  phase: "runde" | "auswertung";
  runde: number;
  leben: number[];
  geklopft: number | null;
  geschoben: number;
  verlierer: number | null;
  grund: string | null;
  letztes: [number, string] | null;
}

export interface SechsSicht {
  spiel: "sechsundsechzig";
  hand: string[] | null;
  spielbar: string[];
  darf_tauschen: boolean;
  karten: number[];
  talon: number;
  trumpfkarte: string | null;
  trumpf: string;
  stich: [number, string][];
  letzter_stich: [number, string][] | null;
  stichsieger: number | null;
  punkte: number[];
  stiche: number[];
  meldungen: [number, string, number][];
  spielpunkte: number[];
  dran: number | null;
  phase: "spiel" | "auswertung";
  runde: number;
  rundensieger: number | null;
  gewinn: number;
  grund: string | null;
}

export interface Meldung {
  art: "satz" | "folge";
  karten: string[];
  start: number;
}

export interface RommeSicht {
  spiel: "romme";
  hand: string[] | null;
  karten: number[];
  tisch: Meldung[];
  ablage: string | null;
  stapel: number;
  draussen: boolean[];
  dran: number | null;
  schritt: "ziehen" | "handeln";
  erstauslage: number;
  letztes: [number, string] | null;
  /** Am Ende: die Hand des Verlierers. */
  rest: string[] | null;
}

export type Wertung = "richtig" | "anderswo" | "nicht";

export interface WortVersuch {
  wort: string;
  wertung: Wertung[];
}

export interface WortSicht {
  spiel: "wortduell";
  laenge: number;
  phase: "verstecken" | "raten" | "ende";
  /** Nur das eigene Wort - am Ende beide. */
  woerter: (string | null)[];
  versteckt: boolean[];
  versuche: WortVersuch[][];
  grenze: number;
  am_zug: number[];
}

export interface KennenSicht {
  spiel: "kennen";
  runde: number;
  runden: number;
  frage: string;
  optionen: string[];
  phase: "fragen" | "aufgedeckt";
  beantwortet: boolean[];
  /** Je Platz [eigene Antwort, Tipp] - die eigene sofort, beide nach dem Aufdecken. */
  antworten: ([number, number] | null)[];
  punkte: number[];
  /** Je Platz, wessen Antwort er tippt. */
  partner: number[];
}

export interface BombenModul {
  art: "draehte" | "wort" | "schalter";
  geloest: boolean;
  draehte: string[] | null;
  geschnitten: number[] | null;
  wort: string | null;
  lampe: string | null;
  stellung: boolean[] | null;
}

export interface Handbuch {
  draehte: [number, string[]][];
  woerter: [string, number][];
  schalter: { lampe: string; gerade: boolean[]; ungerade: boolean[] }[];
}

export interface BombenSicht {
  spiel: "entschaerfen";
  rolle: "geraet" | "handbuch" | null;
  geraet: number;
  seriennummer: string | null;
  module: BombenModul[];
  handbuch: Handbuch | null;
  fehler: number;
  fehler_max: number;
  /** ISO-Zeitpunkt, an dem die Uhr abläuft - null vor dem Start. */
  frist: string | null;
  sekunden: number;
  ende: "entschaerft" | "explodiert" | "aufgeloest" | null;
  loesung: string[] | null;
}

// ------------------------------------------------------------- Kunterbunt

export interface BuntSicht {
  spiel: "kunterbunt";
  /** Die eigene Hand; die Tafel und Zuschauer bekommen `null`. */
  hand: string[] | null;
  spielbar: string[];
  karten: number[];
  oben: string;
  /** Die geltende Farbe - nach einer bunten Karte die gewünschte. */
  farbe: string;
  strafe: number;
  stapel: number;
  dran: number | null;
  hat_gezogen: boolean;
  /** Die gerade gezogene Karte - nur für den, der sie gezogen hat. */
  gezogen: string | null;
  gerufen: boolean[];
  /** Hat der andere eine Karte und nicht gerufen? */
  erwischbar: boolean;
  letztes: [number, string] | null;
}

// ------------------------------------------------------------- Expedition

export interface ExpSicht {
  spiel: "expedition";
  hand: string[] | null;
  legbar: string[];
  karten: number[];
  /** Je Spieler: Farbe → gelegte Karten. */
  expeditionen: Record<string, string[]>[];
  /** Je Farbe nur die oberste Karte (oder nichts). */
  ablagen: Record<string, string[]>;
  stapel: number;
  punkte: number[];
  dran: number | null;
  phase: "legen" | "ziehen";
  abgelegt: string | null;
  letztes: [number, string] | null;
}

// ------------------------------------------------------------ Grenzsteine

export interface GrenzStein {
  /** `seiten[0]` gehört Platz 1. */
  seiten: string[][];
  besitzer: number | null;
  zuerst_voll: number | null;
}

export interface GrenzSicht {
  spiel: "grenzsteine";
  hand: string[] | null;
  karten: number[];
  steine: GrenzStein[];
  /** Welche Steine der eigene Platz jetzt schon beanspruchen kann. */
  beweisbar: boolean[];
  stapel: number;
  dran: number | null;
  letztes: [number, string] | null;
}

// --------------------------------------------------------------- Wettlauf

export interface RennSicht {
  spiel: "sudokurennen";
  vorgabe: number[];
  /** Nur die eigenen Einträge. */
  eintraege: number[];
  /** Je Platz: wie viele Felder gefüllt. */
  fortschritt: number[];
  offen: number;
  konflikte: number[];
  loesung: number[] | null;
}

export interface WortRennSicht {
  spiel: "wortrennen";
  laenge: number;
  hoechstens: number;
  /** Die eigenen Versuche - die des anderen erst am Ende. */
  versuche: WortVersuch[][];
  anzahl: number[];
  erraten: number[];
  fertig: boolean[];
  wort: string | null;
  /** Das Tageswort: für alle Tische am selben Tag gleich. */
  tageswort: boolean;
}

// -------------------------------------------------------------- Blindflug

export interface Wissen {
  farbe: string | null;
  zahl: number | null;
  nicht_farben: string[];
  nicht_zahlen: number[];
}

export interface Handkarte {
  id: string;
  /** Die eigenen Karten kommen ohne Wert - nur der Partner sieht sie. */
  karte: string | null;
  wissen: Wissen;
  markiert: boolean;
}

export interface FlugSicht {
  spiel: "blindflug";
  eigene: Handkarte[];
  partner: Handkarte[];
  /** Farbe → höchste gelegte Zahl. */
  reihen: Record<string, number>;
  ablage: string[];
  hinweise: number;
  blitze: number;
  stapel: number;
  dran: number | null;
  rest_zuege: number | null;
  punkte: number;
  letztes: [number, string] | null;
}

// ----------------------------------------------------------- Stichauftrag

export interface Auftrag {
  karte: string;
  sitz: number;
  erledigt: boolean;
}

export interface StichMeldung {
  karte: string;
  art: "hoechste" | "niedrigste" | "einzige";
}

export interface StichSicht {
  spiel: "stichauftrag";
  hand: string[] | null;
  spielbar: string[];
  karten: number[];
  phase: "stufe" | "auftraege" | "spiel";
  angebot: string[];
  auftraege: Auftrag[];
  stich: [number, string][];
  letzter_stich: [number, string][];
  stiche: number[];
  meldungen: (StichMeldung | null)[];
  kommandant: number;
  dran: number | null;
  letztes: [number, string] | null;
}

// ---------------------------------------------------------- Allein-Fassung

/** Ein Rätsel, das es schon gibt, allein gespielt - immer als Platz 1. */
export interface AlleinSicht {
  spiel: "allein";
  innen: PartieSicht;
}

// ------------------------------------------------------------ Tandemschach

export interface TandemBrettSicht {
  felder: string[];
  schach: boolean;
  letzter: string[] | null;
  notation: string[];
  /** Wer hier Weiß und wer Schwarz spielt. */
  weiss: number;
  schwarz: number;
}

export interface TandemSicht {
  spiel: "tandem";
  bretter: TandemBrettSicht[];
  /** Das Brett, an dem dieser Platz spielt - die Tafel hat keins. */
  eigenes: number | null;
  weiss: boolean | null;
  /** Wer gerade zieht - auf jedem Brett einer. */
  dran: number[];
  /** Je Platz die Reserve als Figurcodes ("bN"). */
  reserven: string[][];
  /** Die eigene Reserve, deutsch abgekürzt (D, T, L, S, B). */
  reserve: string[];
  zuege: Record<string, string[]>;
  /** Welche Figur (deutsch abgekürzt) sich wohin setzen lässt. */
  setzbar: Record<string, string[]>;
}

/** Ein Duell zu viert: jedes Team ist dort ein Spieler, im Team wird abwechselnd gezogen. */
export interface TeamBrettSicht {
  spiel: "teambrett";
  /** Die Sicht des Duells - mit dem eigenen Team als Spieler. */
  innen: PartieSicht;
  team: number | null;
  /** Wer gerade zieht - ein Platz, kein Team. */
  zieher: number | null;
}

/** Was am Tisch laufen kann: ein Spiel, oder ein Rahmen um eines. */
/**
 * Spiel des Tages: dasselbe Rätsel für beide, jeder spielt sein eigenes,
 * wann er will. Weniger Züge gewinnen, bei gleich vielen die kürzere Zeit.
 */
export interface TagesSicht {
  spiel: "tagesduell";
  kennung: string;
  /** Die eigene Sicht des Rätsels - erst nach dem Los, nie die des anderen. */
  innen: PartieSicht | AlleinSicht | null;
  /** Wann die eigene Uhr anlief. */
  start: string | null;
  gestartet: boolean[];
  fertig: boolean[];
  geschafft: (boolean | null)[];
  /** Sekunden ab Los, sobald einer fertig ist. */
  dauer: (number | null)[];
  zuege: (number | null)[];
}

export type Tischsicht = PartieSicht | AlleinSicht | TeamBrettSicht | TagesSicht;

// ----------------------------------------------------------------- Memory

export interface MemorySicht {
  spiel: "memory";
  spalten: number;
  /** Die Nummer des Bildes, wo es zu sehen ist - sonst `null` (verdeckt). */
  karten: (number | null)[];
  /** Wer das Paar gefunden hat; 0 heißt: liegt noch. */
  besitzer: number[];
  /** Gerade aufgedeckt - eine Karte, oder zwei, die nicht passten. */
  offen: number[];
  dran: number | null;
  /** Gefundene Paare von Platz 1 und 2. */
  paare: number[];
  zuege: number;
  allein: boolean;
}

// ----------------------------------------------------------------- Allein

export interface MinenSicht {
  spiel: "minenfeld";
  seite: number;
  minen: number;
  spieler: number;
  /** "" verdeckt, "F" Fahne, "0"-"8" offen, "*" Mine, "X" die getroffene. */
  felder: string[];
  fahnen: number;
  offen: number;
}

export interface PatienceSicht {
  spiel: "patience";
  spieler: number;
  stapel: number;
  /** Die obersten drei, die letzte liegt oben. */
  abfall: string[];
  /** `null` ist eine verdeckte Karte. */
  reihen: (string | null)[][];
  ziele: Record<string, string[]>;
  zuege: number;
  abgelegt: number;
  /** Zu zweit: wer gerade legt. Allein `null`. */
  dran?: number | null;
}

/** Pyramide: Paare zu 13 abräumen. */
export interface PyramidenSicht {
  spiel: "pyramide";
  spieler: number;
  /** 28 Plätze, Spitze zuerst. `null`: schon weg. */
  pyramide: (string | null)[];
  /** Welche Plätze frei liegen. */
  frei: number[];
  stapel: number;
  abfall: string | null;
  durchgang: number;
  durchgaenge: number;
  zuege: number;
  uebrig: number;
}

/** Freie Zellen: acht offene Spalten, vier Zellen zum Parken. */
export interface ZellenSicht {
  spiel: "freiezellen";
  spieler: number;
  spalten: string[][];
  zellen: (string | null)[];
  ziele: Record<string, string[]>;
  zuege: number;
  abgelegt: number;
}

/** Nonogramm: Zahlen am Rand, ein Bild zum Ausmalen. */
export interface NonoSicht {
  spiel: "nonogramm";
  /** Zu zweit `null` - dann malen beide. */
  spieler: number | null;
  breite: number;
  hoehe: number;
  zeilen: number[][];
  spalten: number[][];
  /** 0 leer, 1 gefüllt, 2 als leer markiert. */
  felder: number[];
  zeilen_fertig: boolean[];
  spalten_fertig: boolean[];
  /** Erst nach dem Aufgeben: das ganze Bild. */
  aufgeloest: number[] | null;
}

/** Steckbrett: 7 mal 7 Felder, nur das Kreuz zählt. */
export interface SteckSicht {
  spiel: "steckbrett";
  spieler: number;
  stifte: boolean[];
  loecher: boolean[];
  /** Je Stift (Feldnummer als Schlüssel), wohin er springen kann. */
  spruenge: Record<string, number[]>;
  uebrig: number;
  letzter: number[] | null;
}

/** Schiebepuzzle: 0 ist die Lücke. */
export interface SchiebeSicht {
  spiel: "schiebepuzzle";
  spieler: number;
  seite: number;
  felder: number[];
  schiebbar: number[];
  zuege: number;
  richtig: number;
}

/** Lotse: einer steuert blind, der andere sieht die Riffe. */
export interface LotsenSicht {
  spiel: "lotse";
  rolle: "steuer" | "lotse" | null;
  steuer: number;
  lotse: number;
  breite: number;
  /** Für den Lotsen alle, sonst nur die schon getroffenen. */
  riffe: number[];
  boot: number;
  hafen: number;
  spur: number[];
  schrammen: number;
  schrammen_max: number;
  zuege: number;
  /** Das letzte Zeichen des Lotsen und eine laufende Nummer. */
  zeichen: [string, number] | null;
}

/** Flucht: das Wasser steigt, beide müssen zum Turm. */
export interface FluchtSicht {
  spiel: "flucht";
  breite: number;
  felder: ("land" | "nass" | "wasser" | "damm" | "turm")[];
  figuren: number[];
  turm: number;
  dran: number | null;
  aktionen: number;
  aktionen_max: number;
  saecke: number[];
  gerettet: boolean[];
  runde: number;
}

/** Begriffe und Zeichnen: einer erklärt oder malt, sein Partner rät. */
export interface RateSicht {
  spiel: "begriffe" | "zeichnen";
  /** null: die Tafel. */
  rolle: "erklaeren" | "raten" | "zuschauen" | null;
  erklaerer: number;
  partner: number;
  /** Nur für den Erklärer und die, die aufpassen - nie für die Tafel. */
  begriff: string | null;
  phase: "bereit" | "laeuft";
  frist: string | null;
  sekunden: number;
  punkte: number[];
  runde: number;
  runden: number;
  diese_runde: [string, boolean][];
  zuletzt: [string, boolean][];
  /** Striche, Punkte von 0 bis 1000. */
  striche: [number, number][][];
  team: number | null;
  gemeinsam: boolean;
}

// ---------------------------------------------------------------- 2 gegen 2

/** Whist: vier Spieler, zwei Teams, dreizehn Stiche. */
export interface WhistSicht {
  spiel: "whist";
  hand: string[] | null;
  spielbar: string[];
  karten: number[];
  /** Der laufende Stich: [Platz, Karte]. */
  stich: [number, string][];
  letzter_stich: [number, string][] | null;
  letzter_sieger: number | null;
  trumpf: string;
  trumpfkarte: string;
  /** Stiche dieser Runde je Team. */
  stiche: number[];
  punkte: number[];
  ziel: number;
  dran: number | null;
  vorhand: number;
  phase: "spiel" | "auswertung";
  runde: number;
  team: number | null;
}

export interface TeamSchiffeSicht {
  spiel: "teamschiffe";
  /** Wie im Duell - mit dem Team als Spieler. */
  schiffe: SchiffeSicht;
  team: number | null;
  /** Der Platz, der gerade schießt. */
  schuetze: number | null;
}

export type BJStatus = "setzt" | "spielt" | "steht" | "ueber" | "blackjack";

export interface BJSicht {
  spiel: "blackjack";
  /** Die zweite Karte der Bank ist `null`, solange gespielt wird. */
  bank: (string | null)[];
  bank_wert: number | null;
  haende: string[][];
  werte: number[];
  einsatz: number[];
  status: BJStatus[];
  chips: number[];
  gewinn: number[];
  phase: "setzen" | "spielen" | "auswertung";
  runde: number;
  runden: number;
  /** Die Einsätze, die dieses Gerät setzen kann. */
  einsaetze: number[];
  am_zug: number[];
  darf_doppeln: boolean;
}

export interface HoldemAusgang {
  gewinner: number | null;
  pott: number;
  /** Aufgedeckt - beim Aussteigen zeigt der Sieger nichts. */
  gezeigt: boolean;
  haende: string[];
  grund: string;
}

export interface HoldemSicht {
  spiel: "poker";
  /** Je Platz zwei Karten; die des anderen sind `null`, bis aufgedeckt wird. */
  haende: (string | null)[][];
  board: string[];
  stapel_chips: number[];
  setzt: number[];
  pott: number;
  strasse: "preflop" | "flop" | "turn" | "river" | "aus";
  knopf: number;
  blinds: number[];
  hand: number;
  haende_max: number;
  aktion: string[];
  am_zug: number[];
  meine_hand: string | null;
  zu_zahlen: number;
  min_auf: number;
  max_auf: number;
  ausgang: HoldemAusgang | null;
}

export type Richtung = "hoeher" | "tiefer";

export interface HTSicht {
  spiel: "hoehertiefer";
  offen: string;
  punkte: number[];
  runde: number;
  runden: number;
  getippt: boolean[];
  mein_tipp: Richtung | null;
  letzte: { vorher: string; karte: string; tipps: Richtung[]; richtig: boolean[] } | null;
  am_zug: number[];
}

export interface QuizTagRueckblick {
  frage: OeffentlicheFrage;
  meine: string;
  /** `null` bei der Schätzung, solange der andere nicht fertig ist. */
  richtig: boolean | null;
  andere: string | null;
  andere_richtig: boolean | null;
}

export interface QuizTagSicht {
  spiel: "quiztag";
  quelle: "ki" | "vorrat";
  anzahl: number;
  stand: ("offen" | "laeuft" | "fertig")[];
  start: string | null;
  dauer: (number | null)[];
  /** Die offene Frage - genau in der Form einer Quizfrage. */
  frage: OeffentlicheFrage | null;
  punkte: number[] | null;
  auswertung: QuizTagRueckblick[];
  am_zug: number[];
}

/** Wer etwas getan hat und was - die Zeile unter dem Spiel. */
export type Letztes = [number, string] | null;

export interface SeilAufgabe {
  text: string;
  sicherung: boolean;
  wuerfel: (number | null)[];
  erfuellt: boolean | null;
}

export interface SeilSicht {
  spiel: "seilschaft";
  etappe: number;
  etappen: number;
  abschnitt: string;
  hoehe: number;
  ziel: number;
  seile: number;
  haken: number;
  aufgaben: SeilAufgabe[];
  meine: (number | null)[] | null;
  offen: number[];
  dran: number | null;
  phase: "legen" | "auswertung";
  letztes: { wer: number | null; satz: string } | null;
  am_zug: number[];
}

export interface TaktSicht {
  spiel: "gleichtakt";
  stufe: number;
  stufen: number;
  leben: number;
  meine: number[] | null;
  karten: number[];
  ablage: number[];
  bereit: boolean[];
  phase: "bereit" | "spielen";
  fehler: { wer: number; karte: number; verworfen: number[] } | null;
  geschafft: number | null;
  am_zug: number[];
}

export interface MaexAufgedeckt {
  ansager: number;
  ansage: number;
  wurf: number[] | null;
  verlierer: number;
  leben: number;
  grund: string;
}

export interface MaexSicht {
  spiel: "maexchen";
  leben: number[];
  dran: number | null;
  phase: "ansagen" | "entscheiden";
  ansage: number | null;
  ansager: number | null;
  mein_wurf: number[] | null;
  moeglich: number[];
  letzte: MaexAufgedeckt | null;
  am_zug: number[];
}

export interface SchockHand {
  wuerfel: number[];
  wuerfe: number;
}

export interface SchockSicht {
  spiel: "schocken";
  mitte: number;
  deckel: number[];
  vorlage: number;
  dran: number | null;
  wuerfel: number[];
  wuerfe: number;
  grenze: number;
  name: string | null;
  erste: SchockHand | null;
  erste_name: string | null;
  letzte: {
    haende: SchockHand[];
    namen: string[];
    gewinner: number;
    deckel: number;
  } | null;
  am_zug: number[];
}

export interface ZankSicht {
  spiel: "zankstapel";
  hand: string[] | null;
  karten: number[];
  vorrat_oben: (string | null)[];
  vorrat: number[];
  ablagen: { oben: string | null; anzahl: number }[][];
  bau: { oben: string | null; wert: number }[];
  stapel: number;
  dran: number | null;
  letztes: Letztes;
  am_zug: number[];
}

export type Ware = "safran" | "seide" | "tee" | "salz" | "wolle";

export interface BasarSicht {
  spiel: "basar";
  markt: Ware[];
  hand: Ware[] | null;
  karten: number[];
  muenzen: number[];
  preise: Record<Ware, number[]>;
  stapel: number;
  dran: number | null;
  letztes: Letztes;
  am_zug: number[];
}

export interface StadtZelle {
  wort: string;
  punkte: number;
  gestrichen: boolean;
  falsch: boolean;
}

export interface StadtSicht {
  spiel: "stadtland";
  plaetze: number;
  kategorien: string[];
  buchstabe: string;
  runde: number;
  runden: number;
  phase: "schreiben" | "werten";
  stopp_um: string | null;
  abgegeben: boolean[];
  meine: string[] | null;
  tabelle: StadtZelle[][];
  punkte: number[];
  am_zug: number[];
}

export interface LudoSicht {
  spiel: "ludo";
  plaetze: number;
  farben: number[];
  figuren: (number[] | null)[];
  dran: number | null;
  farbe: number | null;
  wurf: number | null;
  phase: "wuerfeln" | "ziehen";
  ziele: Record<string, number>;
  versuche: number;
  letztes: Letztes;
  am_zug: number[];
}

export type PartieSicht =
  | SeilSicht
  | TaktSicht
  | MaexSicht
  | SchockSicht
  | ZankSicht
  | BasarSicht
  | StadtSicht
  | LudoSicht
  | QuizTagSicht
  | BJSicht
  | HoldemSicht
  | HTSicht
  | MemorySicht
  | TandemSicht
  | PyramidenSicht
  | ZellenSicht
  | NonoSicht
  | SteckSicht
  | SchiebeSicht
  | LotsenSicht
  | FluchtSicht
  | WhistSicht
  | RateSicht
  | SchiffeSicht
  | VierSicht
  | SchachSicht
  | HalmaSicht
  | MuehleSicht
  | DameSicht
  | ReversiSicht
  | FuenfSicht
  | KaeseSicht
  | KalahaSicht
  | CodeSicht
  | NebelSicht
  | BackgammonSicht
  | SudokuSicht
  | TatortSicht
  | KreuzSicht
  | PokerSicht
  | HexSicht
  | GoSicht
  | MauSicht
  | SchwimmSicht
  | SechsSicht
  | RommeSicht
  | WortSicht
  | KennenSicht
  | BombenSicht
  | BuntSicht
  | ExpSicht
  | GrenzSicht
  | RennSicht
  | WortRennSicht
  | FlugSicht
  | StichSicht
  | MinenSicht
  | PatienceSicht
  | TeamSchiffeSicht;

export interface Tischstand {
  code: string;
  sitze: Sitz[];
  /** Der Platz dieses Geräts; `null` ist die Tafel. */
  mein_sitz: number | null;
  spiel: string | null;
  /** Spielen die beiden gerade zusammen? */
  gemeinsam: boolean;
  /** Die Spielart der laufenden Partie. */
  modus: Modus | null;
  /** Wie schwer die laufende Partie ist - nur, wo es Stufen gibt. */
  stufe?: Stufe | null;
  /** Wer bei der laufenden Partie mitspielt - die anderen schauen zu. */
  spieler: number[];
  partie_nummer: number;
  partie: Tischsicht | null;
  am_zug: number[];
  ergebnis: Ergebnis | null;
  bilanz: Bilanz;
  /** Nur die Partien an diesem Tisch - der Stand des Abends. */
  abend: Bilanz | null;
}

/** Ein Zug, so wie das Spiel ihn versteht - geprüft wird er im Backend. */
export type Zug = { art: string } & Record<string, unknown>;

const tisch = (code: string) => `/tische/${encodeURIComponent(code)}`;

export function ladeSpiele(signal?: AbortSignal): Promise<{ spiele: SpielInfo[] }> {
  return anfrage("/", {}, signal);
}

// -------------------------------------------------------- Rangliste des Tages

export interface RanglistenEintrag {
  /** `null`: spielt noch. */
  platz: number | null;
  name: string;
  /** So, wie es gewertet wird: "14 Züge · 2:07". */
  text: string;
  geschafft: boolean;
}

export interface Spielrang {
  kennung: string;
  titel: string;
  eintraege: RanglistenEintrag[];
}

export interface Gesamtrang {
  platz: number;
  name: string;
  punkte: number;
  /** In wie vielen Spielen des Tages fertig. */
  gespielt: number;
}

/** Alle, die an einem Tag Spiele des Tages gespielt haben - an jedem Tisch. */
export interface Tagesrangliste {
  /** ISO, z. B. "2026-12-29". */
  datum: string;
  spiele: Spielrang[];
  gesamt: Gesamtrang[];
}

export function ladeTagesrangliste(
  datum: string | null,
  signal?: AbortSignal,
): Promise<Tagesrangliste> {
  const abfrage = datum ? `?datum=${encodeURIComponent(datum)}` : "";
  return anfrage(`/tagesrangliste${abfrage}`, {}, signal);
}

export function legeTischAn(name: string | null): Promise<Tischstand> {
  return sende("POST", "/tische", name === null ? {} : { name });
}

/** Mit `tafel` die Sicht des Fernsehers - auch vom Gerät eines Spielers. */
export function ladeTisch(code: string, { tafel = false } = {}): Promise<Tischstand> {
  return anfrage(tafel ? `${tisch(code)}?tafel=true` : tisch(code));
}

export function setzeDich(
  code: string,
  name: string,
  uebernehmen: number | null = null,
): Promise<Tischstand> {
  return sende(
    "POST",
    `${tisch(code)}/beitreten`,
    uebernehmen ? { name, uebernehmen } : { name },
  );
}

export function verlasseTisch(code: string): Promise<Tischstand> {
  return sende("POST", `${tisch(code)}/verlassen`);
}

export function waehleSpiel(
  code: string,
  spiel: string,
  stufe?: Stufe,
): Promise<Tischstand> {
  return sende("POST", `${tisch(code)}/spiel`, stufe ? { spiel, stufe } : { spiel });
}

export function ziehe(code: string, zug: Zug): Promise<Tischstand> {
  return sende("POST", `${tisch(code)}/zug`, zug);
}

export function gibAuf(code: string): Promise<Tischstand> {
  return sende("POST", `${tisch(code)}/aufgeben`);
}

export function tischEreignisAdresse(code: string): string {
  return adresse(`${tisch(code)}/ereignisse`);
}
