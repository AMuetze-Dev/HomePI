import type { ReactNode } from "react";

import stil from "./Feld.module.css";

interface Props {
  /** Der sichtbare Name des Felds - er wird auch vorgelesen. */
  text: ReactNode;
  /**
   * Nur vorlesen: Die Zeile sagt schon, wofür das Feld ist (die Punkte
   * neben einem Spielernamen), aber ohne Namen hieße es für einen
   * Screenreader nur „Eingabefeld".
   */
  verborgen?: boolean | undefined;
  /** Lage und Breite, nicht das Aussehen. */
  className?: string | undefined;
  children: ReactNode;
}

/**
 * Ein nacktes Feld (`Eingabe`, `Wahl`, `Mehrzeiler`) mit derselben
 * Beschriftung wie `Feld` - für die Stellen, an denen das Feld selbst nicht
 * aus `Feld` kommt: eine Auswahl mit eigenen Optionen, ein Farbfeld, eine
 * Zahl in einer Zeile.
 *
 * Vorher schrieb jedes Artefakt sein eigenes `<label>` darum und gab ihm
 * eine eigene Schrift - am Ende standen vier Arten Beschriftung
 * nebeneinander.
 */
export function Beschriftet({ text, verborgen = false, className, children }: Props) {
  return (
    <label className={[stil.gruppe, className].filter(Boolean).join(" ")}>
      <span className={verborgen ? "nur-vorlesen" : stil.beschriftung}>{text}</span>
      {children}
    </label>
  );
}
