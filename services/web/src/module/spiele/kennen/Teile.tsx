import type { KennenSicht } from "../api";
import stil from "./Kennen.module.css";

function wer(p: number, sitz: number | null, namen: string[]) {
  return p === sitz ? "Du" : (namen[p - 1] ?? `Spieler ${p}`);
}

/** Nach dem Aufdecken: was jeder gesagt und was er vom anderen getippt hat. */
export function Aufgedeckt({
  sicht,
  sitz,
  namen,
}: {
  sicht: KennenSicht;
  sitz: number | null;
  namen: string[];
}) {
  return (
    <ul className={stil.aufgedeckt} aria-label="Aufgedeckt">
      {[1, 2].map((p) => {
        const eigene = sicht.antworten[p - 1];
        const fremde = sicht.antworten[2 - p];
        if (!eigene || !fremde) return null;
        const richtig = eigene[1] === fremde[0];
        return (
          <li key={p} className={stil.antwort}>
            <strong>
              {wer(p, sitz, namen)}: {sicht.optionen[eigene[0]]}
            </strong>
            <span data-richtig={richtig}>
              Tipp: {sicht.optionen[eigene[1]]} - {richtig ? "richtig ✓" : "daneben ✗"}
            </span>
          </li>
        );
      })}
    </ul>
  );
}

export function Punkte({
  sicht,
  sitz,
  namen,
}: {
  sicht: KennenSicht;
  sitz: number | null;
  namen: string[];
}) {
  return (
    <p className={stil.punkte}>
      {[1, 2].map((p) => `${wer(p, sitz, namen)} ${sicht.punkte[p - 1]}`).join(" · ")}
    </p>
  );
}
