import { useState } from "react";

import { Knopf } from "../../ui";
import stil from "./Statistik.module.css";

const ANFANGS = 10;

/**
 * Eine lange Rangliste beginnt mit ihren ersten zehn. Achtundzwanzig
 * Mannschaften am Stück schieben alles darunter aus dem Bild.
 */
export function useGekuerzt<T>(zeilen: readonly T[]) {
  const [alle, setAlle] = useState(false);
  // Für zwei versteckte Zeilen lohnt kein Knopf.
  const kuerzbar = zeilen.length > ANFANGS + 2;
  return {
    sichtbar: kuerzbar && !alle ? zeilen.slice(0, ANFANGS) : zeilen,
    knopf: kuerzbar && (
      <div className={stil.mehr}>
        <Knopf groesse="sm" auspraegung="leise" onClick={() => setAlle(!alle)}>
          {alle ? "Weniger zeigen" : `Alle ${zeilen.length} zeigen`}
        </Knopf>
      </div>
    ),
  };
}
