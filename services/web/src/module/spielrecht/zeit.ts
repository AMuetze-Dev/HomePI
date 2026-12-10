/** Zeitangaben, wie ein Trainer sie vor dem Anpfiff liest. */

function zweistellig(n: number): string {
  return String(n).padStart(2, "0");
}

function tagesbeginn(d: Date): number {
  return new Date(d.getFullYear(), d.getMonth(), d.getDate()).getTime();
}

const TAG = 24 * 60 * 60 * 1000;

/**
 * „vor 5 Minuten“, „heute um 18:30“, „am 07.12.2026 um 18:30“.
 *
 * Ob ein Ergebnis noch gilt, hängt daran, ob seither jemand die Aufstellung
 * geändert hat - das weiß nur der Trainer. Er soll das Alter deshalb ohne
 * Rechnen sehen.
 */
export function wannGeprueft(iso: string, jetzt: Date = new Date()): string {
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return "";
  const minuten = Math.floor((jetzt.getTime() - d.getTime()) / 60_000);
  if (minuten < 1) return "gerade eben";
  if (minuten < 60) return `vor ${minuten} ${minuten === 1 ? "Minute" : "Minuten"}`;
  const uhr = `${zweistellig(d.getHours())}:${zweistellig(d.getMinutes())}`;
  const tage = Math.round((tagesbeginn(jetzt) - tagesbeginn(d)) / TAG);
  if (tage === 0) return `heute um ${uhr}`;
  if (tage === 1) return `gestern um ${uhr}`;
  return `am ${zweistellig(d.getDate())}.${zweistellig(d.getMonth() + 1)}.${d.getFullYear()} um ${uhr}`;
}

/** Vor dem heutigen Tag gespielt? Ein Spiel von heute zählt noch als kommend. */
export function istVorbei(datum: string | null, jetzt: Date = new Date()): boolean {
  if (!datum) return false;
  const [jahr, monat, tag] = datum.split("-").map(Number);
  if (!jahr || !monat || !tag) return false;
  return new Date(jahr, monat - 1, tag).getTime() < tagesbeginn(jetzt);
}

/** Angepfiffen? Ohne Anstoßzeit zählt der ganze Spieltag. */
export function hatBegonnen(
  datum: string | null,
  uhrzeit: string,
  jetzt: Date = new Date(),
): boolean {
  if (!datum) return false;
  if (istVorbei(datum, jetzt)) return true;
  const heute = `${jetzt.getFullYear()}-${zweistellig(jetzt.getMonth() + 1)}-${zweistellig(jetzt.getDate())}`;
  if (datum !== heute) return false;
  return uhrzeit <= `${zweistellig(jetzt.getHours())}:${zweistellig(jetzt.getMinutes())}`;
}
