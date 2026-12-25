import type { ButtonHTMLAttributes, Ref } from "react";

import stil from "./Druckflaeche.module.css";

/**
 * Ein Knopf ohne eigenes Aussehen - für alles, was man antippt und das
 * selbst wie ein Inhalt aussieht: eine Zeile, eine Karte, ein Spiel in der
 * Liste, die Fläche über einem Bild.
 *
 * Er bringt nur mit, was jeder solche Knopf braucht und vorher fast jeder
 * vergaß: `type="button"` (sonst schickt er das Formular ab, in dem er
 * steht), den Fokusring und den Druckpunkt. Wie er aussieht, bestimmt der
 * Aufrufer über `className` - die Grundregeln hier haben keine Gewichtung
 * und verlieren gegen jede Klasse.
 */
export function Druckflaeche({
  type = "button",
  className,
  ref,
  ...rest
}: ButtonHTMLAttributes<HTMLButtonElement> & { ref?: Ref<HTMLButtonElement> }) {
  return (
    <button
      ref={ref}
      type={type}
      className={[stil.druckflaeche, className].filter(Boolean).join(" ")}
      {...rest}
    />
  );
}
