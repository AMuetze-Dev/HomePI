import type { DameSicht } from "../api";
import stil from "../Brettspiel.module.css";
import { Feldbrett } from "../Feldbrett";
import { besitz, brettname } from "../feldnamen";
import eigen from "./Dame.module.css";

interface Props {
  sicht: DameSicht;
  sitz: number | null;
  namen: string[];
  onTipp?: ((feld: number) => void) | undefined;
  frei?: ReadonlySet<number>;
  weg?: number[];
  ziele?: ReadonlySet<number>;
  waehlbar?: ReadonlySet<number>;
}

/** Das Damebrett; der zweite Platz sieht es von seiner Seite. */
export function Damebrett({
  sicht,
  sitz,
  namen,
  onTipp,
  frei,
  weg = [],
  ziele,
  waehlbar,
}: Props) {
  const steine = new Map(sicht.steine.map((s) => [s.feld, s]));
  const letzter = new Set(sicht.letzter ?? []);
  const geschlagen = new Set(sicht.geschlagen);
  return (
    <Feldbrett
      name="Damebrett"
      breite={8}
      hoehe={8}
      feldname={(x, y) => brettname(x, y)}
      gedreht={sitz === 2}
      onTipp={onTipp}
      frei={frei}
      brettKlasse={eigen.brett}
      feldKlasse={eigen.feld}
      feld={(i) => {
        const stein = steine.get(i);
        return {
          zustand: stein
            ? stein.dame
              ? besitz(stein.sitz, sitz, namen, "Dame", "deine Dame")
              : besitz(stein.sitz, sitz, namen)
            : undefined,
          daten: {
            dunkel: (Math.floor(i / 8) + (i % 8)) % 2 === 1,
            neu: letzter.has(i),
            geschlagen: geschlagen.has(i),
            gewaehlt: weg.includes(i),
            ziel: ziele?.has(i),
            waehlbar: waehlbar?.has(i) && weg.length === 0,
          },
          waehlbar: waehlbar?.has(i),
          gewaehlt: weg[0] === i,
          inhalt: stein && (
            <span className={stil.stein} data-sitz={stein.sitz} aria-hidden="true">
              {stein.dame && <span className={eigen.krone}>♛</span>}
            </span>
          ),
        };
      }}
    />
  );
}
