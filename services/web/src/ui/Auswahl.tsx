import { useId, type SelectHTMLAttributes } from "react";

import stil from "./Feld.module.css";

interface Props extends Omit<SelectHTMLAttributes<HTMLSelectElement>, "id"> {
  beschriftung: string;
  hinweis?: string | undefined;
  /** Wie bei `Feld`: steht statt des Hinweises und ist mit dem Feld verbunden. */
  fehler?: string | undefined;
}

/**
 * Eine Auswahlliste mit Beschriftung - das `Feld` für `<select>`.
 *
 * Bis hierher konnte `Feld` nur `<input>`, und jedes Artefakt baute seine
 * Auswahl selbst: 29-mal, mit eigener Höhe, eigener Schrift und meist ohne
 * verbundenen Hinweis.
 */
export function Auswahl({
  beschriftung,
  hinweis,
  fehler,
  className,
  children,
  ...rest
}: Props) {
  const id = useId();
  const unten = fehler || hinweis;
  const untenId = unten ? `${id}-hinweis` : undefined;
  return (
    <div className={[stil.gruppe, className].filter(Boolean).join(" ")}>
      <label className={stil.beschriftung} htmlFor={id}>
        {beschriftung}
      </label>
      <select
        id={id}
        className={`${stil.eingabe} ${stil.auswahl}`}
        aria-describedby={untenId}
        aria-invalid={fehler ? true : undefined}
        {...rest}
      >
        {children}
      </select>
      {unten && (
        <span id={untenId} className={fehler ? stil.fehler : stil.hinweis}>
          {unten}
        </span>
      )}
    </div>
  );
}
