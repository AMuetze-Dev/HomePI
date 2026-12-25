import { useCallback, useEffect, useRef, useState } from "react";

import { meldung } from "../../api/client";
import { ladeRundenstand, rundenEreignisAdresse, type Rundenstand } from "./api";
import { useLive } from "../gemeinsam/live";

export { TAKT } from "../gemeinsam/live";

export type Abruf =
  | { phase: "laedt" }
  | { phase: "fertig"; stand: Rundenstand; versatz: number }
  | { phase: "fehler"; nachricht: string; unbekannt: boolean };

/**
 * Versatz zwischen Server- und Geräteuhr in Millisekunden.
 *
 * Der Countdown rechnet mit der Uhr des Servers. Die des Handys liegt gern
 * eine halbe Minute daneben, und dann liefe die Zeit auf jedem Gerät anders
 * ab - oder wäre schon vorbei, bevor die Frage erscheint.
 */
export function versatzVon(serverJetzt: string, empfangen: number): number {
  return Date.parse(serverJetzt) - empfangen;
}

/** Ganze Sekunden bis zur Frist, nie unter null. */
export function restSekunden(frist: string, versatz: number, jetzt = Date.now()): number {
  const rest = Math.ceil((Date.parse(frist) - (jetzt + versatz)) / 1000);
  // Eine unlesbare Frist ist keine laufende Zeit - lieber 0 als "NaN" am Beamer.
  return Number.isFinite(rest) ? Math.max(0, rest) : 0;
}

/** Wahr, sobald die Frist vorbei ist - nach der Uhr des Servers. */
export function useAbgelaufen(frist: string | null, versatz: number): boolean {
  const vorbei = () => frist !== null && restSekunden(frist, versatz) === 0;
  const [um, setUm] = useState(vorbei);
  useEffect(() => {
    setUm(vorbei());
    if (frist === null) return;
    const rest = Date.parse(frist) - (Date.now() + versatz);
    if (!(rest > 0)) return;
    const uhr = window.setTimeout(() => setUm(true), rest + 20);
    return () => window.clearTimeout(uhr);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [frist, versatz]);
  return um;
}

/**
 * Der Stand einer Runde, live: Der Server meldet jede Änderung, und das
 * Gerät holt den Stand dann sofort - siehe `useLive`.
 */
export function useRundenstand(
  code: string | null,
  {
    beiReaktion,
    tafel = false,
  }: { beiReaktion?: (zeichen: string) => void; tafel?: boolean } = {},
) {
  const [abruf, setAbruf] = useState<Abruf>({ phase: "laedt" });
  const aktuell = useRef(code);
  aktuell.current = code;

  const uebernehmen = useCallback((stand: Rundenstand) => {
    setAbruf({ phase: "fertig", stand, versatz: versatzVon(stand.jetzt, Date.now()) });
  }, []);

  const holen = useCallback(async (): Promise<boolean> => {
    const gefragt = aktuell.current;
    if (!gefragt) return true;
    try {
      const stand = await ladeRundenstand(gefragt, tafel ? { tafel } : {});
      if (aktuell.current === gefragt) uebernehmen(stand);
      return true;
    } catch (fehler) {
      if (aktuell.current !== gefragt) return true;
      const unbekannt = (fehler as { status?: number }).status === 404;
      // Ein abgerissener Abruf tauscht eine stehende Anzeige nicht gegen
      // eine Fehlerseite: das WLAN im Saal ist mal weg, und der Stand von
      // eben ist besser als nichts. Nur eine unbekannte Runde ist endgültig.
      setAbruf((vorher) =>
        vorher.phase === "fertig" && !unbekannt
          ? vorher
          : { phase: "fehler", nachricht: meldung(fehler), unbekannt },
      );
      return unbekannt;
    }
  }, [uebernehmen, tafel]);

  useEffect(() => {
    if (code) setAbruf({ phase: "laedt" });
  }, [code]);

  const { getrennt } = useLive(
    code ? rundenEreignisAdresse(code, { reaktionen: Boolean(beiReaktion) }) : null,
    holen,
    beiReaktion,
  );

  return { abruf, uebernehmen, neuLaden: holen, getrennt };
}

/** Die eingetippte Schreibweise eines Codes: groß, ohne Leer- und Bindestriche. */
export function codeAusEingabe(eingabe: string): string {
  return eingabe.replace(/[\s-]/g, "").toUpperCase();
}

/** Warum "Weiter" noch gesperrt ist - leer, wenn es das nicht ist. */
export function codeGrund(code: string): string | undefined {
  if (code.length === 0) return "Erst den Code eintragen";
  if (code.length < 6) {
    return `Noch ${6 - code.length} Zeichen - der Code hat sechs`;
  }
  if (code.length > 6) return "Das sind zu viele Zeichen - der Code hat sechs";
  return undefined;
}
