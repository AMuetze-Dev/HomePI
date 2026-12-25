/**
 * Anmeldung gegen `/auth`.
 *
 * Das Token liegt in einem httponly-Cookie. Es ist damit für JavaScript
 * unlesbar - ein XSS-Fund in dieser Anwendung liefert einem Angreifer also
 * keine Sitzung. Der Preis: der Browser muss das Cookie mitschicken, deshalb
 * `credentials: "include"` bei jeder Anfrage.
 */

import { ApiError } from "./client";
import { KEINE_ANTWORT, LESEFRIST_MS, mitFrist } from "./frist";
import { schnittstelle } from "./schnittstelle";

const AUTH = schnittstelle("/auth");

export type Rolle = "leser" | "nutzer" | "verwalter";

export interface Benutzer {
  id: string;
  name: string;
  anzeigename: string;
  /** Artefakt → Rolle. Nur zum Ausblenden von Bedienelementen - geprüft wird im Backend. */
  rechte: Record<string, Rolle>;
  /**
   * True, solange das Passwort von jemand anderem gesetzt wurde.
   *
   * Bis zum Wechsel weist das Backend dieses Konto an jedem Artefakt ab. Die
   * Maske im Frontend ist die Führung dorthin, nicht die Sicherung.
   */
  passwort_wechseln: boolean;
}

const { anfrage } = AUTH;

export function anmelden(name: string, passwort: string): Promise<Benutzer> {
  return anfrage<Benutzer>("/anmelden", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ name, passwort }),
  });
}

export function abmelden(): Promise<void> {
  return anfrage<void>("/abmelden", { method: "POST" });
}

/**
 * Das eigene Passwort ändern.
 *
 * Die laufende Sitzung bleibt bestehen, alle anderen Geräte fliegen raus. Wer
 * sein Passwort ändert, tut das häufig genau deshalb.
 */
export function aenderePasswort(altes: string, neues: string): Promise<void> {
  return anfrage<void>("/passwort", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ altes_passwort: altes, neues_passwort: neues }),
  });
}

/**
 * Wer ist angemeldet? `null`, wenn niemand.
 *
 * 401 ist hier kein Fehler, sondern die Antwort auf die Frage - deshalb wird
 * er nicht geworfen. Jeder andere Fehler schon: ein abgestürztes Gateway soll
 * nicht wie "nicht angemeldet" aussehen.
 */
export async function holeIch(signal?: AbortSignal): Promise<Benutzer | null> {
  return mitFrist(LESEFRIST_MS, KEINE_ANTWORT, signal, async (frist) => {
    const antwort = await fetch(AUTH.adresse("/ich"), {
      signal: frist,
      credentials: "include",
      headers: { Accept: "application/json" },
    });

    if (antwort.status === 401) return null;
    if (!antwort.ok) {
      throw new ApiError(`Unerwartete Antwort ${antwort.status}`, antwort.status);
    }
    return (await antwort.json()) as Benutzer;
  });
}

/** Wie die Oberfläche für ein Konto aussieht - auf jedem Gerät dieselbe. */
export interface Darstellungswahl {
  thema: "system" | "hell" | "dunkel";
  grund: string;
  bewegung_reduziert: boolean;
}

/** `null`, solange das Konto keine gewählt hat. */
export function holeDarstellung(signal?: AbortSignal): Promise<Darstellungswahl | null> {
  return AUTH.anfrage<Darstellungswahl | null>("/darstellung", {}, signal);
}

export function speichereDarstellung(wahl: Darstellungswahl): Promise<Darstellungswahl> {
  return AUTH.sende<Darstellungswahl>("PUT", "/darstellung", wahl);
}

/**
 * Was ein Mensch über eine Rolle liest: was man damit tun kann.
 *
 * "leser / nutzer / verwalter" ist die Sprache der Datenbank; so stand es bis
 * zum Rundgang am 03.12.2026 in der Auswahl der Verwaltung, und die
 * Einstellungen sagten dazu "Lesen / Schreiben / Verwalter". Dieselben
 * Wörter nennt auch das Backend, wenn ein Recht fehlt (homepi_core).
 */
export const ROLLENWORT: Record<Rolle, string> = {
  leser: "Ansehen",
  nutzer: "Benutzen",
  verwalter: "Verwalten",
};

export const ROLLEN_ERKLAERT =
  "Ansehen heißt nur lesen. Benutzen heißt mitmachen, wo die Anwendung es vorsieht - eintragen, mitspielen, abhaken. Verwalten heißt einrichten und alles ändern.";
