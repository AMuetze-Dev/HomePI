import type { VierSicht } from "../api";
import { Raster } from "../Raster";
import stil from "./Vier.module.css";

/** Das Brett, wie es beide sehen - Steine in der Farbe ihres Platzes. */
export function Brett({ sicht, namen }: { sicht: VierSicht; namen: string[] }) {
  const reihe = new Set(sicht.gewinnreihe.map(([x, y]) => `${x},${y}`));
  return (
    <div className={stil.brett}>
      <Raster
        name="Brett"
        breite={sicht.breite}
        hoehe={sicht.hoehe}
        feldKlasse={stil.loch}
        achsen={false}
        zelle={(x, y) => {
          const stein = sicht.brett[y]?.[x] ?? 0;
          return {
            art: stein ? String(stein) : undefined,
            zustand: stein ? (namen[stein - 1] ?? `Spieler ${stein}`) : undefined,
            neu: sicht.letzter?.[0] === x && sicht.letzter[1] === y,
            inhalt: reihe.has(`${x},${y}`) ? <span className={stil.sieg} /> : undefined,
          };
        }}
      />
    </div>
  );
}
