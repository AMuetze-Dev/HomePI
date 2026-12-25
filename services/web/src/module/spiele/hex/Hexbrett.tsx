import type { CSSProperties } from "react";

import { Druckflaeche } from "../../../ui";
import type { HexSicht } from "../api";
import { besitz, punktname } from "../feldnamen";
import stil from "./Hex.module.css";

interface Props {
  sicht: HexSicht;
  sitz: number | null;
  namen: string[];
  onTipp?: ((feld: number) => void) | undefined;
  frei?: ReadonlySet<number>;
  gewaehlt?: number | null;
}

/** Welche Seite ein Randfeld einfärbt - oben/unten Platz 1, links/rechts Platz 2. */
function rand(x: number, y: number, n: number): string | undefined {
  const senkrecht = y === 0 || y === n - 1;
  const waagrecht = x === 0 || x === n - 1;
  if (senkrecht && waagrecht) return "beide";
  if (senkrecht) return "1";
  if (waagrecht) return "2";
  return undefined;
}

/**
 * Das Rautenbrett: jede Zeile ein halbes Feld weiter rechts, jedes Feld ein
 * Sechseck. Liegt im Raster aus halben Spalten wie das Halmabrett; die
 * Zeilen überlappen um ein Viertel, damit sich die Sechsecke verzahnen.
 */
export function Hexbrett({ sicht, sitz, namen, onTipp, frei, gewaehlt = null }: Props) {
  const n = sicht.groesse;
  const weg = new Set(sicht.weg);
  const spalten = 2 * n + (n - 1);
  return (
    <div
      className={stil.brett}
      role="group"
      aria-label="Hexbrett"
      style={{ "--spalten": spalten, "--zeilen": n } as CSSProperties}
    >
      {sicht.brett.map((stein, i) => {
        const x = i % n;
        const y = Math.floor(i / n);
        const zustand = besitz(stein, sitz, namen);
        const beschriftung = zustand ? `${punktname(i, n)}: ${zustand}` : punktname(i, n);
        const daten = {
          "data-stein": stein || undefined,
          "data-rand": rand(x, y, n),
          "data-neu": sicht.letzter === i || undefined,
          "data-weg": weg.has(i) || undefined,
          "data-gewaehlt": gewaehlt === i || undefined,
        };
        const lage = { gridColumn: `${2 * x + y + 1} / span 2`, gridRow: y + 1 };
        return onTipp ? (
          <Druckflaeche
            key={i}
            className={stil.zelle}
            style={lage}
            {...daten}
            aria-label={beschriftung}
            disabled={!frei?.has(i)}
            onClick={() => onTipp(i)}
          />
        ) : (
          <span
            key={i}
            className={stil.zelle}
            style={lage}
            {...daten}
            role="img"
            aria-label={beschriftung}
          />
        );
      })}
    </div>
  );
}
