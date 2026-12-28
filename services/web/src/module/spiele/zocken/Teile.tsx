import type { ReactNode } from "react";

import { Druckflaeche } from "../../../ui";
import { Karte } from "../karten/Karte";
import wuerfel from "../poker/Poker.module.css";
import { Wuerfelbild } from "../poker/Wuerfel";
import stil from "./Zocken.module.css";
import { wer } from "./zocken";

/** Je Platz eine Zeile: Name, eine große Zahl und was darunter steht. */
export function Stand({
  sitz,
  namen,
  zahl,
  unter,
  name = "Stand",
  plaetze = 2,
}: {
  sitz: number | null;
  namen: string[];
  zahl: (platz: number) => string;
  unter?: ((platz: number) => ReactNode) | undefined;
  name?: string;
  /** Zu viert stehen vier Zeilen da, in der Farbe ihres Platzes. */
  plaetze?: number;
}) {
  return (
    <ul className={stil.stand} aria-label={name}>
      {Array.from({ length: plaetze }, (_, i) => i + 1).map((p) => (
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

/** Ein Würfel mit Augen; antippbar, wenn es `onClick` gibt. */
export function Wuerfel({
  augen,
  name,
  gehalten,
  onClick,
  gesperrt,
}: {
  augen: number;
  name: string;
  gehalten?: boolean | undefined;
  onClick?: (() => void) | undefined;
  gesperrt?: boolean | undefined;
}) {
  if (!onClick) {
    return (
      <span className={wuerfel.wuerfel} role="img" aria-label={name}>
        <Wuerfelbild augen={augen} />
      </span>
    );
  }
  return (
    <Druckflaeche
      className={wuerfel.wuerfel}
      data-gehalten={gehalten || undefined}
      aria-pressed={gehalten === undefined ? undefined : gehalten}
      aria-label={name}
      disabled={gesperrt}
      onClick={onClick}
    >
      <Wuerfelbild augen={augen} />
    </Druckflaeche>
  );
}

/** Wer zuletzt was getan hat - eine leise Zeile unter dem Spiel. */
export function Zuletzt({
  letztes,
  namen,
}: {
  letztes: [number, string] | { wer: number | null; satz: string } | null;
  sitz?: number | null;
  namen: string[];
}) {
  if (!letztes) return null;
  const [von, satz] = Array.isArray(letztes) ? letztes : [letztes.wer, letztes.satz];
  return (
    <p className={stil.leise} aria-live="polite">
      {/* Mit Namen, auch beim eigenen Zug - „Du würfelt" wäre falsch. */}
      {von === null ? satz : `${namen[von - 1] ?? `Spieler ${von}`} ${satz}`}
    </p>
  );
}
