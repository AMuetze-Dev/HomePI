import { useCallback, useEffect, useId, useRef, useState } from "react";

/**
 * Ein Formular, das auf Knopfdruck aufgeht - „Formular steht nicht dauernd
 * offen" (docs/08-design.md), aber ohne die Fehler, die jedes Artefakt dabei
 * selbst gemacht hat:
 *
 * - Der Knopf sagt `aria-expanded`, und worauf er sich bezieht.
 * - Der Fokus springt ins erste Feld, und die Aufklappung rollt in den
 *   Blick. In der Verwaltung ging das Formular UNTER einer langen Liste auf;
 *   wer klickte, sah nichts passieren.
 * - Beim Schließen kehrt der Fokus auf den Knopf zurück.
 *
 *     const anlegen = useAufklappung();
 *     <Knopf {...anlegen.knopf}>Konto anlegen</Knopf>
 *     <Aufklappung {...anlegen.bereich} titel="Konto anlegen">…</Aufklappung>
 *
 * `anlegen.schliessen` nach dem Speichern oder für „Abbrechen".
 */
export function useAufklappung(kennung?: string) {
  const eigene = useId();
  const id = kennung ?? eigene;
  const [offen, setOffen] = useState(false);
  const knopfRef = useRef<HTMLButtonElement>(null);
  const zurueck = useRef(false);

  const schliessen = useCallback(() => {
    zurueck.current = true;
    setOffen(false);
  }, []);
  const oeffnen = useCallback(() => setOffen(true), []);

  useEffect(() => {
    if (!offen && zurueck.current) {
      zurueck.current = false;
      knopfRef.current?.focus();
    }
  }, [offen]);

  return {
    offen,
    oeffnen,
    schliessen,
    knopf: {
      ref: knopfRef,
      "aria-expanded": offen,
      "aria-controls": id,
      onClick: () => (offen ? schliessen() : oeffnen()),
    },
    bereich: { id, offen, onSchliessen: schliessen },
  };
}
