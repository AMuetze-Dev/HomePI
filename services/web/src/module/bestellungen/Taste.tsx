import {
  useContext,
  useEffect,
  useRef,
  type AnchorHTMLAttributes,
  type ButtonHTMLAttributes,
} from "react";

import stil from "./Bestellungen.module.css";
import { EinweisungKontext, istGesperrt, SPERRE } from "./tippen";

type Art = "normal" | "haupt" | "gefahr";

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
    <button
      ref={ref}
      type={type}
      className={[stil.taste, className].filter(Boolean).join(" ")}
      data-art={art}
      data-ziel={istZiel || undefined}
      onClick={tippen}
      {...rest}
    />
  );
}

/** Ein Verweis, der aussieht wie eine Taste. */
export function TasteVerweis(props: AnchorHTMLAttributes<HTMLAnchorElement>) {
  return (
    <a
      className={stil.taste}
      data-art="normal"
      target="_blank"
      rel="noreferrer"
      {...props}
    />
  );
}
