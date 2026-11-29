import stil from "./Quiz.module.css";

/**
 * Ein leiser Hinweis, solange die Verbindung weg ist - unten in der Mitte,
 * ohne etwas zu verdecken. Die Anzeige bleibt beim letzten Stand, und
 * sobald das Gerät wieder durchkommt, holt es nach, was in der Lücke war.
 *
 * Die Statuszeile steht immer im DOM, damit ein Screenreader die Änderung
 * vorliest; sichtbar ist sie nur bei einem Abbruch.
 */
export function Verbindung({ getrennt }: { getrennt: boolean }) {
  return (
    <p className={stil.verbindungshinweis} role="status" data-sichtbar={getrennt}>
      {getrennt ? "Verbindung unterbrochen - verbinde neu …" : ""}
    </p>
  );
}
