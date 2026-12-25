import type { BombenSicht } from "../api";
import stil from "./Bombe.module.css";
import { modulname, zeit } from "./zeit";

/** Restzeit und Fehler - was beide und die Tafel ständig im Blick haben. */
export function Uhr({ sicht, rest }: { sicht: BombenSicht; rest: number | null }) {
  const knapp = rest !== null && rest <= 30;
  return (
    <div className={stil.uhr}>
      <span
        role="timer"
        aria-label="Restzeit"
        className={stil.zeit}
        data-knapp={knapp || undefined}
      >
        {zeit(rest ?? sicht.sekunden)}
      </span>
      <span
        className={stil.fehler}
        aria-label={`Fehler: ${sicht.fehler} von ${sicht.fehler_max}`}
        role="img"
      >
        {Array.from({ length: sicht.fehler_max }, (_, i) => (
          <span key={i} data-an={i < sicht.fehler || undefined}>
            ✕
          </span>
        ))}
      </span>
    </div>
  );
}

/** Welche Module schon entschärft sind. */
export function Status({ sicht }: { sicht: BombenSicht }) {
  return (
    <ul className={stil.status} aria-label="Module">
      {sicht.module.map((m, i) => (
        <li key={i} data-geloest={m.geloest || undefined}>
          {modulname(m.art)}: {m.geloest ? "entschärft ✓" : "scharf"}
        </li>
      ))}
    </ul>
  );
}

export function Loesung({ sicht }: { sicht: BombenSicht }) {
  if (!sicht.loesung) return null;
  return (
    <section className={stil.loesung} aria-label="Lösung">
      <h3 className={stil.titel}>So wäre es richtig gewesen</h3>
      <ul>
        {sicht.loesung.map((z) => (
          <li key={z}>{z}</li>
        ))}
      </ul>
    </section>
  );
}
