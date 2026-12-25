import type { BackgammonSicht } from "../api";

/** Wo Zunge `i` im Bild steht, für den, der unten sitzt. */
export function ort(i: number, unten: number): { zeile: 1 | 2; spalte: number } {
  const d = unten === 1 ? i : 23 - i;
  if (d <= 5) return { zeile: 2, spalte: 13 - d };
  if (d <= 11) return { zeile: 2, spalte: 12 - d };
  if (d <= 17) return { zeile: 1, spalte: d - 11 };
  return { zeile: 1, spalte: d - 10 };
}

/** Die Zungennummer aus Sicht dessen, der schaut: Zunge 1 ist die letzte vor dem Ziel. */
export function nummer(i: number, sitz: number): number {
  return sitz === 1 ? i + 1 : 24 - i;
}

export function steineSatz(n: number, eigen: boolean, name: string): string {
  if (n === 0) return "leer";
  if (eigen) return n === 1 ? "1 dein Stein" : `${n} deine Steine`;
  return n === 1 ? `1 Stein von ${name}` : `${n} Steine von ${name}`;
}

/** Die Würfel des Wurfs, ein Pasch viermal - und welche schon gesetzt sind. */
export function wuerfelListe(
  sicht: BackgammonSicht,
): { augen: number; gesetzt: boolean }[] {
  const [a = 0, b = 0] = sicht.wurf;
  const alle = a === b ? [a, a, a, a] : [a, b];
  const rest = [...sicht.wuerfel];
  return alle.map((augen) => {
    const k = rest.indexOf(augen);
    if (k >= 0) rest.splice(k, 1);
    return { augen, gesetzt: k < 0 };
  });
}

/** Wer zuletzt nicht ziehen konnte - aus Sicht dieses Geräts. */
export function verfallenSatz(verfallen: number[], sitz: number | null, namen: string[]) {
  if (!verfallen.length) return null;
  return verfallen
    .map((p) =>
      p === sitz
        ? "Du konntest nicht ziehen."
        : `${namen[p - 1] ?? "Dein Gegenüber"} konnte nicht ziehen.`,
    )
    .join(" ");
}
