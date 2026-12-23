import type { ButtonHTMLAttributes, ReactNode, Ref } from "react";

import { Zeichen, type ZeichenName } from "./Zeichen";
import stil from "./Spielknopf.module.css";

export type Spielton = "aktion" | "gut" | "fehler" | "warnung" | "neutral";

interface Props extends ButtonHTMLAttributes<HTMLButtonElement> {
  ton?: Spielton;
  groesse?: "md" | "lg" | "xl";
  zeichen?: ZeichenName | undefined;
  ref?: Ref<HTMLButtonElement>;
  children: ReactNode;
}

/**
 * Der große Knopf zum Spielen: Buzzer, „Richtig"/„Falsch", die Taste auf
 * dem Tablet. Er ist das Gegenstück zum `Knopf` - dort eine ruhige Kapsel
 * für Formulare, hier eine Fläche, die man mit dem Daumen trifft, ohne
 * hinzusehen, und die beim Drücken nachgibt.
 *
 * Der Ton sagt, was passiert; er ersetzt nicht das Wort darauf.
 */
export function Spielknopf({
  ton = "aktion",
  groesse = "lg",
  zeichen,
  type = "button",
  className,
  children,
  ref,
  ...rest
}: Props) {
  return (
    <button
      ref={ref}
      type={type}
      data-ton={ton}
      className={[stil.spielknopf, stil[groesse], className].filter(Boolean).join(" ")}
      {...rest}
    >
      {zeichen && <Zeichen name={zeichen} className={stil.zeichen} strich={2} />}
      {children}
    </button>
  );
}
