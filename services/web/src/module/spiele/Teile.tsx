import { Druckflaeche, Statuspunkt } from "../../ui";
import { Anleitung } from "./Anleitung";
import type { SpielInfo, Tischstand } from "./api";
import { ergebnisSatz } from "./spielinfo";
import stil from "./Spiele.module.css";

/** Die beiden Plätze mit Farbe, Name und ob das Gerät gerade da ist. */
export function Sitze({ stand }: { stand: Tischstand }) {
  return (
    <ul className={stil.sitze} aria-label="Am Tisch">
      {stand.sitze.map((s) => (
        <li key={s.nummer} className={stil.sitz}>
          <span
            className={s.nummer === 1 ? stil.marke1 : stil.marke2}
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

/** Die Spiele zur Auswahl - jedes eine Karte, ein Tipp startet die Partie. */
export function Spielwahl({
  spiele,
  onWahl,
  gesperrt,
}: {
  spiele: SpielInfo[] | null;
  onWahl: (kennung: string) => void;
  gesperrt: boolean;
}) {
  return (
    <ul className={stil.spielliste} aria-label="Spiele">
      {(spiele ?? []).map((s) => (
        <li key={s.kennung} className={stil.spieleintrag}>
          <Druckflaeche
            className={stil.spielkarte}
            disabled={gesperrt}
            onClick={() => onWahl(s.kennung)}
          >
            <span className={stil.spieltitel}>
              {s.titel}
              {s.gemeinsam && <span className={stil.zusammen}>zusammen</span>}
            </span>
            <span className={stil.leise}>{s.beschreibung}</span>
          </Druckflaeche>
          <span className={stil.info}>
            <Anleitung spiel={s} />
          </span>
        </li>
      ))}
    </ul>
  );
}

/** Wer gerade dran ist, aus Sicht dieses Geräts; die Tafel nennt Namen. */
export function Dran({
  dran,
  sitz,
  namen,
}: {
  dran: number | null;
  sitz: number | null;
  namen: string[];
}) {
  if (dran === null) return null;
  const ich = dran === sitz;
  return (
    <p className={stil.status} data-dran={ich || undefined} aria-live="polite">
      {ich ? "Du bist dran" : `${namen[dran - 1] ?? `Spieler ${dran}`} ist dran`}
    </p>
  );
}
