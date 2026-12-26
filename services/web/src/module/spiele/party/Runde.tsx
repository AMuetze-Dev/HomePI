import type { RateSicht } from "../api";
import { zeit } from "../bombe/zeit";
import { teamName } from "../teams/teams";
import stil from "./Party.module.css";

/** Die große Uhr - auf dem Fernseher und auf jedem Handy. */
export function Uhr({ sicht, rest }: { sicht: RateSicht; rest: number | null }) {
  const sekunden = sicht.phase === "laeuft" ? (rest ?? sicht.sekunden) : sicht.sekunden;
  return (
    <span
      role="timer"
      aria-label="Restzeit"
      className={stil.uhr}
      data-knapp={(sicht.phase === "laeuft" && sekunden <= 10) || undefined}
    >
      {zeit(sekunden)}
    </span>
  );
}

/** Wer wie viele hat und die wievielte Runde es ist. */
export function Stand({ sicht, namen }: { sicht: RateSicht; namen: string[] }) {
  const runde = Math.min(sicht.runde + 1, sicht.runden);
  return (
    <p className={stil.stand} role="status">
      {sicht.gemeinsam
        ? `${sicht.punkte[0] ?? 0} erraten`
        : [1, 2]
            .map((t) => `${teamName(namen, t)} ${sicht.punkte[t - 1] ?? 0}`)
            .join(" · ")}
      {` · Runde ${runde} von ${sicht.runden}`}
    </p>
  );
}

/** Was in der letzten Runde dran war - erraten oder nicht. */
export function Rueckblick({
  woerter,
  titel,
}: {
  woerter: [string, boolean][];
  titel: string;
}) {
  if (woerter.length === 0) return null;
  return (
    <section className={stil.rueckblick} aria-label={titel}>
      <h3>{titel}</h3>
      <ul>
        {woerter.map(([wort, ok], i) => (
          <li key={`${wort}-${i}`} data-ok={ok || undefined}>
            <span aria-hidden="true">{ok ? "✓" : "✗"}</span> {wort}
            <span className={stil.unsichtbar}>
              {ok ? " - erraten" : " - nicht erraten"}
            </span>
          </li>
        ))}
      </ul>
    </section>
  );
}
