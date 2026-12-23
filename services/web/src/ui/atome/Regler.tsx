import type { InputHTMLAttributes } from "react";

import stil from "./Regler.module.css";

/**
 * Ein Schieberegler. Bahn und Griff tragen die Aktionsfarbe - der Regler
 * des Systems ist sonst blau, grau oder grün, je nach Gerät.
 */
export function Regler({
  className,
  ...rest
}: Omit<InputHTMLAttributes<HTMLInputElement>, "type">) {
  return (
    <input
      type="range"
      className={[stil.regler, className].filter(Boolean).join(" ")}
      {...rest}
    />
  );
}
