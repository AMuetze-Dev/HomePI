import stil from "./Hex.module.css";

/** Wer wohin verbinden muss - in den Farben der Ränder. */
export function Richtung({ sitz, namen }: { sitz: number | null; namen: string[] }) {
  const wer = (p: number) => (p === sitz ? "Du" : (namen[p - 1] ?? `Spieler ${p}`));
  return (
    <ul className={stil.legende} aria-label="Wer wohin verbindet">
      <li>
        <span className={stil.farbe} data-sitz="1" aria-hidden="true" />
        {wer(1)}: oben ↔ unten
      </li>
      <li>
        <span className={stil.farbe} data-sitz="2" aria-hidden="true" />
        {wer(2)}: links ↔ rechts
      </li>
    </ul>
  );
}
