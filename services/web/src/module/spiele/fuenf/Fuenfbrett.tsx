import type { FuenfSicht } from "../api";
import stil from "../Brettspiel.module.css";
import { Feldbrett } from "../Feldbrett";
import { besitz, punktname } from "../feldnamen";
import eigen from "./Fuenf.module.css";

interface Props {
  sicht: FuenfSicht;
  sitz: number | null;
  namen: string[];
  onTipp?: ((feld: number) => void) | undefined;
  frei?: ReadonlySet<number>;
  gewaehlt?: number | null;
}

export function Fuenfbrett({ sicht, sitz, namen, onTipp, frei, gewaehlt = null }: Props) {
  const reihe = new Set(sicht.reihe);
  return (
    <Feldbrett
      name="Spielbrett"
      breite={sicht.groesse}
      hoehe={sicht.groesse}
      feldname={(x, y) => punktname(y * sicht.groesse + x, sicht.groesse)}
      onTipp={onTipp}
      frei={frei}
      brettKlasse={eigen.brett}
      feldKlasse={eigen.feld}
      feld={(i) => {
        const stein = sicht.brett[i] ?? 0;
        return {
          zustand: besitz(stein, sitz, namen),
          daten: {
            neu: sicht.letzter === i,
            reihe: reihe.has(i),
            gewaehlt: gewaehlt === i,
          },
          inhalt: stein ? (
            <span className={stil.stein} data-sitz={stein} aria-hidden="true" />
          ) : undefined,
        };
      }}
    />
  );
}
