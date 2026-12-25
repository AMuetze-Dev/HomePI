import type { CSSProperties, ReactNode } from "react";

import { Druckflaeche } from "../../ui";
import stil from "./Raster.module.css";

/** Spalten heißen Buchstaben, Zeilen Zahlen - wie auf jedem Spielbrett. */
function koordinate(x: number, y: number): string {
  return `${String.fromCharCode(65 + x)}${y + 1}`;
}

export interface Zelle {
  /** Was über das Feld gesagt wird, nach der Koordinate: „Treffer". */
  zustand?: string | undefined;
  /** Für das Aussehen - die Werte bestimmt das Spiel, die Farben sein CSS. */
  art?: string | undefined;
  /** Darf man hier tippen? Nur in einem bedienbaren Raster. */
  frei?: boolean | undefined;
  /** Zuletzt geschehen: hebt das Feld kurz hervor. */
  neu?: boolean | undefined;
  inhalt?: ReactNode;
}

interface Props {
  /** Der Name des Rasters, vorgelesen und als Gruppe auffindbar. */
  name: string;
  breite: number;
  hoehe: number;
  zelle: (x: number, y: number) => Zelle;
  /** Ohne `onTipp` ist das Raster nur zum Ansehen - ein Bild je Feld. */
  onTipp?: ((x: number, y: number) => void) | undefined;
  /** Klasse für die Felder, damit das Spiel `data-art` einfärben kann. */
  feldKlasse?: string | undefined;
  /** Achsen mit Buchstaben und Zahlen; auf kleinen Feldern lieber aus. */
  achsen?: boolean;
}

/**
 * Ein Spielbrett aus gleich großen Feldern.
 *
 * Bedienbar ist jedes Feld ein Knopf, der seine Koordinate sagt („C4") und
 * was dort ist („C4: Treffer") - so lässt sich auch ohne Hinsehen schießen.
 * Gesperrt sind Felder, auf denen gerade nichts geht, statt dass ein Tipp
 * erst nach der Antwort des Servers scheitert.
 *
 * Das Brett passt sich der Breite an, nie umgekehrt: Bei 375 px bleiben für
 * zehn Felder gut 30 px, genug für einen Daumen.
 */
export function Raster({
  name,
  breite,
  hoehe,
  zelle,
  onTipp,
  feldKlasse,
  achsen = true,
}: Props) {
  const felder = [];
  for (let y = 0; y < hoehe; y++) {
    if (achsen) {
      felder.push(
        <span key={`z${y}`} className={stil.achse} aria-hidden="true">
          {y + 1}
        </span>,
      );
    }
    for (let x = 0; x < breite; x++) {
      const z = zelle(x, y);
      const ort = koordinate(x, y);
      const beschriftung = z.zustand ? `${ort}: ${z.zustand}` : ort;
      const klasse = [stil.feld, feldKlasse].filter(Boolean).join(" ");
      felder.push(
        onTipp ? (
          <Druckflaeche
            key={ort}
            className={klasse}
            data-art={z.art}
            data-neu={z.neu || undefined}
            aria-label={beschriftung}
            disabled={!z.frei}
            onClick={() => onTipp(x, y)}
          >
            {z.inhalt}
          </Druckflaeche>
        ) : (
          <span
            key={ort}
            role="img"
            className={klasse}
            data-art={z.art}
            data-neu={z.neu || undefined}
            aria-label={beschriftung}
          >
            {z.inhalt}
          </span>
        ),
      );
    }
  }
  const spalten = { "--spalten": breite } as CSSProperties;
  return (
    <div className={stil.rahmen} role="group" aria-label={name}>
      {achsen && (
        <div className={stil.kopfzeile} style={spalten} aria-hidden="true">
          <span />
          {Array.from({ length: breite }, (_, x) => (
            <span key={x} className={stil.achse}>
              {String.fromCharCode(65 + x)}
            </span>
          ))}
        </div>
      )}
      <div className={achsen ? stil.brettMitAchse : stil.brett} style={spalten}>
        {felder}
      </div>
    </div>
  );
}
