import type { Frage } from "./api";
import { loesungstext } from "./texte";

/** Der Wert im Kategorie-Filter für Fragen ohne Kategorie. */
export const OHNE_KATEGORIE = "\u0000ohne";

/** Klein, ohne Akzente, Leerraum zusammengezogen - so tippt man suchend. */
function eben(text: string): string {
  return text
    .normalize("NFKD")
    .replace(/\p{M}/gu, "")
    .toLocaleLowerCase("de")
    .replace(/\s+/g, " ")
    .trim();
}

function suchtext(frage: Frage): string {
  const d = frage.daten;
  const teile = [frage.text, frage.kategorie, loesungstext(frage)];
  if (d.typ === "auswahl" || d.typ === "bildauswahl")
    teile.push(...d.optionen.map((o) => o.text));
  if (d.typ === "sortieren") teile.push(...d.elemente);
  if (d.typ === "zuordnen") teile.push(...d.paare.flatMap((p) => [p.links, p.rechts]));
  return eben(teile.join(" "));
}

/**
 * Ob eine Frage zu Suche und Kategorie passt. Mehrere Wörter müssen alle
 * vorkommen - "hauptstadt paris" findet genau die eine Frage.
 */
export function passt(frage: Frage, suche: string, kategorie: string): boolean {
  if (kategorie === OHNE_KATEGORIE && frage.kategorie.trim() !== "") return false;
  if (kategorie && kategorie !== OHNE_KATEGORIE && frage.kategorie !== kategorie)
    return false;
  const woerter = eben(suche).split(" ").filter(Boolean);
  if (woerter.length === 0) return true;
  const text = suchtext(frage);
  return woerter.every((wort) => text.includes(wort));
}

/** Die Kategorien eines Katalogs für den Filter - und ob es Fragen ohne gibt. */
export function kategorienVon(fragen: Frage[]): { kategorien: string[]; ohne: boolean } {
  const kategorien = new Set<string>();
  let ohne = false;
  for (const frage of fragen) {
    if (frage.kategorie.trim()) kategorien.add(frage.kategorie);
    else ohne = true;
  }
  return { kategorien: [...kategorien].sort((a, b) => a.localeCompare(b, "de")), ohne };
}
