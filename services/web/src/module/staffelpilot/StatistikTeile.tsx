import type { ReactNode } from "react";

import { Karte } from "../../ui";
import stil from "./Statistik.module.css";

/** Ein Diagramm mit seinem Titel. */
export function Kasten({ titel, children }: { titel: string; children: ReactNode }) {
  return (
    <Karte className={stil.karte}>
      <h2 className={stil.kartenTitel}>{titel}</h2>
      {children}
    </Karte>
  );
}

/** Eine Zahl in einer Spalte. Die Null tritt zurück. */
export function Wert({ children }: { children: number }) {
  return children === 0 ? <span className={stil.null}>0</span> : children;
}
