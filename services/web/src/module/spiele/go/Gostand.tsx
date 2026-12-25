import type { GoSicht } from "../api";
import { farbe } from "./farbe";
import stil from "./Go.module.css";

function zahl(wert: number): string {
  return String(wert).replace(".", ",");
}

/** Wer welche Farbe hat, wie viel gefangen ist - und am Ende die Fläche. */
export function Gostand({
  sicht,
  sitz,
  namen,
}: {
  sicht: GoSicht;
  sitz: number | null;
  namen: string[];
}) {
  return (
    <ul className={stil.stand} aria-label="Stand">
      {[1, 2].map((p) => {
        const wer = p === sitz ? "Du" : (namen[p - 1] ?? `Spieler ${p}`);
        const punkte = sicht.punkte?.[p - 1];
        const komi = farbe(sicht, p) === "weiß" ? ` (mit ${zahl(sicht.komi)} Komi)` : "";
        return (
          <li key={p}>
            <span
              className={stil.stein}
              data-farbe={farbe(sicht, p)}
              aria-hidden="true"
            />
            {punkte === undefined
              ? `${wer} (${farbe(sicht, p)}): ${sicht.gefangen[p - 1] ?? 0} gefangen`
              : `${wer}: ${zahl(punkte)} Punkte${komi}`}
          </li>
        );
      })}
    </ul>
  );
}
