export { useBasisAdresse } from "../gemeinsam/adresse";

/** Die Adresse, unter der Mitspieler direkt in diese Runde kommen. */
export function beitrittsAdresse(basis: string, code: string): string {
  return `${basis.replace(/\/+$/, "")}/modul/quiz/spielen?code=${code}`;
}

/** Die Adresse, unter der ein anderes Gerät die Leitung übernimmt. */
export function leitungsAdresse(basis: string, moderatorcode: string): string {
  return `${basis.replace(/\/+$/, "")}/modul/quiz/leiten?zugang=${encodeURIComponent(moderatorcode)}`;
}

/** Die eigene Spieleransicht - innerhalb der Anwendung. */
export function spielerAdresse(code: string): string {
  return `/modul/quiz/spielen?code=${code}`;
}

/** Die Anzeigetafel einer Runde - innerhalb der Anwendung. */
export function tafelAdresse(code: string): string {
  return `/modul/quiz/tafel?code=${code}`;
}
