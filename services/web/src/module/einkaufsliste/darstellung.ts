/** Zahlen und Tage, wie man sie in Deutschland liest. */

const EURO = new Intl.NumberFormat("de-DE", { style: "currency", currency: "EUR" });
const TAG = new Intl.DateTimeFormat("de-DE", {
  weekday: "short",
  day: "2-digit",
  month: "2-digit",
});
const ZEIT = new Intl.DateTimeFormat("de-DE", {
  day: "2-digit",
  month: "2-digit",
  hour: "2-digit",
  minute: "2-digit",
});

export function euro(betrag: number): string {
  return EURO.format(betrag);
}

/** "2026-12-17" -> "Do., 17.12." - als lokaler Tag, nicht als UTC-Mitternacht. */
export function tagLesbar(iso: string): string {
  const [jahr, monat, tag] = iso.split("-").map(Number);
  return TAG.format(new Date(jahr ?? 0, (monat ?? 1) - 1, tag ?? 1));
}

export function zeitLesbar(iso: string): string {
  return ZEIT.format(new Date(iso));
}

/** Heute als "JJJJ-MM-TT" in der Zeitzone des Geräts. */
export function heute(jetzt: Date = new Date()): string {
  const zwei = (z: number) => String(z).padStart(2, "0");
  return `${jetzt.getFullYear()}-${zwei(jetzt.getMonth() + 1)}-${zwei(jetzt.getDate())}`;
}
