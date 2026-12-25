import type { MuehleSicht } from "../api";
import stil from "./Muehle.module.css";

/** Je Spieler: wie viele Steine auf dem Brett stehen und noch zu setzen sind. */
export function Steinstand({ sicht, namen }: { sicht: MuehleSicht; namen: string[] }) {
  return (
    <ul className={stil.stand} aria-label="Steine">
      {[1, 2].map((sitz) => {
        const name = namen[sitz - 1] ?? `Spieler ${sitz}`;
        const brett = sicht.auf_dem_brett[sitz - 1] ?? 0;
        const setzen = sicht.zu_setzen[sitz - 1] ?? 0;
        return (
          <li key={sitz} data-sitz={sitz}>
            {name}: {brett} auf dem Brett{setzen > 0 ? `, ${setzen} zu setzen` : ""}
          </li>
        );
      })}
    </ul>
  );
}
