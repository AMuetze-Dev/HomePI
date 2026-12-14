import type { Eintrag, Stand } from "./api";

/**
 * Was der Benutzer schon getan hat, der Server aber noch nicht bestätigt.
 *
 * Die Seite zeigt es sofort - über den Stand vom Server gelegt. Antwortet
 * der Server, fällt das Vorhaben weg, und sein Stand gilt wieder. Lehnt er
 * ab, steht damit von selbst wieder da, was vorher war.
 */
export interface Vorhaben {
  /** Neue Anzahl je Eintrag. */
  anzahl: Record<string, number>;
  /** Eintraege, die schon nicht mehr zu sehen sind. */
  entfernt: string[];
  /** Eben eingetragen - vorläufig, bis der Server sie in seinem Stand hat. */
  neu: Eintrag[];
  /** "Erledigte entfernen" ist gedrückt. */
  erledigteWeg: boolean;
}

export function keinVorhaben(): Vorhaben {
  return { anzahl: {}, entfernt: [], neu: [], erledigteWeg: false };
}

export function istLeer(v: Vorhaben): boolean {
  return (
    Object.keys(v.anzahl).length === 0 &&
    v.entfernt.length === 0 &&
    v.neu.length === 0 &&
    !v.erledigteWeg
  );
}

/** Der Stand, wie er nach allen Vorhaben aussieht. Rein. */
export function mitVorhaben(stand: Stand, v: Vorhaben): Stand {
  if (istLeer(v)) return stand;
  const bekannt = new Set(stand.eintraege.map((e) => e.id));
  const eintraege = [...stand.eintraege, ...v.neu.filter((n) => !bekannt.has(n.id))]
    .filter((e) => !v.entfernt.includes(e.id))
    .filter((e) => !(v.erledigteWeg && e.erledigt))
    .map((e) => (e.id in v.anzahl ? { ...e, anzahl: v.anzahl[e.id] ?? e.anzahl } : e));
  return { ...stand, eintraege };
}
