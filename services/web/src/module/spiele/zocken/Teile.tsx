import type { ReactNode } from "react";

import { Karte } from "../karten/Karte";
import stil from "./Zocken.module.css";
import { wer } from "./zocken";

/** Je Platz eine Zeile: Name, eine große Zahl und was darunter steht. */
export function Stand({
  sitz,
  namen,
  zahl,
  unter,
  name = "Stand",
}: {
  sitz: number | null;
  namen: string[];
  zahl: (platz: number) => string;
  unter?: ((platz: number) => ReactNode) | undefined;
  name?: string;
}) {
  return (
    <ul className={stil.stand} aria-label={name}>
      {[1, 2].map((p) => (
        <li
          key={p}
          className={stil.platz}
          data-platz={p}
          aria-label={`${wer(p, sitz, namen)}: ${zahl(p)}`}
        >
          <span className={stil.wer}>{wer(p, sitz, namen)}</span>
          <span className={stil.zahl}>{zahl(p)}</span>
          {unter && <span className={stil.leise}>{unter(p)}</span>}
        </li>
      ))}
    </ul>
  );
}

/** Karten offen oder verdeckt (`null`) nebeneinander, mit Namen. */
export function Reihe({
  karten,
  name,
  groesse = "md",
}: {
  karten: (string | null)[];
  name: string;
  groesse?: "sm" | "md" | "lg";
}) {
  return (
    <div className={stil.mitte} role="group" aria-label={name}>
      {karten.map((k, i) => (
        <Karte key={`${i}-${k ?? "x"}`} karte={k} groesse={groesse} />
      ))}
    </div>
  );
}

/** „+20", „−10", „±0" - mit Farbe, aber nie nur über die Farbe. */
export function Gewinn({ betrag }: { betrag: number }) {
  if (betrag > 0) return <span className={stil.plus}>+{betrag}</span>;
  if (betrag < 0) return <span className={stil.minus}>−{-betrag}</span>;
  return <span>±0</span>;
}
