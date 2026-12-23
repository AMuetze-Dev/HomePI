import type { ReactNode } from "react";

import stil from "./Kennzahlen.module.css";

/**
 * Eine Reihe großer Zahlen - offen, Saldo, Spiele diese Woche.
 *
 * Vier Artefakte hatten dafür je eigenes CSS. Ohne Kasten: Die Zahl trägt
 * sich selbst, wenn sie groß genug ist; den Abstand zwischen zweien macht
 * der Zwischenraum, nicht ein Rahmen.
 */
export function Kennzahlen({
  children,
  beschriftung,
}: {
  children: ReactNode;
  beschriftung?: string;
}) {
  return (
    <ul className={stil.kennzahlen} aria-label={beschriftung}>
      {children}
    </ul>
  );
}

interface KennzahlProps {
  wert: ReactNode;
  bezeichnung: string;
  /** Eine Zeile darunter, leise: „seit Montag", „von 12". */
  zusatz?: ReactNode;
}

export function Kennzahl({ wert, bezeichnung, zusatz }: KennzahlProps) {
  // Der Screenreader liest „3 offen", nicht „3", Pause, „offen".
  const name =
    typeof wert === "string" || typeof wert === "number"
      ? `${wert} ${bezeichnung}`
      : undefined;
  return (
    <li className={stil.kennzahl} aria-label={name}>
      <span className={stil.wert}>{wert}</span>
      <span className={stil.bezeichnung}>{bezeichnung}</span>
      {zusatz && <span className={stil.zusatz}>{zusatz}</span>}
    </li>
  );
}
