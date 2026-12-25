import type { NebelSicht } from "../api";
import { Feldbrett } from "../Feldbrett";
import { brettname } from "../feldnamen";
import { figurName } from "./namen";
import eigen from "./Nebel.module.css";

interface Props {
  sicht: NebelSicht;
  sitz: number | null;
  namen: string[];
  onTipp?: ((feld: number) => void) | undefined;
  frei?: ReadonlySet<number>;
  gewaehlt?: number | null;
  ziele?: ReadonlySet<number>;
  waehlbar?: ReadonlySet<number>;
}

export function Nebelfeld({
  sicht,
  sitz,
  namen,
  onTipp,
  frei,
  gewaehlt = null,
  ziele,
  waehlbar,
}: Props) {
  const figuren = new Map(sicht.figuren.map((f) => [f.feld, f]));
  const reihen = new Set(sicht.reihen);
  const letzter = new Set(sicht.letzter ?? []);
  return (
    <Feldbrett
      name="Schlachtfeld"
      breite={sicht.breite}
      hoehe={sicht.hoehe}
      feldname={(x, y) => brettname(x, y, sicht.hoehe)}
      gedreht={sitz === 2}
      onTipp={onTipp}
      frei={frei}
      brettKlasse={eigen.brett}
      feldKlasse={eigen.feld}
      feld={(i) => {
        const f = figuren.get(i);
        const wer = f ? (namen[f.sitz - 1] ?? `Spieler ${f.sitz}`) : "";
        const zustand = !f
          ? undefined
          : f.sitz === sitz
            ? f.staerke === 0
              ? "deine Krone"
              : `deine ${f.staerke}`
            : f.staerke === null
              ? `verdeckte Figur von ${wer}`
              : f.staerke === 0
                ? `Krone von ${wer}`
                : `${f.staerke} von ${wer}`;
        return {
          zustand,
          daten: {
            reihe: reihen.has(i),
            neu: letzter.has(i),
            gewaehlt: gewaehlt === i,
            ziel: ziele?.has(i),
          },
          waehlbar: waehlbar?.has(i),
          gewaehlt: gewaehlt === i,
          inhalt: f && (
            <span
              className={eigen.figur}
              data-sitz={f.sitz}
              data-verdeckt={f.sitz !== sitz && f.staerke === null ? true : undefined}
              data-enttarnt={f.enttarnt || undefined}
              aria-hidden="true"
            >
              {f.staerke === null ? "?" : f.staerke === 0 ? "♔" : figurName(f.staerke)}
            </span>
          ),
        };
      }}
    />
  );
}
