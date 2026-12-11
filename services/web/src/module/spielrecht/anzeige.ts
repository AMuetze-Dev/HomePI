import type { Auftrag } from "./api";

export function offen(auftrag: Auftrag | undefined | null): auftrag is Auftrag {
  return !!auftrag && (auftrag.zustand === "angefordert" || auftrag.zustand === "laeuft");
}

export function datumDeutsch(iso: string): string {
  const [jahr, monat, tag] = iso.split("-");
  return `${tag}.${monat}.${jahr}`;
}

const WOCHENTAG = ["So", "Mo", "Di", "Mi", "Do", "Fr", "Sa"];

export function wochentag(iso: string): string {
  return WOCHENTAG[new Date(`${iso}T12:00:00`).getDay()] ?? "";
}

/** „Sa 12.12.2026“ */
export function tagDeutsch(iso: string): string {
  return `${wochentag(iso)} ${datumDeutsch(iso)}`;
}

export function paarung(spiel: { heim: string; gast: string; kennung: string }): string {
  if (spiel.heim || spiel.gast) return `${spiel.heim || "?"} – ${spiel.gast || "?"}`;
  return `Spiel ${spiel.kennung.slice(-8)}`;
}
