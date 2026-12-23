import { useId, useState, type InputHTMLAttributes } from "react";

import feldStil from "./Feld.module.css";
import stil from "./Dateiwahl.module.css";

interface Props extends Omit<
  InputHTMLAttributes<HTMLInputElement>,
  "id" | "type" | "onChange"
> {
  beschriftung: string;
  hinweis?: string | undefined;
  fehler?: string | undefined;
  /** Die gewählten Dateien; leer, wenn die Wahl abgebrochen wurde. */
  onDateien: (dateien: File[]) => void;
}

/**
 * Ein Dateifeld im Stil der Knöpfe.
 *
 * Das Feld des Browsers ist je nach System grau, englisch beschriftet und
 * nicht zu gestalten; neun Stellen zeigten es so. Hier bleibt es das echte
 * `<input type="file">` - Tastatur, Screenreader und Ziehen-und-Ablegen
 * bringt es mit - und wird nur unsichtbar über einen gestalteten Knopf
 * gelegt. Daneben steht, was gewählt ist.
 */
export function Dateiwahl({
  beschriftung,
  hinweis,
  fehler,
  onDateien,
  className,
  multiple,
  ...rest
}: Props) {
  const id = useId();
  const [namen, setNamen] = useState<string[]>([]);
  const unten = fehler || hinweis;
  const untenId = unten ? `${id}-hinweis` : undefined;
  return (
    <div className={[feldStil.gruppe, className].filter(Boolean).join(" ")}>
      <span className={feldStil.beschriftung} aria-hidden="true">
        {beschriftung}
      </span>
      <div className={stil.zeile}>
        <label className={stil.knopf} htmlFor={id}>
          {multiple ? "Dateien wählen" : "Datei wählen"}
          <input
            id={id}
            type="file"
            multiple={multiple}
            className={stil.feld}
            aria-label={beschriftung}
            aria-describedby={untenId}
            aria-invalid={fehler ? true : undefined}
            onChange={(e) => {
              const dateien = Array.from(e.currentTarget.files ?? []);
              setNamen(dateien.map((d) => d.name));
              onDateien(dateien);
            }}
            {...rest}
          />
        </label>
        <span className={stil.name}>
          {namen.length ? namen.join(", ") : "Keine Datei gewählt"}
        </span>
      </div>
      {unten && (
        <span id={untenId} className={fehler ? feldStil.fehler : feldStil.hinweis}>
          {unten}
        </span>
      )}
    </div>
  );
}
