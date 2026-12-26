import type { FlugSicht } from "../api";
import { Farbkarte } from "../farbkarten/Farbkarte";
import { FARBNAME } from "../farbkarten/farbkarten";
import stil from "../farbkarten/Farbkarten.module.css";
import { FARBEN } from "./blindflug";

/** Die fünf Reihen in der Mitte, Hinweise, Blitze und was übrig ist. */
export function FlugMitte({ sicht }: { sicht: FlugSicht }) {
  return (
    <>
      <div className={stil.wahl} role="status" aria-label="Stand">
        <span className={stil.marke}>Hinweise: {sicht.hinweise} von 8</span>
        <span className={stil.marke} data-dringend={sicht.blitze >= 2 || undefined}>
          Blitze: {sicht.blitze} von 3
        </span>
        <span className={stil.marke}>Stapel: {sicht.stapel}</span>
        <span className={stil.marke}>Punkte: {sicht.punkte}</span>
        {sicht.rest_zuege !== null && (
          <span className={stil.marke} data-dringend>
            Noch {sicht.rest_zuege} {sicht.rest_zuege === 1 ? "Zug" : "Züge"}
          </span>
        )}
      </div>
      <div className={stil.mitte} role="group" aria-label="Reihen">
        {FARBEN.map((f) => {
          const hoch = sicht.reihen[f] ?? 0;
          return (
            <Farbkarte
              key={f}
              karte={null}
              farbe={f}
              wert={hoch === 0 ? "" : String(hoch)}
              name={`Reihe ${FARBNAME[f]}: ${hoch === 0 ? "leer" : `bis ${hoch}`}`}
            />
          );
        })}
      </div>
    </>
  );
}
