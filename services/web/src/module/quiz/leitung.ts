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
 * Leertaste. Haben alle geantwortet oder ist die Zeit um, gibt es nichts
 * mehr zu sperren. Ist am Buzzer jemand dran, gibt es keine: Erst das Urteil
 * vergibt die Punkte - ein „Auflösen“ daneben nähme sie dem, der recht hat.
 */
export function naechsteHandlung(
  s: Steuerung,
  naechste: Frage | undefined,
  zeit: Zeitwahl,
  zeitUm = false,
): Handlung | null {
  const frage = s.frage;
  if (s.runde.status === "beendet" || !frage) return null;
  const buzzer = frage.daten.typ === "buzzer";
  const abgegeben = s.antworten.filter((a) => a.eingeloggt).length;
  const alleDa = s.spieler.length > 0 && abgegeben >= s.spieler.length;
  if (buzzer && buzzerWartet(s)) return null;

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
      if (buzzerZu(s))
        return {
          wort: "Buzzer freigeben",
          symbol: "start",
          aktion: zeit.timer
            ? { art: "buzzer/freigeben", timer: true, sekunden: zeit.sekunden }
            : { art: "buzzer/freigeben", timer: false },
        };
      if (!buzzer && !alleDa && !zeitUm)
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
 * Die Buzzerfrage steht, aber gedrückt werden darf noch nicht: Die Leitung
 * wartet, bis auch das langsamste Handy die Frage zeigt, und gibt dann frei.
 */
export function buzzerZu(s: Steuerung): boolean {
  return (
    s.phase === "offen" && s.frage?.daten.typ === "buzzer" && s.buzzer_frei_seit === null
  );
}

/** Ob am Buzzer jemand auf das Urteil der Leitung wartet. */
export function buzzerWartet(s: Steuerung): boolean {
  return (
    (s.phase === "offen" || s.phase === "gesperrt") &&
    s.buzzer.some((b) => b.urteil === "wartet")
  );
}

/**
 * Nach dem Auflösen: richtige zuerst, dann die, über die die Leitung noch
 * entscheidet, dann die falschen. Sonst rutscht ausgerechnet das, worauf es
 * ankommt, unter die Falte. Bei Klicks ins Bild steht dabei der nächste an
 * der Lösung vorn. Vorher bleibt die Reihenfolge des Eingangs.
 */
export function sortierteAntworten(
  antworten: AntwortSicht[],
  aufgeloest: boolean,
): AntwortSicht[] {
  if (!aufgeloest) return antworten;
  const gewicht = (a: AntwortSicht) =>
    a.richtig === true ? 0 : a.richtig === null ? 1 : 2;
  return [...antworten].sort(
    (a, b) => gewicht(a) - gewicht(b) || (a.abweichung ?? 0) - (b.abweichung ?? 0),
  );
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
