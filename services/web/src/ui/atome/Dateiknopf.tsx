import type { InputHTMLAttributes, ReactNode, Ref } from "react";

import knopfStil from "./Knopf.module.css";
import stil from "./Dateiknopf.module.css";

interface Props extends Omit<
  InputHTMLAttributes<HTMLInputElement>,
  "type" | "onChange" | "children"
> {
  /** Was der Knopf sagt - zugleich der Name des Dateifelds. */
  children: ReactNode;
  /** Die gewählten Dateien; leer, wenn die Wahl abgebrochen wurde. */
  onDateien: (dateien: File[]) => void;
  auspraegung?: "primaer" | "sekundaer" | "leise";
  groesse?: "sm" | "md";
  ref?: Ref<HTMLInputElement>;
}

/**
 * Ein Knopf, der Dateien wählt. Darunter liegt das echte
 * `<input type="file">` - Tastatur, Screenreader und Ablegen einer Datei
 * bringt es mit -, unsichtbar über die ganze Fläche gelegt. Das Feld des
 * Browsers selbst ist je nach System grau, englisch beschriftet und nicht
 * zu gestalten.
 *
 * Nach jeder Wahl wird das Feld geleert: Sonst löst dieselbe Datei beim
 * zweiten Versuch nichts aus, etwa nachdem der Dienst sie abgelehnt hat.
 */
export function Dateiknopf({
  children,
  onDateien,
  auspraegung = "sekundaer",
  groesse = "md",
  className,
  ref,
  ...rest
}: Props) {
  return (
    <label
      className={[
        knopfStil.knopf,
        knopfStil[auspraegung],
        knopfStil[groesse],
        stil.dateiknopf,
        className,
      ]
        .filter(Boolean)
        .join(" ")}
    >
      {children}
      <input
        ref={ref}
        type="file"
        className={stil.feld}
        onChange={(e) => {
          onDateien(Array.from(e.currentTarget.files ?? []));
          e.currentTarget.value = "";
        }}
        {...rest}
      />
    </label>
  );
}
