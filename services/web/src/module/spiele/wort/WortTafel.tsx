import type { WortSicht } from "../api";
import type { TafelProps } from "../katalog";
import { Wortraster } from "./Raster";
import stil from "./Wort.module.css";

/** Beide Raster nebeneinander. Die Buchstaben stehen da - geraten wird ja das Wort des anderen. */
export function WortTafel({ sicht, namen }: TafelProps<WortSicht>) {
  return (
    <div className={stil.tafel}>
      {[1, 2].map((p) => {
        const name = namen[p - 1] ?? `Spieler ${p}`;
        const versuche = sicht.versuche[p - 1] ?? [];
        const gesucht = sicht.woerter[2 - p];
        return (
          <section key={p} className={stil.spalte} aria-label={name}>
            <h3 className={stil.ueberschrift}>
              {name}
              {sicht.phase === "verstecken"
                ? sicht.versteckt[p - 1]
                  ? " hat versteckt"
                  : " versteckt noch …"
                : gesucht
                  ? ` suchte ${gesucht}`
                  : ` rät - ${versuche.length} Versuche`}
            </h3>
            <Wortraster
              versuche={versuche}
              grenze={sicht.phase === "ende" ? versuche.length : 6}
              laenge={sicht.laenge}
              name={`Versuche von ${name}`}
            />
          </section>
        );
      })}
    </div>
  );
}
