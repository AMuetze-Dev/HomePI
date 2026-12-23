import type { InputHTMLAttributes } from "react";

import { Eingabe } from "../atome/Eingabe";
import { Zeichen } from "../atome/Zeichen";
import stil from "./Suchfeld.module.css";

interface Props extends Omit<
  InputHTMLAttributes<HTMLInputElement>,
  "type" | "aria-label"
> {
  /** Was durchsucht wird - Name des Feldes und, ohne `placeholder`, sein Platzhalter. */
  beschriftung: string;
}

/** Ein Suchfeld mit Lupe. Die Lupe sagt „Suche", ohne dass ein Wort davor steht. */
export function Suchfeld({ beschriftung, placeholder, className, ...rest }: Props) {
  return (
    <div className={[stil.suchfeld, className].filter(Boolean).join(" ")}>
      <Zeichen name="suche" className={stil.lupe} />
      <Eingabe
        type="search"
        aria-label={beschriftung}
        placeholder={placeholder ?? beschriftung}
        className={stil.feld}
        {...rest}
      />
    </div>
  );
}
