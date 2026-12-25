import { useCallback, useEffect, useRef, useState } from "react";

import { meldung } from "../../api/client";
import { useLive } from "../gemeinsam/live";
import { ladeTisch, tischEreignisAdresse, type Tischstand } from "./api";

export type Abruf =
  | { phase: "laedt" }
  | { phase: "fertig"; stand: Tischstand }
  | { phase: "fehler"; nachricht: string; unbekannt: boolean };

/**
 * Der Stand am Tisch, live: Der Server meldet jede Änderung über den
 * Stream, das Gerät holt dann seinen Stand - mit seinem Cookie, also mit
 * seiner Sicht. Die Tafel holt dieselbe Adresse ohne Platz.
 */
export function useTisch(code: string | null, { tafel = false } = {}) {
  const [abruf, setAbruf] = useState<Abruf>({ phase: "laedt" });
  const aktuell = useRef(code);
  aktuell.current = code;

  const uebernehmen = useCallback((stand: Tischstand) => {
    if (stand.code === aktuell.current) setAbruf({ phase: "fertig", stand });
  }, []);

  const holen = useCallback(async (): Promise<boolean> => {
    const gefragt = aktuell.current;
    if (!gefragt) return true;
    try {
      const stand = tafel
        ? await ladeTisch(gefragt, { tafel })
        : await ladeTisch(gefragt);
      if (aktuell.current === gefragt) setAbruf({ phase: "fertig", stand });
      return true;
    } catch (fehler) {
      if (aktuell.current !== gefragt) return true;
      const unbekannt = (fehler as { status?: number }).status === 404;
      // Ein abgerissener Abruf tauscht einen stehenden Stand nicht gegen
      // eine Fehlerseite - nur ein unbekannter Tisch ist endgültig.
      setAbruf((vorher) =>
        vorher.phase === "fertig" && !unbekannt
          ? vorher
          : { phase: "fehler", nachricht: meldung(fehler), unbekannt },
      );
      return unbekannt;
    }
  }, [tafel]);

  useEffect(() => {
    if (code) setAbruf({ phase: "laedt" });
  }, [code]);

  const { getrennt } = useLive(code ? tischEreignisAdresse(code) : null, holen);
  return { abruf, uebernehmen, neuLaden: holen, getrennt };
}

/** Die eingetippte Schreibweise eines Codes: groß, ohne Leer- und Bindestriche. */
export function codeAusEingabe(eingabe: string): string {
  return eingabe.replace(/[\s-]/g, "").toUpperCase();
}

/** Die Namen der beiden Plätze; ein freier heißt nach seiner Nummer. */
export function namenVon(stand: Tischstand): string[] {
  return stand.sitze.map((s) => s.name ?? `Spieler ${s.nummer}`);
}

/** „Aaron 2 : 1 Lisa" - wie es zwischen den beiden steht. */
export function bilanzSatz(stand: Tischstand): string | null {
  const [a, b] = stand.sitze;
  if (!a?.name || !b?.name || stand.bilanz.partien === 0) return null;
  const remis = stand.bilanz.remis > 0 ? ` (${stand.bilanz.remis} unentschieden)` : "";
  return `${a.name} ${stand.bilanz.siege[0]} : ${stand.bilanz.siege[1]} ${b.name}${remis}`;
}

export function tischAdresse(basis: string, code: string): string {
  return `${basis.replace(/\/+$/, "")}/modul/spiele/tisch?code=${code}`;
}
