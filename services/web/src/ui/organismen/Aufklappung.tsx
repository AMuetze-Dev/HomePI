import { useEffect, useRef, type ReactNode } from "react";

import stil from "./Aufklappung.module.css";

interface Props {
  id: string;
  offen: boolean;
  onSchliessen: () => void;
  /** Benennt den Bereich für Screenreader - meist der Text des Knopfes. */
  titel: string;
  children: ReactNode;
}

const FELD =
  "input:not([type=hidden]):not([disabled]), select:not([disabled]), textarea:not([disabled])";

export function Aufklappung({ id, offen, onSchliessen, titel, children }: Props) {
  const ref = useRef<HTMLElement>(null);

  useEffect(() => {
    const element = ref.current;
    if (!offen || !element) return;
    element.scrollIntoView?.({ block: "nearest" });
    const erstes = element.querySelector<HTMLElement>(FELD);
    (erstes ?? element).focus({ preventScroll: true });
  }, [offen]);

  if (!offen) return null;
  return (
    <section
      ref={ref}
      id={id}
      tabIndex={-1}
      aria-label={titel}
      className={stil.aufklappung}
      onKeyDown={(e) => {
        // Escape schließt - und bleibt hier, statt die Navigation zu öffnen.
        if (e.key === "Escape") {
          e.stopPropagation();
          onSchliessen();
        }
      }}
    >
      {children}
    </section>
  );
}
