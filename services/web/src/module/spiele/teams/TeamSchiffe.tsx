import type { TeamSchiffeSicht } from "../api";
import type { SpielerProps, TafelProps } from "../katalog";
import { teamVon } from "../plaetze";
import { SchiffeSpieler } from "../schiffe/SchiffeSpieler";
import { SchiffeTafel } from "../schiffe/SchiffeTafel";
import { teamName } from "./teams";

function wer(namen: string[], sitz: number, schuetze: number): string {
  if (schuetze === sitz) return "Du schießt";
  const name = namen[schuetze - 1] ?? `Platz ${schuetze}`;
  return teamVon(schuetze) === teamVon(sitz)
    ? `${name} schießt für euer Team`
    : `${name} schießt`;
}

/**
 * Schiffe im Team: die Ansicht des Duells, mit dem Team als Spieler. Die
 * Flotte stellen beide im Team zusammen auf; geschossen wird reihum.
 */
export function TeamSchiffeSpieler({
  sicht,
  sitz,
  namen,
  ziehe,
}: SpielerProps<TeamSchiffeSicht>) {
  const team = teamVon(sitz);
  return (
    <SchiffeSpieler
      sicht={sicht.schiffe}
      sitz={team}
      namen={[teamName(namen, 1), teamName(namen, 2)]}
      ziehe={ziehe}
      schuetze={
        sicht.schuetze === null
          ? undefined
          : { darf: sicht.schuetze === sitz, satz: wer(namen, sitz, sicht.schuetze) }
      }
    />
  );
}

export function TeamSchiffeTafel({ sicht, namen }: TafelProps<TeamSchiffeSicht>) {
  return (
    <SchiffeTafel
      sicht={sicht.schiffe}
      namen={[teamName(namen, 1), teamName(namen, 2)]}
    />
  );
}
