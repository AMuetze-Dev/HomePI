import type { NebelSicht } from "../api";
import { figurName } from "./namen";
import eigen from "./Nebel.module.css";

/** Je Platz, was schon gefallen ist - das hilft beim Raten. */
export function Gefallen({ sicht, namen }: { sicht: NebelSicht; namen: string[] }) {
  return (
    <ul className={eigen.gefallen} aria-label="Gefallen">
      {sicht.gefallen.map((liste, p) => (
        <li key={p}>
          {namen[p] ?? `Spieler ${p + 1}`}:{" "}
          {liste.length ? liste.map(figurName).join(", ") : "noch keine verloren"}
        </li>
      ))}
    </ul>
  );
}
