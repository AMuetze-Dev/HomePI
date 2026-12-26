import type { WortRennSicht } from "../api";
import stil from "./Wettlauf.module.css";

/** Je Spieler eine Reihe Punkte: ein Punkt je Versuch, grün, wer es hat. */
export function Gegnerstand({
  sicht,
  namen,
  sitz,
}: {
  sicht: WortRennSicht;
  namen: string[];
  sitz: number | null;
}) {
  return (
    <div className={stil.balken}>
      {[1, 2].map((p) => {
        const n = sicht.anzahl[p - 1] ?? 0;
        const hat = sicht.erraten.includes(p);
        const name = p === sitz ? "Du" : (namen[p - 1] ?? `Spieler ${p}`);
        const satz = hat
          ? `${name}: erraten im ${n}. Versuch`
          : sicht.fertig[p - 1]
            ? `${name}: nicht erraten`
            : `${name}: ${n} von ${sicht.hoechstens} Versuchen`;
        return (
          <div key={p} className={stil.zeile} role="img" aria-label={satz}>
            <span>{name}</span>
            <span className={stil.punkte} aria-hidden="true">
              {Array.from({ length: sicht.hoechstens }, (_, i) => (
                <span
                  key={i}
                  className={stil.punkt}
                  data-voll={i < n || undefined}
                  data-richtig={(hat && i === n - 1) || undefined}
                />
              ))}
            </span>
            <span className={stil.zahl}>{hat ? "✓" : `${n}/${sicht.hoechstens}`}</span>
          </div>
        );
      })}
    </div>
  );
}
