import type {
  InputHTMLAttributes,
  Ref,
  SelectHTMLAttributes,
  TextareaHTMLAttributes,
} from "react";

import stil from "./Eingabe.module.css";

/**
 * Wie breit ein Feld steht. `voll` füllt die Spalte; `zahl` ist so breit wie
 * eine dreistellige Zahl - für Punkte und Mengen in einer Tabellenzeile.
 */
type Breite = "voll" | "zahl" | "inhalt";
type Groesse = "sm" | "md";

interface Aussehen {
  breite?: Breite | undefined;
  groesse?: Groesse | undefined;
}

function klassen(
  art: string | undefined,
  { breite = "voll", groesse = "md" }: Aussehen,
  className?: string,
) {
  return [
    stil.eingabe,
    art,
    stil[breite],
    groesse === "sm" ? stil.klein : undefined,
    className,
  ]
    .filter(Boolean)
    .join(" ");
}

/**
 * Die nackten Felder - ohne Beschriftung, für Stellen, an denen die Zeile
 * selbst sagt, was hinein gehört (eine Tabellenzelle, ein Paar links und
 * rechts). Wo eine Beschriftung darüber stehen soll, ist `Feld`, `Auswahl`
 * oder `Textfeld` das Richtige; sie bauen auf genau diesen hier.
 *
 * Ohne sichtbare Beschriftung braucht das Feld `aria-label` - sonst ist es
 * für einen Screenreader namenlos.
 */
export function Eingabe({
  breite,
  groesse,
  className,
  ref,
  ...rest
}: Aussehen & InputHTMLAttributes<HTMLInputElement> & { ref?: Ref<HTMLInputElement> }) {
  return (
    <input
      ref={ref}
      className={klassen(undefined, { breite, groesse }, className)}
      {...rest}
    />
  );
}

/** Die nackte Auswahlliste mit eigenem Pfeil statt dem des Systems. */
export function Wahl({
  breite,
  groesse,
  className,
  children,
  ...rest
}: Aussehen & SelectHTMLAttributes<HTMLSelectElement>) {
  return (
    <select className={klassen(stil.auswahl, { breite, groesse }, className)} {...rest}>
      {children}
    </select>
  );
}

/** Das nackte mehrzeilige Feld; die Höhe kommt aus `rows`. */
export function Mehrzeiler({
  breite,
  className,
  rows = 3,
  ref,
  ...rest
}: Omit<Aussehen, "groesse"> &
  TextareaHTMLAttributes<HTMLTextAreaElement> & { ref?: Ref<HTMLTextAreaElement> }) {
  return (
    <textarea
      ref={ref}
      rows={rows}
      className={klassen(stil.mehrzeilig, { breite }, className)}
      {...rest}
    />
  );
}
