import type { Wertung, WortVersuch } from "../api";
import stil from "./Wort.module.css";

const WORT: Record<Wertung, string> = {
  richtig: "richtig",
  anderswo: "kommt vor, aber woanders",
  nicht: "kommt nicht vor",
};

function beschreibe(v: WortVersuch) {
  const teile = [...v.wort].map((b, i) => `${b} ${WORT[v.wertung[i] ?? "nicht"]}`);
  return `${v.wort}: ${teile.join(", ")}`;
}

/** Die Versuche eines Spielers, je Buchstabe gefärbt; leere Zeilen bis zur Grenze. */
export function Wortraster({
  versuche,
  grenze,
  laenge,
  name,
  klein = false,
}: {
  versuche: WortVersuch[];
  grenze: number;
  laenge: number;
  name: string;
  klein?: boolean;
}) {
  const leer = Math.max(0, grenze - versuche.length);
  return (
    <ol className={stil.raster} data-klein={klein || undefined} aria-label={name}>
      {versuche.map((v, i) => (
        <li
          key={i}
          className={stil.zeile}
          aria-label={`Versuch ${i + 1}: ${beschreibe(v)}`}
        >
          {[...v.wort].map((b, k) => (
            <span
              key={k}
              className={stil.buchstabe}
              data-wertung={v.wertung[k]}
              aria-hidden
            >
              {b}
            </span>
          ))}
        </li>
      ))}
      {Array.from({ length: leer }, (_, i) => (
        <li key={`leer-${i}`} className={stil.zeile} aria-hidden>
          {Array.from({ length: laenge }, (_, k) => (
            <span key={k} className={stil.buchstabe} />
          ))}
        </li>
      ))}
    </ol>
  );
}
