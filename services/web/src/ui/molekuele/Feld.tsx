import { useId, useState, type InputHTMLAttributes, type Ref } from "react";

import { Eingabe } from "../atome/Eingabe";
import stil from "./Feld.module.css";

interface Props extends Omit<InputHTMLAttributes<HTMLInputElement>, "id"> {
  beschriftung: string;
  hinweis?: string | undefined;
  /**
   * Was an der Eingabe nicht stimmt - steht am Feld statt des Hinweises und
   * ist mit ihm verbunden. Der Aufrufer entscheidet, WANN er es setzt: in
   * der Regel erst beim Verlassen, nicht beim ersten Tastendruck.
   */
  fehler?: string | undefined;
  /** Zum Fokussieren - etwa auf das erste leere Feld nach dem Absenden. */
  ref?: Ref<HTMLInputElement>;
}

/**
 * Beschriftung und Feld gehören zusammen - deshalb vergibt die Komponente
 * die Kennung selbst. Ein Feld ohne verbundenes Label ist für einen
 * Screenreader schlicht namenlos, und genau das passiert, wenn man das
 * Verbinden dem Aufrufer überlässt.
 *
 * Ein Passwortfeld bringt seinen Knopf zum Anzeigen selbst mit. Ein
 * Startpasswort wird vom Zettel abgetippt; wer nicht sieht, was er getippt
 * hat, findet den Fehler nicht.
 */
export function Feld({ beschriftung, hinweis, fehler, className, type, ...rest }: Props) {
  const id = useId();
  const [sichtbar, setSichtbar] = useState(false);
  const unten = fehler || hinweis;
  const untenId = unten ? `${id}-hinweis` : undefined;
  const passwort = type === "password";

  const eingabe = (
    <Eingabe
      id={id}
      className={passwort ? stil.mitKnopf : undefined}
      type={passwort && sichtbar ? "text" : type}
      aria-describedby={untenId}
      aria-invalid={fehler ? true : undefined}
      {...rest}
    />
  );

  return (
    <div className={[stil.gruppe, className].filter(Boolean).join(" ")}>
      <label className={stil.beschriftung} htmlFor={id}>
        {beschriftung}
      </label>
      {passwort ? (
        <div className={stil.zeile}>
          {eingabe}
          <button
            type="button"
            className={stil.zeigen}
            // Nicht "Passwort anzeigen": getByLabel("Passwort") in den
            // Oberflächentests träfe sonst Feld UND Knopf.
            aria-label="Eingabe anzeigen"
            aria-pressed={sichtbar}
            onClick={() => setSichtbar((alt) => !alt)}
          >
            {sichtbar ? "Verbergen" : "Anzeigen"}
          </button>
        </div>
      ) : (
        eingabe
      )}
      {unten && (
        <span id={untenId} className={fehler ? stil.fehler : stil.hinweis}>
          {unten}
        </span>
      )}
    </div>
  );
}
