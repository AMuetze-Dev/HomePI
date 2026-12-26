import { Statuspunkt } from "../../ui";
import type { Tischstand } from "./api";
import { ergebnisSatz } from "./spielinfo";
import stil from "./Spiele.module.css";
import type { Zugrecht } from "./katalog";

/**
 * Die Plätze mit Farbe, Name und ob das Gerät gerade da ist. Platz 1 und 2
 * stehen immer da, 3 und 4 erst, wenn jemand darauf sitzt. Die Farbe ist
 * die des Teams: 1 und 3 gegen 2 und 4.
 */
export function Sitze({ stand }: { stand: Tischstand }) {
  const zuschauer = stand.partie !== null && stand.spieler.length > 0;
  return (
    <ul className={stil.sitze} aria-label="Am Tisch">
      {stand.sitze
        .filter((s) => s.nummer <= 2 || s.name !== null)
        .map((s) => (
          <li key={s.nummer} className={stil.sitz}>
            <span
              className={s.nummer % 2 === 1 ? stil.marke1 : stil.marke2}
              aria-hidden="true"
            />
            <span>{s.name ?? "frei"}</span>
            {s.name && (
              <span className={stil.verbunden}>
                <Statuspunkt ton={s.verbunden ? "gut" : "neutral"} />
                <span className={stil.unsichtbar}>
                  {s.verbunden ? "verbunden" : "nicht verbunden"}
                </span>
              </span>
            )}
            {s.nummer === stand.mein_sitz && <span className={stil.du}>du</span>}
            {zuschauer && s.name && !stand.spieler.includes(s.nummer) && (
              <span className={stil.leise}>schaut zu</span>
            )}
          </li>
        ))}
    </ul>
  );
}

export function ErgebnisBanner({ stand }: { stand: Tischstand }) {
  const satz = ergebnisSatz(stand);
  if (!satz || !stand.ergebnis) return null;
  return (
    <div className={stil.ergebnis} role="status">
      <p className={stil.ergebnisSatz}>{satz}</p>
      <p className={stil.leise}>{stand.ergebnis.grund}</p>
    </div>
  );
}

/** Wer gerade dran ist, aus Sicht dieses Geräts; die Tafel nennt Namen. */
export function Dran({
  dran,
  sitz,
  namen,
  zugrecht,
}: {
  dran: number | null;
  sitz: number | null;
  namen: string[];
  zugrecht?: Zugrecht | undefined;
}) {
  if (dran === null) return null;
  if (zugrecht) {
    return (
      <p
        className={stil.status}
        data-dran={zugrecht.darf || undefined}
        aria-live="polite"
      >
        {zugrecht.satz}
      </p>
    );
  }
  const ich = dran === sitz;
  return (
    <p className={stil.status} data-dran={ich || undefined} aria-live="polite">
      {ich ? "Du bist dran" : `${namen[dran - 1] ?? `Spieler ${dran}`} ist dran`}
    </p>
  );
}
