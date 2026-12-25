import type { ReversiSicht } from "../api";
import stil from "../Brettspiel.module.css";
import { Feldbrett } from "../Feldbrett";
import { besitz, brettname } from "../feldnamen";
import eigen from "./Reversi.module.css";

interface Props {
  sicht: ReversiSicht;
  sitz: number | null;
  namen: string[];
  onTipp?: ((feld: number) => void) | undefined;
  frei?: ReadonlySet<number>;
}

export function Reversibrett({ sicht, sitz, namen, onTipp, frei }: Props) {
  const ziele = new Set(sicht.ziele);
  const gedreht = new Set(sicht.gedreht);
  return (
    <Feldbrett
      name="Reversibrett"
      breite={8}
      hoehe={8}
      feldname={(x, y) => brettname(x, y)}
      onTipp={onTipp}
      frei={frei}
      brettKlasse={eigen.brett}
      feldKlasse={eigen.feld}
      feld={(i) => {
        const stein = sicht.brett[i] ?? 0;
        return {
          zustand: besitz(stein, sitz, namen),
          daten: {
            ziel: ziele.has(i),
            neu: sicht.letzter === i,
            gedreht: gedreht.has(i),
          },
          inhalt: stein ? (
            <span className={stil.stein} data-sitz={stein} aria-hidden="true" />
          ) : undefined,
        };
      }}
    />
  );
}
