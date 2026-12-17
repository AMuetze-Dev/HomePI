import type {
  Art,
  Aufnahme,
  Einstellungen,
  Farbwort,
  Figur,
  FigurEingabe,
  Formwort,
  Geraet,
  Knopf,
  SymbolEingabe,
} from "./api";
import type { Geschichteneinstellungen, Stimmwahl } from "./geschichtenApi";

/** So oft fragt die Seite nach, solange eine Geschichte entsteht. */
export const NACHFRAGE_MS = 5000;

export const ARTEN: readonly [Art, string][] = [
  ["familie", "Familie"],
  ["tier", "Tier"],
  ["farbe", "Farbe"],
  ["form", "Form"],
  ["menge", "Menge"],
  ["gefuehl", "Gefühl"],
  ["ritual", "Ritual (Zähneputzen …)"],
  ["geschichte", "Gute Nacht"],
  ["sonstiges", "Sonstiges"],
];

/**
 * Was beim Auflegen passiert, je Art der Figur.
 *
 * Die Box entscheidet genauso (firmware/kinderzimmer, Spielgeraet): Rituale
 * und „Gute Nacht“ spielen in jedem Spiel, alle anderen nach dem Spiel.
 */
export function wirkung(art: Art): "abend" | "ritual" | "spiel" {
  if (art === "geschichte") return "abend";
  if (art === "ritual") return "ritual";
  return "spiel";
}

/** Welches Merkmal zu einer Art gehört - eine Form fragt nach der Form. */
export function merkmal(art: Art): "farbe" | "form" | "menge" | null {
  return art === "farbe" || art === "form" || art === "menge" ? art : null;
}

export const FARBEN: readonly [Farbwort, string][] = [
  ["rot", "Rot"],
  ["blau", "Blau"],
  ["gelb", "Gelb"],
  ["gruen", "Grün"],
  ["orange", "Orange"],
  ["lila", "Lila"],
  ["rosa", "Rosa"],
  ["weiss", "Weiß"],
  ["schwarz", "Schwarz"],
  ["braun", "Braun"],
];

export const FORMEN: readonly [Formwort, string][] = [
  ["kreis", "Kreis"],
  ["quadrat", "Quadrat"],
  ["dreieck", "Dreieck"],
  ["rechteck", "Rechteck"],
  ["stern", "Stern"],
  ["herz", "Herz"],
];

export function wortFuer<W extends string>(
  liste: readonly [W, string][],
  wert: W,
): string {
  return liste.find(([w]) => w === wert)?.[1] ?? wert;
}

const ZEIT = new Intl.DateTimeFormat("de-DE", {
  day: "numeric",
  month: "numeric",
  hour: "2-digit",
  minute: "2-digit",
});

const DATUM = new Intl.DateTimeFormat("de-DE", {
  weekday: "short",
  day: "numeric",
  month: "long",
  year: "numeric",
});

export function zeit(iso: string | null): string {
  return iso === null ? "Zeit unbekannt" : ZEIT.format(new Date(iso));
}

/** `2026-11-20` als „Fr., 20. November 2026" - ohne Zeitzonenverschiebung. */
export function datum(iso: string): string {
  const [jahr = 0, monat = 1, tag = 1] = iso.split("-").map(Number);
  return DATUM.format(new Date(jahr, monat - 1, tag));
}

/** Heute als `YYYY-MM-DD` in der Ortszeit - `toISOString` läge nachts einen Tag daneben. */
export function heute(jetzt: Date = new Date()): string {
  const zwei = (n: number) => String(n).padStart(2, "0");
  return `${jetzt.getFullYear()}-${zwei(jetzt.getMonth() + 1)}-${zwei(jetzt.getDate())}`;
}

/** Kurze Aufnahmen in Sekunden, Lieder in Minuten. */
export function laenge(aufnahme: { art: string; dauer_ms: number }): string {
  return aufnahme.art === "lied"
    ? spieldauer(aufnahme.dauer_ms)
    : dauer(aufnahme.dauer_ms);
}

export function dauer(ms: number): string {
  return `${(ms / 1000).toLocaleString("de-DE", { maximumFractionDigits: 1, minimumFractionDigits: 1 })} s`;
}

/** `84000` als „1:24 min". */
export function spieldauer(ms: number): string {
  const sekunden = Math.round(ms / 1000);
  return `${Math.floor(sekunden / 60)}:${String(sekunden % 60).padStart(2, "0")} min`;
}

/** Wo eine Aufnahme benutzt wird - dieselbe Regel wie im Backend, nur zum Anzeigen. */
export function verwendungen(
  aufnahme: Aufnahme,
  figuren: readonly Figur[],
  knoepfe: readonly Knopf[],
): string[] {
  return [
    ...figuren
      .filter((f) => f.stimme === aufnahme.id || f.klang === aufnahme.id)
      .map((f) => f.name),
    ...knoepfe.filter((k) => k.klang === aufnahme.id).map((k) => `Knopf ${k.nummer}`),
  ];
}

/** `04A1B2C3` lesbar als `04:A1:B2:C3`. */
export function uidLesbar(uid: string): string {
  return uid.match(/.{1,2}/g)?.join(":") ?? uid;
}

/**
 * Steht das Gerät? Gerät, Aufnahme, Figur - alles drei, sonst spielt es nicht.
 *
 * Die Übersicht fragt das für ihre Schritte, die Tafel darüber für ihr
 * Beiwort. Deshalb hier: Zwei Stellen, die dasselbe verschieden beantworten,
 * sind schlimmer als eine Zeile mehr.
 */
export function istEingerichtet(daten: {
  figuren: readonly Figur[];
  aufnahmen: readonly Aufnahme[];
  geraete: readonly Geraet[];
}): boolean {
  return (
    daten.geraete.length > 0 && daten.aufnahmen.length > 0 && daten.figuren.length > 0
  );
}

/** „1 Figur", „2 Figuren" - eine Zahl allein ist in einem Satz nicht lesbar. */
export function anzahl(n: number, einzahl: string, mehrzahl: string): string {
  return `${n} ${n === 1 ? einzahl : mehrzahl}`;
}

/**
 * Sind das dieselben Einstellungen?
 *
 * Entscheidet, ob der Riegel „Nicht gespeichert" steht. Die Reihenfolge von
 * `spiele_aktiv` zählt dabei nicht: Ein Spiel aus- und wieder einzuschalten
 * hängt es hinten an, und das ist keine Änderung, die man dem Gerät schickt.
 */
export function einstellungenGleich(a: Einstellungen, b: Einstellungen): boolean {
  const geordnet = (e: Einstellungen) =>
    JSON.stringify({ ...e, spiele_aktiv: [...e.spiele_aktiv].sort() });
  return geordnet(a) === geordnet(b);
}

/** Ein leeres Symbolformular. Die meisten Plättchen sind Tiere. */
export const LEERES_SYMBOL: SymbolEingabe = {
  name: "",
  art: "tier",
  farbe: null,
  form: null,
  menge: null,
  klang: null,
};

/** Ein leeres Figurformular. */
export const LEERE_FIGUR: FigurEingabe = {
  uid: "",
  name: "",
  art: "familie",
  farbe: null,
  form: null,
  menge: null,
  stimme: null,
  klang: null,
};

/** Die beiden ausgesuchten Stimmen unter dem Namen, den ihr ihnen gegeben habt. */
export function stimmoptionen(
  einstellungen: Geschichteneinstellungen,
): [Stimmwahl, string][] {
  return [
    ["a", einstellungen.stimme_a.name],
    ["b", einstellungen.stimme_b.name],
  ];
}
