import type { FeldSicht, SchiffeSicht } from "../api";
import type { Zelle } from "../Raster";

const WORT = { wasser: "Wasser", treffer: "Treffer", versenkt: "Versenkt" } as const;

/** Welche Felder ein Schiff belegt. */
export function belegt(s: { x: number; y: number; laenge: number; waagrecht: boolean }) {
  return Array.from({ length: s.laenge }, (_, i) =>
    s.waagrecht ? `${s.x + i},${s.y}` : `${s.x},${s.y + i}`,
  );
}

/**
 * Was auf jedem Feld liegt, so weit es dieses Gerät wissen darf. Der Server
 * hat schon ausgesiebt: Fremde Schiffe stehen hier nur, wenn sie versenkt
 * sind oder die Partie vorbei ist.
 */
export function zellen(
  feld: FeldSicht,
  letzter: SchiffeSicht["letzter_schuss"],
  nummer: number,
): (x: number, y: number) => Zelle {
  const schiffe = new Map<string, number>();
  feld.schiffe.forEach((s, i) => belegt(s).forEach((ort) => schiffe.set(ort, i)));
  const schuesse = new Map(feld.schuesse.map((s) => [`${s.x},${s.y}`, s.ergebnis]));
  return (x, y) => {
    const ort = `${x},${y}`;
    const schuss = schuesse.get(ort);
    const schiff = schiffe.has(ort);
    const neu =
      letzter !== null && letzter.sitz !== nummer && letzter.x === x && letzter.y === y;
    if (schuss) return { art: schuss, zustand: WORT[schuss], neu };
    if (schiff) return { art: "schiff", zustand: "Schiff" };
    return { frei: true };
  };
}
