import { useEffect, useRef, useState } from "react";

import type { BombenSicht, Zug } from "../api";

/** Sekunden bis zur Frist - null, solange die Uhr nicht läuft. */
export function useRestzeit(frist: string | null, angehalten: boolean): number | null {
  const [jetzt, setJetzt] = useState(() => Date.now());
  useEffect(() => {
    if (!frist || angehalten) return;
    const takt = setInterval(() => setJetzt(Date.now()), 250);
    return () => clearInterval(takt);
  }, [frist, angehalten]);
  if (!frist) return null;
  return Math.max(0, Math.ceil((Date.parse(frist) - jetzt) / 1000));
}

/**
 * Ist die Zeit um, ohne dass jemand zieht, sagt das Handy es dem Server.
 * Der prüft selbst nach - geht die Uhr hier vor, wird es nach kurzer Pause
 * noch einmal versucht.
 */
export function useAblauf(
  rest: number | null,
  ende: BombenSicht["ende"],
  ziehe: (zug: Zug) => Promise<void>,
) {
  const versucht = useRef(0);
  useEffect(() => {
    if (rest !== 0 || ende) return;
    const warte = Date.now() - versucht.current < 2000 ? 2000 : 0;
    const zeitgeber = setTimeout(() => {
      versucht.current = Date.now();
      ziehe({ art: "zeit" }).catch(() => undefined);
    }, warte);
    return () => clearTimeout(zeitgeber);
  });
}

export function zeit(sekunden: number) {
  return `${Math.floor(sekunden / 60)}:${String(sekunden % 60).padStart(2, "0")}`;
}

const NAME = { draehte: "Drähte", wort: "Wortschloss", schalter: "Schalter" } as const;

export function modulname(art: keyof typeof NAME) {
  return NAME[art];
}
