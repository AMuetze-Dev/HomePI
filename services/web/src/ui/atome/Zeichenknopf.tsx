import type { ButtonHTMLAttributes, ReactElement } from "react";

import { Zeichen, type ZeichenName } from "./Zeichen";
import stil from "./Zeichenknopf.module.css";

interface Props extends Omit<
  ButtonHTMLAttributes<HTMLButtonElement>,
  "children" | "aria-label" | "title"
> {
  /** Ein Name aus dem Zeichensatz oder ein eigenes Zeichen (etwa im Quiz). */
  zeichen: ZeichenName | ReactElement;
  /**
   * Was der Knopf tut. Ein Knopf, der nur ein Zeichen zeigt, braucht einen
   * Namen für Screenreader und einen Hinweis beim Darüberfahren - beides
   * kommt von hier, und weil es Pflicht ist, fehlt es nirgends.
   */
  beschriftung: string;
  auspraegung?: "leise" | "getoent" | "gefuellt";
  groesse?: "sm" | "md";
}

/** Ein runder Knopf, der nur ein Zeichen zeigt. */
export function Zeichenknopf({
  zeichen,
  beschriftung,
  auspraegung = "leise",
  groesse = "md",
  type = "button",
  className,
  ...rest
}: Props) {
  return (
    <button
      type={type}
      aria-label={beschriftung}
      title={beschriftung}
      className={[stil.knopf, stil[auspraegung], stil[groesse], className]
        .filter(Boolean)
        .join(" ")}
      {...rest}
    >
      {typeof zeichen === "string" ? <Zeichen name={zeichen} /> : zeichen}
    </button>
  );
}
