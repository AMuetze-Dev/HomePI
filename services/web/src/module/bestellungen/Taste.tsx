import {
  useContext,
  useEffect,
  useRef,
  type AnchorHTMLAttributes,
  type ButtonHTMLAttributes,
} from "react";

import { Spielknopf, type Spielton } from "../../ui";
import stil from "./Bestellungen.module.css";
import { EinweisungKontext, istGesperrt, SPERRE } from "./tippen";

type Art = "normal" | "haupt" | "gefahr";

const TON: Record<Art, Spielton> = {
  normal: "neutral",
  haupt: "aktion",
  gefahr: "fehler",
};

interface Props extends Omit<ButtonHTMLAttributes<HTMLButtonElement>, "onClick"> {
  /** Woran die Einführung den Knopf erkennt. */
  taste?: string;
  art?: Art;
  /** Zählt bei jedem Tipp, also mit kurzer Sperre. */
  zaehlt?: boolean;
  /** Geht auch, wenn die Einführung etwas anderes will. */
  immer?: boolean;
  onClick?: () => void;
}

/** Der Knopf dieses Artefakts: groß genug für eine unsichere Hand. */
export function Taste({
  taste = "",
  art = "normal",
  zaehlt = false,
  immer = false,
  type = "button",
  className,
  onClick,
  children,
  ...rest
}: Props) {
  const einweisung = useContext(EinweisungKontext);
  const ref = useRef<HTMLButtonElement>(null);
  const zuletzt = useRef(-Infinity);
  const istZiel = einweisung !== null && taste !== "" && einweisung.ziel === taste;

  useEffect(() => {
    if (istZiel) ref.current?.scrollIntoView?.({ block: "nearest", behavior: "smooth" });
  }, [istZiel]);

  function tippen(ereignis: React.MouseEvent) {
    const abstand = performance.now() - zuletzt.current;
    if (istGesperrt() || abstand < (zaehlt ? SPERRE.zaehlen : SPERRE.sonst)) {
      ereignis.preventDefault();
      return;
    }
    zuletzt.current = performance.now();
    if (einweisung && !istZiel && !immer) {
      einweisung.daneben();
      return;
    }
    onClick?.();
    if (istZiel) einweisung.getroffen();
  }

  return (
    <Spielknopf
      ref={ref}
      type={type}
      ton={TON[art]}
      groesse="md"
      className={[stil.taste, className].filter(Boolean).join(" ")}
      data-ziel={istZiel || undefined}
      onClick={tippen}
      {...rest}
    >
      {children}
    </Spielknopf>
  );
}

/** Ein Verweis, der aussieht wie eine Taste. */
export function TasteVerweis(props: AnchorHTMLAttributes<HTMLAnchorElement>) {
  return <a className={stil.taste} target="_blank" rel="noreferrer" {...props} />;
}
