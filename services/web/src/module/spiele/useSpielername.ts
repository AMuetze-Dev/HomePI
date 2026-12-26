import { useContext, useState } from "react";

import { AnmeldungKontext } from "../../anmeldung/kontext";

/** So lang darf ein Name am Tisch sein - wie das Feld es zulässt. */
export const NAMENSLAENGE = 30;

/**
 * Der Name, mit dem man sich an den Tisch setzt.
 *
 * Wer angemeldet ist, findet seinen Anzeigenamen schon im Feld und muss ihn
 * nicht jedes Mal tippen. Er bleibt ein Vorschlag: ändert oder leert man das
 * Feld, gilt das Getippte. Die Anmeldung kommt erst nach dem ersten Rendern;
 * deshalb wird der Vorschlag gelesen statt einmal in den Zustand kopiert.
 *
 * Ohne Anmeldung darüber - eine Seite allein im Test - bleibt das Feld leer.
 */
export function useSpielername(): [string, (name: string) => void] {
  const anmeldung = useContext(AnmeldungKontext);
  const vorschlag = (anmeldung?.benutzer?.anzeigename ?? "")
    .trim()
    .slice(0, NAMENSLAENGE);
  const [getippt, setGetippt] = useState<string | null>(null);
  return [getippt ?? vorschlag, setGetippt];
}
