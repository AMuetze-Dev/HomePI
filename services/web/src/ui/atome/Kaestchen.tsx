import type { InputHTMLAttributes, ReactNode } from "react";

import { Zeichen } from "./Zeichen";
import stil from "./Kaestchen.module.css";

interface Props extends Omit<InputHTMLAttributes<HTMLInputElement>, "type" | "children"> {
  /** `haken` ist ein Kontrollkästchen, `punkt` ein Optionsfeld. */
  art?: "haken" | "punkt";
  /** `gross` für Flächen, die man mit dem Daumen bedient. */
  groesse?: "md" | "gross";
  /** Der sichtbare Text daneben - zugleich der Name. Ohne ihn: `aria-label`. */
  children?: ReactNode;
}

/**
 * Ein Kästchen mit seinem Text, auf einem echten `<input>` gebaut: Leertaste,
 * Pfeiltasten in der Gruppe und die Ansage „aktiviert" bringt der Browser
 * mit. Gezeichnet wird es selbst - das Kästchen des Systems ist auf jedem
 * Gerät ein anderes und im Dunkeln oft weiß.
 *
 * Die ganze Zeile nimmt den Klick an, nicht nur das Kästchen: Am Finger
 * trifft man den Text, nicht die 20 px daneben.
 */
export function Kaestchen({
  art = "haken",
  groesse = "md",
  children,
  className,
  ...rest
}: Props) {
  return (
    <label
      className={[stil.kaestchen, groesse === "gross" ? stil.gross : undefined, className]
        .filter(Boolean)
        .join(" ")}
    >
      <span className={stil.kasten}>
        <input
          type={art === "punkt" ? "radio" : "checkbox"}
          className={art === "punkt" ? `${stil.feld} ${stil.rund}` : stil.feld}
          {...rest}
        />
        {art === "punkt" ? (
          <span className={stil.marke} aria-hidden="true">
            <span className={stil.punkt} />
          </span>
        ) : (
          <Zeichen name="haken" className={stil.marke} strich={2.5} />
        )}
      </span>
      {children !== undefined && <span className={stil.text}>{children}</span>}
    </label>
  );
}
