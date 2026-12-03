import type { ReactNode } from "react";
import { useNavigate } from "react-router-dom";

import { KnopfVerweis } from "../../ui";
import { useNurLesen } from "./nurLesenKontext";

/** Was nur zeigt, wer verwalten darf. Für alle anderen gibt es das nicht. */
export function Verwaltend({ children }: { children: ReactNode }) {
  return useNurLesen() ? null : <>{children}</>;
}

/**
 * Der Knopf zum nächsten Bereich: ein echter Verweis, der in der Seite
 * bleibt. Ein fetter Name im Fließtext war keiner - man musste den Reiter
 * dazu selbst suchen, und am Telefon stand er außerhalb des Bildes.
 */
export function WeiterZu({
  bereich,
  children,
}: {
  bereich: string;
  children: ReactNode;
}) {
  const navigiere = useNavigate();
  const ziel = `/modul/haushaltsbuch/${bereich}`;
  return (
    <KnopfVerweis
      auspraegung="primaer"
      href={ziel}
      onClick={(e) => {
        e.preventDefault();
        void navigiere(ziel);
      }}
    >
      {children}
    </KnopfVerweis>
  );
}
