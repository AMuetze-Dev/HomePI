import type { CSSProperties, ReactNode } from "react";

import { Druckflaeche } from "../../ui";
import stil from "./Feldbrett.module.css";

export interface Feld {
  /** Was nach dem Namen gesagt wird: „dein Stein". */
  zustand?: string | undefined;
  /** Für das Aussehen - die Werte bestimmt das Spiel, die Farben sein CSS. */
  daten?: Record<string, string | number | boolean | undefined>;
  inhalt?: ReactNode;
  /** Antippbar, um etwas auszuwählen - dann sagt das Feld, ob es gewählt ist. */
  waehlbar?: boolean | undefined;
  gewaehlt?: boolean | undefined;
}

interface Props {
  /** Der Name des Bretts, vorgelesen und als Gruppe auffindbar. */
  name: string;
  breite: number;
  hoehe: number;
  /** Wie ein Feld heißt („c3") - die Schreibweise bestimmt das Spiel. */
  feldname: (x: number, y: number) => string;
  feld: (index: number) => Feld;
  /** Für den zweiten Platz steht das Brett auf dem Kopf. */
  gedreht?: boolean | undefined;
  /** Ohne `onTipp` ist das Brett nur zum Ansehen - ein Bild je Feld. */
  onTipp?: ((index: number) => void) | undefined;
  /** Rechtsklick (am Handy oft: lange drücken) - das Browsermenü bleibt zu. */
  onZweitTipp?: ((index: number) => void) | undefined;
  frei?: ReadonlySet<number> | undefined;
  brettKlasse?: string | undefined;
  feldKlasse?: string | undefined;
}

/**
 * Ein Brett aus gleich großen Feldern, Feld `y * breite + x`, Zeile 0 oben.
 *
 * Jedes Feld sagt seinen Namen und was darauf ist, damit es sich auch ohne
 * Hinsehen bedienen lässt. Gesperrt ist, was gerade nicht geht, statt dass
 * ein Tipp erst nach der Antwort des Servers scheitert.
 */
export function Feldbrett({
  name,
  breite,
  hoehe,
  feldname,
  feld,
  gedreht = false,
  onTipp,
  onZweitTipp,
  frei,
  brettKlasse,
  feldKlasse,
}: Props) {
  const anzahl = breite * hoehe;
  const reihenfolge = Array.from({ length: anzahl }, (_, i) =>
    gedreht ? anzahl - 1 - i : i,
  );
  const klasse = [stil.feld, feldKlasse].filter(Boolean).join(" ");
  return (
    <div
      className={[stil.brett, brettKlasse].filter(Boolean).join(" ")}
      style={{ "--spalten": breite } as CSSProperties}
      role="group"
      aria-label={name}
    >
      {reihenfolge.map((i) => {
        const f = feld(i);
        const ort = feldname(i % breite, Math.floor(i / breite));
        const beschriftung = f.zustand ? `${ort}: ${f.zustand}` : ort;
        const daten = Object.fromEntries(
          Object.entries(f.daten ?? {}).map(([k, v]) => [
            `data-${k}`,
            v === false ? undefined : v,
          ]),
        );
        return onTipp ? (
          <Druckflaeche
            key={i}
            className={klasse}
            {...daten}
            aria-label={beschriftung}
            aria-pressed={f.waehlbar ? Boolean(f.gewaehlt) : undefined}
            disabled={!frei?.has(i)}
            onClick={() => onTipp(i)}
            onContextMenu={
              onZweitTipp
                ? (e) => {
                    // Kein Browsermenü über dem Brett - auch nicht auf
                    // gesperrten Feldern. React reicht das Ereignis dort
                    // trotzdem durch, deshalb prüft es `frei` selbst.
                    e.preventDefault();
                    if (frei?.has(i)) onZweitTipp(i);
                  }
                : undefined
            }
          >
            {f.inhalt}
          </Druckflaeche>
        ) : (
          <span
            key={i}
            role="img"
            className={klasse}
            {...daten}
            aria-label={beschriftung}
          >
            {f.inhalt}
          </span>
        );
      })}
    </div>
  );
}
