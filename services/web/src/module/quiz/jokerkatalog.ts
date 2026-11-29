import { useEffect, useMemo, useState } from "react";

import { ladeJokerKatalog, type JokerEintrag } from "./api";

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
