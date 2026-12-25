import type { KreuzSicht } from "../api";
import stil from "../Brettspiel.module.css";
import type { TafelProps } from "../katalog";
import { fertigSatz, wortName } from "./kreuz";
import { Kreuzgitter } from "./Kreuzgitter";
import eigen from "./Kreuz.module.css";

/** Auf dem Fernseher das Gitter - die Hinweise erst am Ende. */
export function KreuzTafel({ sicht, namen }: TafelProps<KreuzSicht>) {
  const vorbei = sicht.loesung !== null;
  return (
    <div className={stil.tafel}>
      <p className={stil.auftrag}>{fertigSatz(sicht)}</p>
      <Kreuzgitter sicht={sicht} sitz={null} namen={namen} />
      {vorbei && (
        <ul className={eigen.aufloesung} aria-label="Hinweise">
          {sicht.woerter.map((w) => (
            <li key={wortName(w)}>
              <strong>{wortName(w)}</strong>: {w.hinweis}
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
