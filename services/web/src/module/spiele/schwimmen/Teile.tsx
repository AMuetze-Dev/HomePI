import type { SchwimmSicht } from "../api";
import brett from "../Brettspiel.module.css";
import { Hand } from "../karten/Hand";
import stil from "./Schwimmen.module.css";
import { zahl } from "./zahl";

/** Die Leben beider - als Herzen, vorgelesen als Zahl. */
export function Leben({
  sicht,
  sitz,
  namen,
}: {
  sicht: SchwimmSicht;
  sitz: number | null;
  namen: string[];
}) {
  return (
    <ul className={stil.leben} aria-label="Leben">
      {[1, 2].map((p) => {
        const n = sicht.leben[p - 1] ?? 0;
        const wer = p === sitz ? "Du" : (namen[p - 1] ?? `Spieler ${p}`);
        return (
          <li key={p} aria-label={`${wer}: ${n === 1 ? "1 Leben" : `${n} Leben`}`}>
            <span aria-hidden="true">
              {wer} <span className={stil.herzen}>{"♥".repeat(Math.max(n, 0))}</span>
            </span>
          </li>
        );
      })}
    </ul>
  );
}

/** Am Ende einer Runde: beide Hände offen, wer ein Leben verliert. */
export function Auswertung({
  sicht,
  sitz,
  namen,
}: {
  sicht: SchwimmSicht;
  sitz: number | null;
  namen: string[];
}) {
  const verlierer = sicht.verlierer;
  return (
    <div className={stil.auswertung}>
      <p className={brett.auftrag} role="status">
        {verlierer === null
          ? "Keiner verliert ein Leben"
          : verlierer === sitz
            ? "Du verlierst ein Leben"
            : `${namen[verlierer - 1]} verliert ein Leben`}
        {sicht.grund ? ` - ${sicht.grund}` : ""}
      </p>
      {[1, 2].map((p) => (
        <div key={p} className={stil.offen}>
          <span>
            {p === sitz ? "Du" : namen[p - 1]}: {zahl(sicht.werte[p - 1])}
          </span>
          <Hand
            karten={sicht.haende[p - 1] ?? []}
            name={p === sitz ? "Deine Hand" : `Hand von ${namen[p - 1] ?? ""}`}
            groesse="sm"
          />
        </div>
      ))}
    </div>
  );
}
