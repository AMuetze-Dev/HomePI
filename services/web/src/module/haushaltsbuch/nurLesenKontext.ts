import { createContext, useContext } from "react";

/**
 * Darf, wer hier ist, etwas ändern?
 *
 * Jede schreibende Route des Haushaltsbuchs verlangt „Verwalten". Wer es
 * nur benutzt, sah trotzdem jedes Formular - und erfuhr erst nach dem
 * Absenden, dass es nicht geht (Rundgang am 03.12.2026). Ein Kontext statt
 * einer Eigenschaft durch jede Tafel: die Formulare liegen drei Ebenen tief.
 */
export const NurLesen = createContext(false);

export function useNurLesen(): boolean {
  return useContext(NurLesen);
}

/** Der Satz für alle, die nur benutzen. Überall derselbe. */
export const NUR_LESEN_SATZ =
  "Eintragen und ändern kann, wer das Haushaltsbuch verwaltet - geben kann dir das Recht, wer die Verwaltung bedient.";
