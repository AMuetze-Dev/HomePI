import { useId, type TextareaHTMLAttributes } from "react";

import stil from "./Feld.module.css";

interface Props extends Omit<TextareaHTMLAttributes<HTMLTextAreaElement>, "id"> {
  beschriftung: string;
  hinweis?: string | undefined;
  fehler?: string | undefined;
}

/** Ein mehrzeiliges `Feld` - gleiche Beschriftung, gleicher Fehler am Feld. */
export function Textfeld({
  beschriftung,
  hinweis,
  fehler,
  className,
  rows = 4,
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
      <textarea
        id={id}
        rows={rows}
        className={`${stil.eingabe} ${stil.mehrzeilig}`}
        aria-describedby={untenId}
        aria-invalid={fehler ? true : undefined}
        {...rest}
      />
      {unten && (
        <span id={untenId} className={fehler ? stil.fehler : stil.hinweis}>
          {unten}
        </span>
      )}
    </div>
  );
}
