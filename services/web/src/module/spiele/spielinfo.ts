import { useEffect, useState } from "react";

import { ladeSpiele, type SpielInfo, type Tischstand } from "./api";
import { teamNamen, teamVon } from "./plaetze";

/** Der Katalog vom Server - Titel und Beschreibung jedes Spiels. */
export function useSpiele(): SpielInfo[] | null {
  const [spiele, setSpiele] = useState<SpielInfo[] | null>(null);
  useEffect(() => {
    const abbruch = new AbortController();
    ladeSpiele(abbruch.signal)
      .then((k) => setSpiele(k.spiele))
      .catch(() => {
        if (!abbruch.signal.aborted) setSpiele([]);
      });
    return () => abbruch.abort();
  }, []);
  return spiele;
}

export function spielTitel(spiele: SpielInfo[] | null, kennung: string | null): string {
  return spiele?.find((s) => s.kennung === kennung)?.titel ?? "Spieltisch";
}

/** Wer gewonnen hat - aus Sicht dieses Geräts. */
export function ergebnisSatz(stand: Tischstand): string | null {
  const ergebnis = stand.ergebnis;
  if (!ergebnis) return null;
  if (ergebnis.gemeinsam) return ergebnis.geschafft ? "Geschafft!" : "Nicht geschafft";
  if (ergebnis.gewinner === null) return "Unentschieden";
  if (stand.modus === "teams") {
    if (stand.mein_sitz !== null && teamVon(stand.mein_sitz) === ergebnis.gewinner)
      return "Dein Team gewinnt!";
    return `${teamNamen(stand, ergebnis.gewinner) || `Team ${ergebnis.gewinner}`} gewinnen`;
  }
  if (ergebnis.gewinner === stand.mein_sitz) return "Du gewinnst!";
  const name = stand.sitze[ergebnis.gewinner - 1]?.name ?? `Spieler ${ergebnis.gewinner}`;
  return `${name} gewinnt`;
}
