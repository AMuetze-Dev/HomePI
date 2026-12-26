import type { RennSicht } from "../api";
import stil from "./Wettlauf.module.css";

/** Zwei Balken: wie viele Felder jeder schon hat - nicht welche. */
export function Fortschritt({
  sicht,
  namen,
  sitz,
}: {
  sicht: RennSicht;
  namen: string[];
  sitz: number | null;
}) {
  return (
    <div className={stil.balken}>
      {[1, 2].map((p) => {
        const n = sicht.fortschritt[p - 1] ?? 0;
        const name = p === sitz ? "Du" : (namen[p - 1] ?? `Spieler ${p}`);
        return (
          <div key={p} className={stil.zeile}>
            <span>{name}</span>
            <progress
              className={stil.leiste}
              data-sitz={p}
              max={sicht.offen}
              value={n}
              aria-label={`${name}: ${n} von ${sicht.offen} Feldern`}
            />
            <span className={stil.zahl}>
              {n}/{sicht.offen}
            </span>
          </div>
        );
      })}
    </div>
  );
}
