import type { ReactNode } from "react";

import stil from "./Bestellungen.module.css";
import { Taste } from "./Taste";

export function Kopf({
  titel,
  unter,
  onZurueck,
  children,
}: {
  titel: string;
  unter?: string | undefined;
  onZurueck: () => void;
  children?: ReactNode;
}) {
  return (
    <header className={stil.kopf}>
      <Taste taste="zurueck" onClick={onZurueck}>
        ‹ Zurück
      </Taste>
      <div className={stil.kopftext}>
        <h1 className={stil.titel}>{titel}</h1>
        {unter && <p className={stil.leise}>{unter}</p>}
      </div>
      {children}
    </header>
  );
}

/** Bleibt stehen, bis etwas anderes geschieht - nicht auf Zeit. */
export function Rueckgaengig({ text, onTun }: { text: string; onTun: () => void }) {
  return (
    <div className={stil.rueckgaengig} role="status">
      <span>{text}</span>
      <Taste taste="rueckgaengig" onClick={onTun}>
        Rückgängig
      </Taste>
    </div>
  );
}
