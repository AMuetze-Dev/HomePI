import { useId, useState, type InputHTMLAttributes, type Ref } from "react";

import { Dateiknopf } from "../atome/Dateiknopf";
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
  ref?: Ref<HTMLInputElement>;
}

/**
 * Ein Dateifeld mit Beschriftung: der `Dateiknopf`, daneben was gewählt ist,
 * darunter Hinweis oder Fehler - wie bei jedem anderen Feld.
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
        <Dateiknopf
          multiple={multiple}
          aria-label={beschriftung}
          aria-describedby={untenId}
          aria-invalid={fehler ? true : undefined}
          onDateien={(dateien) => {
            setNamen(dateien.map((d) => d.name));
            onDateien(dateien);
          }}
          {...rest}
        >
          {multiple ? "Dateien wählen" : "Datei wählen"}
        </Dateiknopf>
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
