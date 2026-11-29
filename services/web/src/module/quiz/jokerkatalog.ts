import { useEffect, useMemo, useRef, useState } from "react";

import { ladeJokerKatalog, type JokerEintrag, type JokerMeins } from "./api";

/**
 * Der Katalog der Joker ändert sich nicht, solange die Seite offen ist -
 * einmal geladen, von Leitung, Handy und Tafel geteilt.
 */
let zwischenspeicher: Promise<JokerEintrag[]> | null = null;

/** Für Tests: der nächste Aufruf lädt neu. */
export function katalogVergessen(): void {
  zwischenspeicher = null;
}

export function useJokerKatalog(): {
  liste: JokerEintrag[];
  nach: Map<string, JokerEintrag>;
} {
  const [liste, setListe] = useState<JokerEintrag[]>([]);
  useEffect(() => {
    let vorbei = false;
    zwischenspeicher ??= ladeJokerKatalog();
    zwischenspeicher
      .then((katalog) => {
        if (!vorbei) setListe(katalog);
      })
      .catch(() => {
        // Beim nächsten Mal neu versuchen - ohne Katalog stehen nur die Kennungen da.
        zwischenspeicher = null;
      });
    return () => {
      vorbei = true;
    };
  }, []);
  const nach = useMemo(() => new Map(liste.map((j) => [j.kennung, j])), [liste]);
  return { liste, nach };
}

export function jokerName(nach: Map<string, JokerEintrag>, kennung: string): string {
  return nach.get(kennung)?.name ?? kennung;
}

/** So lange steht "Neuer Joker" am Handy. */
export const NEU_DAUER = 8_000;

/**
 * Welche Joker gerade dazugekommen sind - geschenkt von der Leitung. Der
 * Stand beim Öffnen zählt nicht als neu; nur, was danach mehr wird.
 */
export function useNeueJoker(meins: JokerMeins | undefined): string[] {
  const vorher = useRef<Record<string, number> | null>(null);
  const [neu, setNeu] = useState<string[]>([]);
  const jetzt = anzahlen(meins);
  const schluessel = JSON.stringify(jetzt);

  useEffect(() => {
    const alt = vorher.current;
    vorher.current = jetzt;
    if (!alt) return;
    const mehr = Object.keys(jetzt).filter((k) => (jetzt[k] ?? 0) > (alt[k] ?? 0));
    if (mehr.length === 0) return;
    setNeu(mehr);
    const uhr = window.setTimeout(() => setNeu([]), NEU_DAUER);
    return () => window.clearTimeout(uhr);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [schluessel]);

  return neu;
}

function anzahlen(meins: JokerMeins | undefined): Record<string, number> {
  const ergebnis: Record<string, number> = {};
  for (const k of meins?.verfuegbar ?? []) ergebnis[k] = meins?.anzahl?.[k] ?? 1;
  return ergebnis;
}
