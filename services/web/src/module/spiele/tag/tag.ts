import { useEffect, useState } from "react";

/** Wie lange die eigene Uhr schon läuft - tickt, solange sie läuft. */
export function useVerstrichen(start: string | null, laeuft: boolean): number | null {
  const [jetzt, setJetzt] = useState(() => Date.now());
  useEffect(() => {
    if (!start || !laeuft) return;
    const takt = setInterval(() => setJetzt(Date.now()), 500);
    return () => clearInterval(takt);
  }, [start, laeuft]);
  if (!start) return null;
  return Math.max(0, Math.floor((jetzt - Date.parse(start)) / 1000));
}

export function uhrzeit(sekunden: number) {
  const ganz = Math.round(sekunden);
  return `${Math.floor(ganz / 60)}:${String(ganz % 60).padStart(2, "0")}`;
}

export function zuege(n: number) {
  return n === 1 ? "1 Zug" : `${n} Züge`;
}
