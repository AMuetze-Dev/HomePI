import type { Aktion, AntwortSicht, Frage, Steuerung } from "./api";

/**
 * Die Entscheidungen des Dashboards - rein, ohne React, damit sie sich in
 * Millisekunden prüfen lassen. Die Komponente zeigt nur, was hier steht.
 */

/** Sekunden, wenn weder der Katalog noch die Leitung eine Zeit nennt. */
export const STANDARDZEIT = 30;

export type Symbolwahl = "start" | "pause" | "auge" | "weiter";

export interface Handlung {
  wort: string;
  symbol: Symbolwahl;
  aktion: Aktion;
}

export interface Zeitwahl {
  timer: boolean;
  sekunden: number;
}

/** Die Zeit einer Frage: die des Katalogs, sonst die der Runde. */
export function zeitFuer(frage: Frage, rundenzeit: number | null): number {
  return frage.zeitlimit ?? rundenzeit ?? STANDARDZEIT;
}

/**
 * Die eine Handlung, die jetzt dran ist - groß auf der Bühne und auf der
 * Leertaste. Haben alle geantwortet, gibt es nichts mehr zu sperren.
 */
export function naechsteHandlung(
  s: Steuerung,
  naechste: Frage | undefined,
  zeit: Zeitwahl,
): Handlung | null {
  const frage = s.frage;
  if (s.runde.status === "beendet" || !frage) return null;
  const buzzer = frage.daten.typ === "buzzer";
  const alleDa = s.spieler.length > 0 && s.antworten.length >= s.spieler.length;

  switch (s.phase) {
    case "bereit":
      if (bildProblem(frage)) return null;
      return {
        wort: "Frage zeigen",
        symbol: "start",
        aktion: zeit.timer
          ? { art: "zeigen", timer: true, sekunden: zeit.sekunden }
          : { art: "zeigen", timer: false },
      };
    case "offen":
      if (!buzzer && !alleDa)
        return { wort: "Eingabe sperren", symbol: "pause", aktion: { art: "sperren" } };
      return { wort: "Auflösen", symbol: "auge", aktion: { art: "aufloesen" } };
    case "gesperrt":
      return { wort: "Auflösen", symbol: "auge", aktion: { art: "aufloesen" } };
    case "aufgeloest":
      return naechste
        ? {
            wort: "Nächste Frage",
            symbol: "weiter",
            aktion: { art: "frage", frage_id: naechste.id },
          }
        : null;
    default:
      return null;
  }
}

/**
 * Nach dem Auflösen: richtige zuerst, dann die, über die die Leitung noch
 * entscheidet, dann die falschen. Sonst rutscht ausgerechnet das, worauf es
 * ankommt, unter die Falte. Vorher bleibt die Reihenfolge des Eingangs.
 */
export function sortierteAntworten(
  antworten: AntwortSicht[],
  aufgeloest: boolean,
): AntwortSicht[] {
  if (!aufgeloest) return antworten;
  const gewicht = (a: AntwortSicht) =>
    a.richtig === true ? 0 : a.richtig === null ? 1 : 2;
  return [...antworten].sort((a, b) => gewicht(a) - gewicht(b));
}

/** Wie viele je Option angekreuzt haben - nur bei Auswahl und Bildauswahl. */
export function verteilungAus(frage: Frage, antworten: AntwortSicht[]): number[] | null {
  const d = frage.daten;
  if (d.typ !== "auswahl" && d.typ !== "bildauswahl") return null;
  const zaehler = d.optionen.map(() => 0);
  for (const antwort of antworten) {
    const auswahl = antwort.wert.auswahl;
    if (!Array.isArray(auswahl)) continue;
    for (const index of new Set(auswahl)) {
      if (typeof index === "number" && index >= 0 && index < zaehler.length)
        zaehler[index]! += 1;
    }
  }
  return zaehler;
}

/**
 * Warum sich eine Frage nicht zeigen lässt. Nicht jede Frage hat ein Bild -
 * ein Problem ist das nur, wo die Frage ohne Bild keinen Sinn ergibt.
 */
export function bildProblem(frage: Frage): string | null {
  const d = frage.daten;
  if ((d.typ === "bild" || d.typ === "hotspot") && !frage.hat_bild)
    return "Diese Frage braucht ein Bild. Lade es im Katalog hoch.";
  if (d.typ === "bildauswahl") {
    const fehlend = d.optionen
      .map((_, i) => i)
      .filter((i) => !frage.medien.includes(`option-${i}`))
      .map((i) => String(i + 1));
    if (fehlend.length === 0) return null;
    const liste =
      fehlend.length === 1
        ? fehlend[0]
        : `${fehlend.slice(0, -1).join(", ")} und ${fehlend[fehlend.length - 1]}`;
    return `Zu Antwort ${liste} fehlt noch das Bild.`;
  }
  return null;
}

/** Seit wann ein Spieler nicht mehr nachgefragt hat - mit der Uhr des Servers. */
export function offlineSeit(zuletzt: string, jetzt: string): string {
  const sekunden = (Date.parse(jetzt) - Date.parse(zuletzt)) / 1000;
  if (!Number.isFinite(sekunden)) return "";
  if (sekunden < 60) return "gerade eben";
  const minuten = Math.floor(sekunden / 60);
  if (minuten < 60) return `vor ${minuten} min`;
  const stunden = Math.floor(minuten / 60);
  if (stunden < 24) return `vor ${stunden} h`;
  const tage = Math.floor(stunden / 24);
  return tage === 1 ? "vor 1 Tag" : `vor ${tage} Tagen`;
}
