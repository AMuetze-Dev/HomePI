import type { ReactNode } from "react";

import stil from "./Leerzustand.module.css";

interface Props {
  titel: string;
  children: ReactNode;
  aktion?: ReactNode | undefined;
  /** Ohne Fläche und Rand, linksbündig - für einen Abschnitt innerhalb
   *  einer Tafel, wo die große Fläche lauter wäre als der Rest. */
  kompakt?: boolean;
}

/**
 * Der Erstzustand ist der erste Eindruck. Eine leere Fläche ohne Erklärung
 * lässt ratlos zurück - hier steht deshalb immer, was als Nächstes zu tun
 * ist.
 */
export function Leerzustand({ titel, children, aktion, kompakt = false }: Props) {
  return (
    <div className={stil.leer} data-kompakt={kompakt || undefined}>
      <p className={stil.titel}>{titel}</p>
      <p className={stil.text}>{children}</p>
      {aktion && <div className={stil.aktion}>{aktion}</div>}
    </div>
  );
}
