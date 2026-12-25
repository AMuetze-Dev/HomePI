import type { GoSicht } from "../api";
import { farbe } from "./farbe";
import { Feldbrett } from "../Feldbrett";
import { besitz, punktname } from "../feldnamen";
import stil from "./Go.module.css";

interface Props {
  sicht: GoSicht;
  sitz: number | null;
  namen: string[];
  onTipp?: ((feld: number) => void) | undefined;
  frei?: ReadonlySet<number>;
  gewaehlt?: number | null;
}

/** Das Goban: Gespielt wird auf den Schnittpunkten, am Rand enden die Linien. */
export function Gobrett({ sicht, sitz, namen, onTipp, frei, gewaehlt = null }: Props) {
  const n = sicht.groesse;
  return (
    <Feldbrett
      name="Goban"
      breite={n}
      hoehe={n}
      feldname={(x, y) => punktname(y * n + x, n)}
      onTipp={onTipp}
      frei={frei}
      brettKlasse={stil.brett}
      feldKlasse={stil.feld}
      feld={(i) => {
        const stein = sicht.brett[i] ?? 0;
        const x = i % n;
        const y = Math.floor(i / n);
        const gebiet = sicht.gebiet && !stein ? (sicht.gebiet[i] ?? 0) : 0;
        const wer = besitz(stein, sitz, namen);
        return {
          zustand: stein
            ? `${farbe(sicht, stein)}, ${wer}`
            : gebiet
              ? `Gebiet von ${gebiet === sitz ? "dir" : (namen[gebiet - 1] ?? "")}`
              : undefined,
          daten: {
            links: x === 0,
            rechts: x === n - 1,
            oben: y === 0,
            unten: y === n - 1,
            neu: sicht.letzter === i,
            gewaehlt: gewaehlt === i,
            gebiet: gebiet ? farbe(sicht, gebiet) : undefined,
          },
          inhalt: stein ? (
            <span
              className={stil.stein}
              data-farbe={farbe(sicht, stein)}
              aria-hidden="true"
            />
          ) : undefined,
        };
      }}
    />
  );
}
