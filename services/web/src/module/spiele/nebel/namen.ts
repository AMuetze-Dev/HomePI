import type { NebelSicht } from "../api";

/** Wie eine Figur heißt: „Krone", „3". */
export function figurName(staerke: number): string {
  return staerke === 0 ? "Krone" : String(staerke);
}

/** „Lisas", aber „Hans'". */
function genitiv(name: string): string {
  return /[sxzß]$/i.test(name) ? `${name}'` : `${name}s`;
}

/** Was vom letzten Kampf zu erzählen ist - aus Sicht dieses Geräts. */
export function kampfSatz(
  sicht: NebelSicht,
  sitz: number | null,
  namen: string[],
): string | null {
  const k = sicht.kampf;
  if (!k) return null;
  const angreifer = namen[k.sitz - 1] ?? `Spieler ${k.sitz}`;
  const verteidiger = namen[2 - k.sitz] ?? `Spieler ${3 - k.sitz}`;
  const ich = sitz === k.sitz;
  const du = sitz !== null && sitz !== k.sitz;
  const a = ich
    ? `Deine ${figurName(k.angreifer)}`
    : `${genitiv(angreifer)} ${figurName(k.angreifer)}`;
  const v = du
    ? `deine ${figurName(k.verteidiger)}`
    : `${ich ? `die ${figurName(k.verteidiger)} von ${verteidiger}` : `${genitiv(verteidiger)} ${figurName(k.verteidiger)}`}`;
  switch (k.ausgang) {
    case "krone":
      return `${a} erbeutet die Krone!`;
    case "angreifer":
      return `${a} schlägt ${v}.`;
    case "verteidiger":
      return `${a} scheitert an ${v}.`;
    case "beide":
      return `${a} und ${v} fallen beide.`;
  }
}
