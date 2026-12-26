import type { Wissen } from "../api";
import { FARBNAME } from "../farbkarten/farbkarten";

export const FARBEN = ["rot", "gelb", "gruen", "blau", "weiss"];

/** Was eine Karte über sich weiß - vorgelesen. */
export function wissenSatz(w: Wissen): string {
  const teile: string[] = [];
  teile.push(w.farbe ? (FARBNAME[w.farbe] ?? w.farbe) : "Farbe unbekannt");
  teile.push(w.zahl ? String(w.zahl) : "Zahl unbekannt");
  if (!w.farbe && w.nicht_farben.length)
    teile.push(`nicht ${w.nicht_farben.map((f) => FARBNAME[f] ?? f).join(", ")}`);
  if (!w.zahl && w.nicht_zahlen.length) teile.push(`nicht ${w.nicht_zahlen.join(", ")}`);
  return teile.join(", ");
}
