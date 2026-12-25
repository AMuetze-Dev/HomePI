import type { ButtonHTMLAttributes, ReactNode } from "react";

import { Druckflaeche } from "../atome/Druckflaeche";
import { Zeichen } from "../atome/Zeichen";
import stil from "./Klappkopf.module.css";

interface Props extends Omit<ButtonHTMLAttributes<HTMLButtonElement>, "children"> {
  offen: boolean;
  /**
   * In einer Fläche mit Innenabstand: Der Text steht bündig mit dem Inhalt
   * darunter, die Fläche beim Zeigen reicht in den Rand hinein.
   */
  buendig?: boolean;
  /** Der Kopf: Name, und was man vom Inhalt schon sehen soll. */
  children: ReactNode;
}

/**
 * Der Kopf eines Eintrags, der sich aufklappen lässt - eine Staffel, eine
 * Sektion der Bewertung, eine Buchung. Vorher baute jedes Artefakt ihn
 * selbst, fünfmal allein im StaffelPilot, und nur die Hälfte sagte dem
 * Screenreader, ob er offen ist.
 *
 * Der Pfeil rechts dreht sich mit; `aria-expanded` kommt aus `offen` und
 * kann deshalb nicht fehlen.
 */
export function Klappkopf({
  offen,
  buendig = false,
  className,
  children,
  ...rest
}: Props) {
  return (
    <Druckflaeche
      aria-expanded={offen}
      className={[stil.kopf, buendig ? stil.buendig : undefined, className]
        .filter(Boolean)
        .join(" ")}
      {...rest}
    >
      <span className={stil.inhalt}>{children}</span>
      <Zeichen name="runter" className={stil.pfeil} />
    </Druckflaeche>
  );
}
