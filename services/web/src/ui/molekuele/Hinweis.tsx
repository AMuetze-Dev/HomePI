import type { ReactNode } from "react";

import stil from "./Hinweis.module.css";
import { type Ton } from "../atome/Statuspunkt";
import { Zeichen, type ZeichenName } from "../atome/Zeichen";

const ZEICHEN: Record<"gut" | "fehler" | "warnung" | "neutral", ZeichenName> = {
  gut: "erfolg",
  fehler: "fehler",
  warnung: "warnung",
  neutral: "info",
};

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
  /** Die Handlung, die dazugehört - „Erneut versuchen", „Jetzt verbinden".
   *  Eine Meldung, nach der man nichts tun kann, ist eine Sackgasse. */
  aktion?: ReactNode;
}

export function Hinweis({
  children,
  ton = "neutral",
  dringend = false,
  beschriftung,
  aktion,
}: Props) {
  return (
    <div
      className={[stil.hinweis, stil[ton]].join(" ")}
      role={dringend ? "alert" : "status"}
      aria-label={beschriftung}
    >
      <Zeichen name={ZEICHEN[ton]} className={stil.zeichen} />
      <span className={stil.text}>{children}</span>
      {aktion && <span className={stil.aktion}>{aktion}</span>}
    </div>
  );
}
