import type { ReactNode } from "react";

import stil from "./Hinweis.module.css";
import { Statuspunkt, type Ton } from "./Statuspunkt";

interface Props {
  children: ReactNode;
  /** „gut" ist die Bestätigung, dass etwas geklappt hat - sie ist selten
   *  und soll es bleiben: Eine Rückmeldung nach jeder gelungenen Handlung
   *  wäre eine Zeile, die man wegklickt statt liest. */
  ton?: Extract<Ton, "gut" | "fehler" | "warnung" | "neutral">;
  /** role="alert" meldet die Nachricht sofort an Screenreader. */
  dringend?: boolean;
  /** Worum es geht, für Screenreader - wenn auf einer Seite mehrere stehen. */
  beschriftung?: string;
}

export function Hinweis({
  children,
  ton = "neutral",
  dringend = false,
  beschriftung,
}: Props) {
  return (
    <div
      className={[stil.hinweis, stil[ton]].join(" ")}
      role={dringend ? "alert" : "status"}
      aria-label={beschriftung}
    >
      <span className={stil.punkt}>
        <Statuspunkt ton={ton} />
      </span>
      <span>{children}</span>
    </div>
  );
}
