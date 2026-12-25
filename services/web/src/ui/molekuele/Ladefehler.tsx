import { Hinweis } from "./Hinweis";
import { Knopf } from "../atome/Knopf";

interface Props {
  /** Die Meldung des Backends, wörtlich. */
  meldung: string;
  /** Lädt erneut. Ohne sie bliebe nur das Neuladen der ganzen Seite. */
  onErneut: () => void;
}

/**
 * Was eine Ansicht zeigt, wenn ihr Abruf scheitert.
 *
 * Bis hierher stand an über hundert Stellen ein Fehlerhinweis ohne Ausweg -
 * und sechsmal ein „Erneut versuchen", jedes Mal anders gebaut.
 */
export function Ladefehler({ meldung, onErneut }: Props) {
  return (
    <Hinweis
      ton="fehler"
      dringend
      aktion={
        <Knopf groesse="sm" onClick={onErneut}>
          Erneut versuchen
        </Knopf>
      }
    >
      {meldung}
    </Hinweis>
  );
}
