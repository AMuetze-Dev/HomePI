import type { BackgammonSicht } from "../api";
import { wuerfelListe } from "./backgammon";
import stil from "./Backgammon.module.css";

/** Der Wurf; gesetzte Würfel blass. */
export function Wurf({ sicht }: { sicht: BackgammonSicht }) {
  const liste = wuerfelListe(sicht);
  return (
    <span
      className={stil.wurf}
      role="img"
      aria-label={`Wurf: ${liste.map((w) => (w.gesetzt ? `${w.augen} (gesetzt)` : String(w.augen))).join(", ")}`}
    >
      {liste.map((w, i) => (
        <span
          key={i}
          className={stil.wuerfel}
          data-gesetzt={w.gesetzt || undefined}
          aria-hidden="true"
        >
          {w.augen}
        </span>
      ))}
    </span>
  );
}
