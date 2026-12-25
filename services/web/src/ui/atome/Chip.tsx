import type { ButtonHTMLAttributes, ReactNode } from "react";

import { Zeichen, type ZeichenName } from "./Zeichen";
import stil from "./Chip.module.css";

interface Props extends ButtonHTMLAttributes<HTMLButtonElement> {
  /**
   * Nur bei einem Chip, der umschaltet: Dann meldet er `aria-pressed`. Ein
   * Chip, der etwas auslöst (entfernen, öffnen), lässt es weg - sonst hört
   * ein Screenreader „nicht gedrückt" bei etwas, das man nicht drücken hält.
   */
  gewaehlt?: boolean | undefined;
  /** Ein Zeichen hinter dem Text, etwa das Kreuz zum Entfernen. */
  zeichen?: ZeichenName | undefined;
  children: ReactNode;
}

/** Eine kleine Kapsel zum Antippen - ein Filter, eine Marke, ein Name. */
export function Chip({
  gewaehlt,
  zeichen,
  type = "button",
  className,
  children,
  ...rest
}: Props) {
  return (
    <button
      type={type}
      aria-pressed={gewaehlt}
      className={[stil.chip, className].filter(Boolean).join(" ")}
      {...rest}
    >
      {children}
      {zeichen && <Zeichen name={zeichen} className={stil.zeichen} />}
    </button>
  );
}
