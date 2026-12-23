import { useCallback, useId, useRef, useState, type ReactNode } from "react";

import { Dialog } from "./Dialog";
import dialogStil from "./Dialog.module.css";
import { Knopf } from "../atome/Knopf";

export interface Frage {
  titel: string;
  /** Was danach anders ist - konkret: „Miete verschwindet aus allen Monaten". */
  text?: ReactNode;
  /** Das Wort auf dem Knopf. Ein Verb, nicht „OK". */
  ja: string;
  nein?: string;
  /** Zerstörend: Rand und Schrift des Knopfes in der Fehlerfarbe -
   *  weiterhin keine gefüllte Fläche (docs/08-design.md). */
  gefaehrlich?: boolean;
}

/**
 * Eine Rückfrage im Stil der Oberfläche statt `window.confirm`.
 *
 *     const [bestaetige, bestaetigung] = useBestaetigung();
 *     if (!(await bestaetige({ titel: "Posten entfernen?", ja: "Entfernen" }))) return;
 *     …
 *     return <>{…}{bestaetigung}</>;
 *
 * Ohne Provider: Jede Ansicht trägt ihren Dialog selbst. Das hält Tests
 * schlicht (keine Hülle nötig) und die Frage dort, wo sie gestellt wird.
 */
export function useBestaetigung(): [(frage: Frage) => Promise<boolean>, ReactNode] {
  const [frage, setFrage] = useState<Frage | null>(null);
  const antwort = useRef<((ja: boolean) => void) | null>(null);
  const textId = useId();

  const bestaetige = useCallback(
    (neu: Frage) =>
      new Promise<boolean>((aufloesen) => {
        antwort.current?.(false);
        antwort.current = aufloesen;
        setFrage(neu);
      }),
    [],
  );

  const beende = (ja: boolean) => {
    antwort.current?.(ja);
    antwort.current = null;
    setFrage(null);
  };

  const element = (
    <Dialog
      titel={frage?.titel ?? ""}
      offen={frage !== null}
      onSchliessen={() => beende(false)}
      rolle="alertdialog"
      beschreibung={frage?.text ? textId : undefined}
      ohneSchliessen
    >
      {frage?.text && (
        <p id={textId} className={dialogStil.text}>
          {frage.text}
        </p>
      )}
      <div className={dialogStil.knoepfe}>
        <Knopf auspraegung="leise" onClick={() => beende(false)}>
          {frage?.nein ?? "Abbrechen"}
        </Knopf>
        <Knopf
          auspraegung="primaer"
          className={frage?.gefaehrlich ? dialogStil.gefahr : undefined}
          onClick={() => beende(true)}
        >
          {frage?.ja}
        </Knopf>
      </div>
    </Dialog>
  );

  return [bestaetige, element];
}
