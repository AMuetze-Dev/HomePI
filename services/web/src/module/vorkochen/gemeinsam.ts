import { useCallback, useEffect, useState } from "react";

import * as api from "./api";
import type { Stand } from "./api";
import { meldung } from "./darstellung";

export const ID = "vorkochen";
export const ADRESSE = "/modul/vorkochen";

type Zustand =
  | { phase: "laedt" }
  | { phase: "fehler"; nachricht: string }
  | { phase: "da"; stand: Stand };

/** Lädt den Stand und hält ihn aktuell, solange eine Idee in Arbeit ist. */
export function useStand() {
  const [zustand, setZustand] = useState<Zustand>({ phase: "laedt" });

  const laden = useCallback(async (signal?: AbortSignal) => {
    try {
      const stand = await api.ladeStand(signal);
      setZustand({ phase: "da", stand });
    } catch (fehler) {
      if (signal?.aborted) return;
      setZustand({ phase: "fehler", nachricht: meldung(fehler) });
    }
  }, []);

  useEffect(() => {
    const abbruch = new AbortController();
    void laden(abbruch.signal);
    return () => abbruch.abort();
  }, [laden]);

  const arbeitet =
    zustand.phase === "da" &&
    zustand.stand.auftraege.some(
      (a) => a.zustand === "arbeitet" || a.zustand === "wartet",
    );
  useEffect(() => {
    if (!arbeitet) return;
    const takt = window.setInterval(() => void laden(), 15_000);
    return () => window.clearInterval(takt);
  }, [arbeitet, laden]);

  return { zustand, laden, setZustand };
}
