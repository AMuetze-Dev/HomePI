import { useEffect, useRef } from "react";

import type { Zug } from "../api";

/**
 * Ist die Minute um, ohne dass jemand tippt, sagt das Handy es dem Server.
 * Der prüft selbst nach - geht die Uhr hier vor, wird es nach kurzer Pause
 * noch einmal versucht.
 */
export function useAblauf(
  rest: number | null,
  laeuft: boolean,
  ziehe: (zug: Zug) => Promise<void>,
) {
  const versucht = useRef(0);
  useEffect(() => {
    if (rest !== 0 || !laeuft) return;
    const warte = Date.now() - versucht.current < 2000 ? 2000 : 0;
    const zeitgeber = setTimeout(() => {
      versucht.current = Date.now();
      ziehe({ art: "zeit" }).catch(() => undefined);
    }, warte);
    return () => clearTimeout(zeitgeber);
  });
}

export type Punkt = [number, number];

/** Wo im Blatt (0 bis 1000) der Finger gerade ist. */
export function blattpunkt(
  x: number,
  y: number,
  rahmen: { left: number; top: number; width: number; height: number },
): Punkt {
  const teil = (wert: number, start: number, groesse: number) => {
    const roh = ((wert - start) / (groesse || 1)) * 1000;
    return Number.isFinite(roh) ? Math.round(Math.min(1000, Math.max(0, roh))) : 0;
  };
  return [teil(x, rahmen.left, rahmen.width), teil(y, rahmen.top, rahmen.height)];
}

export function linie(punkte: Punkt[]) {
  return punkte.map(([x, y]) => `${x},${y}`).join(" ");
}

export function wer(p: number, namen: string[]) {
  return namen[p - 1] ?? `Platz ${p}`;
}
