import { useState } from "react";

import { Druckflaeche, Knopf, Knopfzeile, Segmentwahl } from "../../../ui";
import type { SudokuSicht } from "../api";
import stil from "../Brettspiel.module.css";
import type { SpielerProps } from "../katalog";
import { useZug } from "../useZug";
import { Sudokubrett } from "./Sudokubrett";
import { sudokuStand } from "./sudoku";
import eigen from "./Sudoku.module.css";

type Modus = "eintragen" | "notiz";

const MODI = [
  { wert: "eintragen", wort: "Zahl" },
  { wert: "notiz", wort: "Notiz" },
] as const;

/**
 * Sudoku am Handy: Feld antippen, dann die Zahl. Beide schreiben
 * gleichzeitig ins selbe Gitter.
 */
export function SudokuSpieler({ sicht, sitz, namen, ziehe }: SpielerProps<SudokuSicht>) {
  const { sende, fehler, arbeitet } = useZug(ziehe);
  const [gewaehlt, setGewaehlt] = useState<number | null>(null);
  const [modus, setModus] = useState<Modus>("eintragen");
  const vorbei = sicht.loesung !== null;
  const aus = arbeitet || gewaehlt === null || vorbei;

  function tippe(zahl: number) {
    if (gewaehlt === null) return;
    void sende({ art: modus, feld: gewaehlt, zahl });
  }

  return (
    <div className={stil.spiel}>
      <p className={stil.auftrag} aria-live="polite">
        {vorbei
          ? "Die Lösung steht im Gitter."
          : gewaehlt === null
            ? "Feld antippen, dann die Zahl."
            : sudokuStand(sicht)}
      </p>
      <Sudokubrett
        sicht={sicht}
        sitz={sitz}
        namen={namen}
        gewaehlt={gewaehlt}
        gesperrt={vorbei}
        onWahl={(feld) => setGewaehlt(feld === gewaehlt ? null : feld)}
      />
      {!vorbei && (
        <>
          <Segmentwahl
            beschriftung="Was ein Tipp einträgt"
            optionen={MODI}
            wert={modus}
            beiWahl={setModus}
          />
          <div className={eigen.zahlen} role="group" aria-label="Zahlen">
            {[1, 2, 3, 4, 5, 6, 7, 8, 9].map((n) => (
              <Druckflaeche
                key={n}
                className={eigen.zahl}
                disabled={aus}
                onClick={() => tippe(n)}
              >
                {n}
              </Druckflaeche>
            ))}
            <Druckflaeche
              className={eigen.zahl}
              disabled={aus}
              aria-label="Löschen"
              onClick={() => tippe(0)}
            >
              ⌫
            </Druckflaeche>
          </div>
        </>
      )}
      <p className={stil.fehler} role="alert">
        {fehler}
      </p>
      {!vorbei && (
        <Knopfzeile>
          <Knopf
            auspraegung="sekundaer"
            groesse="sm"
            disabled={arbeitet}
            onClick={() => void sende({ art: "pruefen" })}
          >
            Fehler zeigen
          </Knopf>
          {sicht.pruefungen > 0 && (
            <span className={eigen.leise}>{sicht.pruefungen}× nachgesehen</span>
          )}
        </Knopfzeile>
      )}
    </div>
  );
}
