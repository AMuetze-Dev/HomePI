import type { ReactNode } from "react";

import stil from "./Formularraster.module.css";

/**
 * Felder nebeneinander, solange Platz ist, sonst untereinander.
 *
 * Vierzehn Artefakte hatten dafür je ein `.formular`, mit vierzehn
 * verschiedenen Spaltenbreiten. `schmal` für kurze Eingaben (Datum, Betrag).
 */
export function Formularraster({
  children,
  schmal = false,
}: {
  children: ReactNode;
  schmal?: boolean;
}) {
  return (
    <div className={stil.raster} data-schmal={schmal || undefined}>
      {children}
    </div>
  );
}

/** Die Knöpfe am Ende eines Formulars: die Hauptsache zuerst, links. */
export function Knopfzeile({
  children,
  rechts = false,
}: {
  children: ReactNode;
  rechts?: boolean;
}) {
  return (
    <div className={stil.knopfzeile} data-rechts={rechts || undefined}>
      {children}
    </div>
  );
}
