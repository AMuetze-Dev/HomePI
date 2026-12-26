import { useState } from "react";

import { Druckflaeche } from "../../../ui";
import type { RennSicht, SudokuSicht } from "../api";
import brett from "../Brettspiel.module.css";
import type { SpielerProps } from "../katalog";
import { Sudokubrett } from "../sudoku/Sudokubrett";
import eigen from "../sudoku/Sudoku.module.css";
import { useZug } from "../useZug";
import { Fortschritt } from "./Fortschritt";
import { alsSudoku } from "./wettlauf";

/**
 * Sudoku-Rennen am Handy: das eigene Gitter, darüber wie weit der andere
 * ist. Seine Zahlen sieht man nicht - nur, wie viele.
 */
export function RennSpieler({ sicht, sitz, namen, ziehe }: SpielerProps<RennSicht>) {
  const { sende, fehler, arbeitet } = useZug(ziehe);
  const [gewaehlt, setGewaehlt] = useState<number | null>(null);
  const vorbei = sicht.loesung !== null;
  const aus = arbeitet || gewaehlt === null || vorbei;
  const brettSicht: SudokuSicht = alsSudoku(sicht, sitz);
  const meine = sicht.fortschritt[sitz - 1] ?? 0;

  return (
    <div className={brett.spiel}>
      <Fortschritt sicht={sicht} namen={namen} sitz={sitz} />
      <p className={brett.auftrag} aria-live="polite">
        {vorbei
          ? "Die Lösung steht im Gitter."
          : gewaehlt === null
            ? "Feld antippen, dann die Zahl."
            : meine === sicht.offen
              ? sicht.konflikte.length > 0
                ? "Alles ausgefüllt - aber rote Zahlen sind doppelt."
                : "Alles ausgefüllt - aber noch nicht richtig."
              : `Noch ${sicht.offen - meine} Felder frei.`}
      </p>
      <Sudokubrett
        sicht={brettSicht}
        sitz={sitz}
        namen={namen}
        gewaehlt={gewaehlt}
        gesperrt={vorbei}
        onWahl={(feld) => setGewaehlt(feld === gewaehlt ? null : feld)}
      />
      {!vorbei && (
        <div className={eigen.zahlen} role="group" aria-label="Zahlen">
          {[1, 2, 3, 4, 5, 6, 7, 8, 9].map((n) => (
            <Druckflaeche
              key={n}
              className={eigen.zahl}
              disabled={aus}
              onClick={() =>
                gewaehlt !== null &&
                void sende({ art: "eintragen", feld: gewaehlt, zahl: n })
              }
            >
              {n}
            </Druckflaeche>
          ))}
          <Druckflaeche
            className={eigen.zahl}
            disabled={aus}
            aria-label="Löschen"
            onClick={() =>
              gewaehlt !== null &&
              void sende({ art: "eintragen", feld: gewaehlt, zahl: 0 })
            }
          >
            ⌫
          </Druckflaeche>
        </div>
      )}
      <p className={brett.fehler} role="alert">
        {fehler}
      </p>
    </div>
  );
}
