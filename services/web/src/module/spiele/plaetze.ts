import type { Modus, SpielInfo, Tischstand } from "./api";

/**
 * Wer am Tisch sitzt und was das erlaubt - ohne Netz, ohne React.
 *
 * Duelle und Teamwork brauchen Platz 1 und 2, allein geht immer, 2 gegen 2
 * braucht alle vier. Was nicht geht, sagt einen Satz statt eines grauen
 * Knopfs ohne Erklärung.
 */

export const PLAETZE = 4;

/** Platz 1 und 3 sind Team 1, Platz 2 und 4 Team 2. */
export function teamVon(sitz: number): number {
  return sitz % 2 === 1 ? 1 : 2;
}

export function besetzt(stand: Tischstand): number[] {
  return stand.sitze.filter((s) => s.name !== null).map((s) => s.nummer);
}

/** Platz 1 und 2 - das Paar, das Duelle und Teamwork spielt. */
export function paarDa(stand: Tischstand): boolean {
  const da = besetzt(stand);
  return da.includes(1) && da.includes(2);
}

export function tischVoll(stand: Tischstand): boolean {
  return besetzt(stand).length >= PLAETZE;
}

/** Spielt dieses Gerät die laufende Partie mit - oder schaut es zu? */
export function spieltMit(stand: Tischstand): boolean {
  return stand.mein_sitz !== null && stand.spieler.includes(stand.mein_sitz);
}

/** Ein Spiel des Tages zum Vergleichen: Jeder spielt es für sich, auch allein. */
export function istTagesspiel(spiel: SpielInfo | undefined): boolean {
  return Boolean(spiel?.tagesgebunden) && spiel?.modus !== "einzel";
}

/**
 * Warum ein Spiel gerade nicht geht - `null`, wenn es geht. Ein Spiel des
 * Tages spielt jeder für sich; verglichen wird später am gemeinsamen Tisch.
 */
export function hinderungsgrund(
  modus: Modus,
  stand: Tischstand,
  tagesgebunden = false,
): string | null {
  if (modus === "einzel") return null;
  if (tagesgebunden && modus !== "teams") return null;
  if (modus === "teams") {
    const fehlen = PLAETZE - besetzt(stand).length;
    if (fehlen <= 0) return null;
    return fehlen === 1
      ? "Für 2 gegen 2 fehlt noch eine Person am Tisch."
      : `Für 2 gegen 2 fehlen noch ${fehlen} Personen am Tisch.`;
  }
  if (paarDa(stand)) return null;
  return "Dafür braucht es zwei am Tisch - lade jemanden ein.";
}

/**
 * Ein Spiel per Los - aus dem, was gerade geht, und ohne das zuletzt
 * gespielte, wenn es eine Wahl gibt.
 */
export function zufallsSpiel(
  spiele: SpielInfo[],
  stand: Tischstand,
  modus: Modus,
  zufall: () => number = Math.random,
): SpielInfo | null {
  const moeglich = spiele.filter(
    (s) => s.modus === modus && hinderungsgrund(s.modus, stand, s.tagesgebunden) === null,
  );
  const ohneLetztes = moeglich.filter((s) => s.kennung !== stand.spiel);
  const auswahl = ohneLetztes.length > 0 ? ohneLetztes : moeglich;
  if (auswahl.length === 0) return null;
  return auswahl[Math.floor(zufall() * auswahl.length)] ?? auswahl[0] ?? null;
}

/** „Heute 2 : 1" - nur, wenn heute an diesem Tisch schon etwas zählte. */
export function abendSatz(stand: Tischstand): string | null {
  const abend = stand.abend;
  const [a, b] = stand.sitze;
  if (!abend || abend.partien === 0 || !a?.name || !b?.name) return null;
  const remis = abend.remis > 0 ? `, ${abend.remis} unentschieden` : "";
  return `Heute: ${a.name} ${abend.siege[0]} : ${abend.siege[1]} ${b.name}${remis}`;
}

/** Die Namen eines Teams: „Aaron & Tom". */
export function teamNamen(stand: Tischstand, team: number): string {
  return stand.sitze
    .filter((s) => s.name !== null && teamVon(s.nummer) === team)
    .map((s) => s.name)
    .join(" & ");
}
