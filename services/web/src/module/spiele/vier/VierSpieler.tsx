import { useState, type CSSProperties } from "react";

import { meldung } from "../../../api/client";
import { Druckflaeche } from "../../../ui";
import type { VierSicht } from "../api";
import type { SpielerProps } from "../katalog";
import { Dran } from "../Teile";
import { Brett } from "./Brett";
import stil from "./Vier.module.css";

/**
 * Vier gewinnt am Handy: über jeder Spalte ein Knopf zum Einwerfen. Der
 * Stein fällt auf dem Server - hier erscheint er, sobald die Antwort da ist.
 */
export function VierSpieler({
  sicht,
  sitz,
  namen,
  ziehe,
  zugrecht,
}: SpielerProps<VierSicht>) {
  const [fehler, setFehler] = useState("");
  const [arbeitet, setArbeitet] = useState(false);
  const dran = sicht.dran === sitz && (zugrecht?.darf ?? true);

  async function wirf(spalte: number) {
    setFehler("");
    setArbeitet(true);
    try {
      await ziehe({ art: "einwurf", spalte });
    } catch (f) {
      setFehler(meldung(f));
    } finally {
      setArbeitet(false);
    }
  }

  return (
    <div className={stil.spiel}>
      <Dran dran={sicht.dran} sitz={sitz} namen={namen} zugrecht={zugrecht} />
      <div
        className={stil.einwurf}
        style={{ "--spalten": sicht.breite } as CSSProperties}
      >
        {Array.from({ length: sicht.breite }, (_, x) => (
          <Druckflaeche
            key={x}
            className={stil.pfeil}
            data-sitz={sitz}
            aria-label={`In Spalte ${x + 1} einwerfen`}
            disabled={!dran || arbeitet || (sicht.brett[0]?.[x] ?? 0) !== 0}
            onClick={() => void wirf(x)}
          >
            <span aria-hidden="true">▼</span>
          </Druckflaeche>
        ))}
      </div>
      <Brett sicht={sicht} namen={namen} />
      <p className={stil.fehler} role="alert">
        {fehler}
      </p>
    </div>
  );
}
