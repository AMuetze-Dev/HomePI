/**
 * Zugriff auf das Gateway.
 *
 * VITE_API_URL wird zur BUILD-Zeit in das Bundle geschrieben, nicht zur
 * Laufzeit gelesen - und ist überall "/api": in der Entwicklung, in den
 * Oberflächentests und in Produktion. Die API liegt damit immer unter
 * derselben Adresse wie die Seite. Eine feste Adresse wie
 * https://api.<domain> lief unter jedem anderen Port ins Leere - aus dem
 * Internet ist die Seite unter :8443 erreichbar (docs/14-internet.md).
 */

import { KEINE_ANTWORT, LESEFRIST_MS, mitFrist } from "./frist";

const BASE_URL = import.meta.env.VITE_API_URL ?? "";

export type HealthStatus = "ok" | "degraded" | "down";
export type ModulStatus = "bereit" | "fehler";
export type Zugang = "oeffentlich" | "geschuetzt" | "selbst";

export interface Health {
  status: HealthStatus;
  version: string;
  checks: Record<string, boolean>;
}

/** Ein Eintrag aus `GET /module`. Genau hieraus baut die Startseite ihre Kacheln. */
export interface ModulEintrag {
  id: string;
  titel: string;
  pfad: string;
  beschreibung: string;
  icon: string;
  version: string;
  status: ModulStatus;
  /** Wer das Artefakt sehen darf. Die Liste ist bereits gefiltert - dieses
   *  Feld sagt nur, warum ein Eintrag darin steht. */
  zugang: Zugang;
}

export class ApiError extends Error {
  constructor(
    message: string,
    readonly status: number,
  ) {
    super(message);
    this.name = "ApiError";
  }
}

/**
 * Was dem Benutzer von einem Fehler gezeigt wird.
 *
 * Steht hier, weil jede Fläche sie braucht und sie sechzehnmal wörtlich
 * dieselbe war. Der `ApiError` trägt die Meldung des Backends - und die
 * gehört WÖRTLICH auf den Schirm: „Anna steht schon auf der Liste" hilft,
 * „Fehler beim Speichern" nicht. Nur was kein Error ist - ein abgebrochener
 * Abruf, ein geworfener String - bekommt den Platzhalter.
 */
/**
 * Kam die Anfrage gar nicht erst an? `fetch` wirft dann einen TypeError,
 * und jeder Browser formuliert ihn anders: „Failed to fetch" (Chrome),
 * „NetworkError when attempting to fetch resource." (Firefox), „Load
 * failed" (Safari). Keiner dieser Sätze hilft dem, der ihn liest.
 */
export function istNetzfehler(fehler: unknown): boolean {
  return (
    fehler instanceof TypeError &&
    /failed to fetch|networkerror|load failed|network request failed/i.test(
      fehler.message,
    )
  );
}

export const KEINE_VERBINDUNG =
  "Keine Verbindung zum Pi. Bitte gleich noch einmal versuchen.";

export function meldung(fehler: unknown): string {
  if (istNetzfehler(fehler)) return KEINE_VERBINDUNG;
  return fehler instanceof Error ? fehler.message : "Unbekannter Fehler";
}

function istObjekt(wert: unknown): wert is Record<string, unknown> {
  return typeof wert === "object" && wert !== null;
}

function istHealth(wert: unknown): wert is Health {
  if (!istObjekt(wert)) return false;
  return (
    typeof wert.status === "string" &&
    typeof wert.version === "string" &&
    istObjekt(wert.checks)
  );
}

function istModulEintrag(wert: unknown): wert is ModulEintrag {
  if (!istObjekt(wert)) return false;
  return (
    typeof wert.id === "string" &&
    typeof wert.titel === "string" &&
    typeof wert.pfad === "string" &&
    typeof wert.status === "string"
  );
}

async function hole(pfad: string, signal?: AbortSignal): Promise<Response> {
  // Nur der Kopf liegt in der Frist; die Koerper hier sind ein paar hundert
  // Bytes. Ohne Frist stuende die Startseite im Funkloch minutenlang leer.
  return mitFrist(LESEFRIST_MS, KEINE_ANTWORT, signal, (frist) =>
    fetch(`${BASE_URL}${pfad}`, {
      signal: frist,
      // Das Sitzungscookie ist httponly und muss mitgeschickt werden, sonst
      // antwortet das Gateway so, als waere niemand angemeldet.
      credentials: "include",
      headers: { Accept: "application/json" },
    }),
  );
}

/**
 * Wo die Seite aus dem Internet erreichbar ist - `null`, wenn das Gateway
 * keine Adresse kennt.
 *
 * Die Startseite zeigt sie als QR-Code. Die Adresse, unter der die Seite
 * gerade läuft, taugt dafür nicht immer: Im Heimnetz ist das ein Name, den
 * nur das Pi-hole auflöst.
 */
export async function fetchOeffentlicheUrl(signal?: AbortSignal): Promise<string | null> {
  const antwort = await hole("/info", signal);
  if (!antwort.ok) {
    throw new ApiError(`Unerwartete Antwort ${antwort.status}`, antwort.status);
  }
  const koerper: unknown = await antwort.json();
  if (!istObjekt(koerper)) {
    throw new ApiError("Antwort hat nicht die erwartete Form", antwort.status);
  }
  const url = koerper.oeffentliche_url;
  return typeof url === "string" && url !== "" ? url : null;
}

/**
 * Holt den Gesundheitszustand.
 *
 * Auch 503 liefert einen gültigen Bericht - genau dann will die Oberfläche ja
 * wissen, was kaputt ist. Nur andere Fehlercodes werfen.
 */
export async function fetchHealth(signal?: AbortSignal): Promise<Health> {
  const antwort = await hole("/health", signal);

  if (!antwort.ok && antwort.status !== 503) {
    throw new ApiError(`Unerwartete Antwort ${antwort.status}`, antwort.status);
  }

  const koerper: unknown = await antwort.json();
  if (!istHealth(koerper)) {
    throw new ApiError("Antwort hat nicht die erwartete Form", antwort.status);
  }
  return koerper;
}

/**
 * Holt das Modulmanifest - gefiltert nach dem, was der Aufrufer sehen darf.
 *
 * Ohne Anmeldung stehen darin nur die oeffentlichen Artefakte. Eine leere
 * Liste ist also kein Fehler, sondern die richtige Antwort.
 *
 * Ein Dienst ohne Module antwortet mit 404. Das heisst schlicht "hier laeuft
 * kein Gateway" - die Startseite zeigt dann eine leere Liste statt einer
 * Fehlermeldung.
 */
export async function fetchModule(signal?: AbortSignal): Promise<ModulEintrag[]> {
  const antwort = await hole("/module", signal);

  if (antwort.status === 404) return [];
  if (!antwort.ok) {
    throw new ApiError(`Unerwartete Antwort ${antwort.status}`, antwort.status);
  }

  const koerper: unknown = await antwort.json();
  if (!Array.isArray(koerper) || !koerper.every(istModulEintrag)) {
    throw new ApiError("Manifest hat nicht die erwartete Form", antwort.status);
  }
  return koerper;
}

interface OpenApiOperation {
  summary?: string;
  description?: string;
  tags?: string[];
}

export interface Endpunkt {
  methode: string;
  pfad: string;
  beschreibung: string;
}

/**
 * Liest die Endpunkte eines Moduls aus dem OpenAPI-Schema.
 *
 * Damit bekommt ein Artefakt ohne eigene Oberfläche trotzdem eine brauchbare
 * Seite: FastAPI erzeugt das Schema von selbst, also ist die Beschreibung
 * immer aktuell - im Gegensatz zu einer von Hand gepflegten Liste.
 */
export async function fetchEndpunkte(
  modulPfad: string,
  signal?: AbortSignal,
): Promise<Endpunkt[]> {
  const antwort = await hole("/openapi.json", signal);
  if (!antwort.ok) return [];

  const schema: unknown = await antwort.json();
  if (!istObjekt(schema) || !istObjekt(schema.paths)) return [];

  // Bis zum Schrägstrich, nicht nur der Anfang: Sonst gehörten die Pfade
  // von "/staffelpilot" auch einem Artefakt "/staffel".
  const eigen = (pfad: string) => pfad === modulPfad || pfad.startsWith(`${modulPfad}/`);

  const endpunkte: Endpunkt[] = [];
  for (const [pfad, operationen] of Object.entries(schema.paths)) {
    if (!eigen(pfad) || !istObjekt(operationen)) continue;
    for (const [methode, operation] of Object.entries(operationen)) {
      const op = operation as OpenApiOperation;
      endpunkte.push({
        methode: methode.toUpperCase(),
        pfad,
        beschreibung: op.summary ?? op.description ?? "",
      });
    }
  }
  return endpunkte.sort((a, b) => a.pfad.localeCompare(b.pfad));
}
