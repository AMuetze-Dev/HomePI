import { useCallback, useEffect, useRef, useState } from "react";

/** So lange bleibt der Knopf nach einer Reaktion stumm - wie im Backend. */
export const REAKTION_PAUSE = 3_000;
/** So lange schwebt eine Reaktion auf der Tafel. */
export const SCHWEBEDAUER = 3_000;
/** Mehr gleichzeitig wäre ein Feuerwerk, kein Gruß. */
export const HOECHSTENS_SICHTBAR = 8;

/** Wie ein Screenreader die Zeichen vorliest. */
const NAMEN: Record<string, string> = {
  "\u{1F44F}": "Applaus",
  "\u{1F602}": "Lachen",
  "\u{1F62E}": "Staunen",
  "\u{1F525}": "Stark",
  "\u{1F914}": "Grübeln",
};

export function reaktionsname(zeichen: string): string {
  return NAMEN[zeichen] ?? zeichen;
}

export type Schwebend = { id: number; zeichen: string; links: number };

/** Die Reaktionen, die gerade aufsteigen - und wie neue dazukommen. */
export function useSchwebende(): {
  schwebende: Schwebend[];
  dazu: (zeichen: string) => void;
} {
  const [schwebende, setSchwebende] = useState<Schwebend[]>([]);
  const naechste = useRef(0);
  const uhren = useRef(new Set<number>());

  useEffect(() => {
    const alle = uhren.current;
    return () => {
      for (const uhr of alle) window.clearTimeout(uhr);
    };
  }, []);

  const dazu = useCallback((zeichen: string) => {
    const id = naechste.current++;
    // Über den rechten Rand verteilt - nicht über Frage oder Rangliste.
    const links = 4 + Math.random() * 18;
    setSchwebende((vorher) =>
      [...vorher, { id, zeichen, links }].slice(-HOECHSTENS_SICHTBAR),
    );
    const uhr = window.setTimeout(() => {
      uhren.current.delete(uhr);
      setSchwebende((vorher) => vorher.filter((s) => s.id !== id));
    }, SCHWEBEDAUER);
    uhren.current.add(uhr);
  }, []);

  return { schwebende, dazu };
}
