import type { Auftrag, AuftragZeile } from "./api";

/**
 * Was ein beendeter Auftrag gebracht hat — in seinen eigenen Worten.
 *
 * „0 geprüft, 0 Befunde" unter einer Initialisierung ist keine Auskunft,
 * sondern eine Verwechslung: die holt Mannschaften und prüft nichts. Und ein
 * Lauf, der nichts tun konnte, soll den Grund nennen und nicht eine Null.
 */
export function ergebnisSatz(z: AuftragZeile): string {
  if (z.meldung) return z.meldung;
  if (z.zustand === "angefordert") return "Wartet auf den Prüfdienst";
  // Der Zustand steht daneben. „Keine Spielberichte" waere hier erfunden.
  if (z.zustand === "abgebrochen") return "";
  if (z.art === "initialisierung") return "Mannschaften geholt";
  if (z.gepruefte === 0) return "Keine Spielberichte im Prüfzeitraum";
  return `${z.gepruefte} geprüft, ${z.befunde} Befunde`;
}

/**
 * Was dasteht, solange ein Auftrag wartet.
 *
 * Der Prüfdienst arbeitet die Aufträge aller Konten nacheinander ab. Ohne die
 * Zahl sähe Warten aus wie ein Dienst, der nicht läuft.
 */
export function wartesatz(vorDir: number): string {
  if (vorDir === 1) return "Wartet, vor dir ist noch ein Auftrag";
  if (vorDir > 1) return `Wartet, vor dir sind noch ${vorDir} Aufträge`;
  return "Wartet auf den Prüfdienst";
}

/**
 * Warum ein wartender Auftrag nicht weiterkommt - oder leer, wenn er es tut.
 *
 * „fehlt": kein Prüfdienst benannt, es holt nie jemand ab. „still": benannt,
 * aber seit anderthalb Minuten nicht gesehen. Beides sah vorher aus wie
 * „Wartet auf den Prüfdienst" - und wer das liest, wartet weiter.
 */
export function pruefdienstSatz(lage: Auftrag["pruefdienst"]): string {
  if (lage === "fehlt") {
    return "Auf dieser Installation ist kein Prüfdienst eingerichtet - deshalb holt niemand den Auftrag ab.";
  }
  if (lage === "still") {
    return "Der Prüfdienst meldet sich nicht - deshalb geht es hier nicht weiter.";
  }
  return "";
}
