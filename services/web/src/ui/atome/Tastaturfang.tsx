import type { ChangeEvent, KeyboardEvent, Ref } from "react";

import stil from "./Tastaturfang.module.css";

/** Hält das Feld nie leer - sonst meldet die Rücktaste am Handy nichts:
 * dessen Tastaturen schicken oft keinen Tastencode, nur die Änderung. */
const PLATZHALTER = " ";

interface Props {
  /** Für Vorleser - sehen kann man das Feld nicht. */
  beschriftung: string;
  /** Was getippt wurde, so wie es kam: ein Zeichen oder ein ganzes Stück. */
  onZeichen: (text: string) => void;
  onZurueck: () => void;
  /** Alle übrigen Tasten, etwa Pfeile. */
  onTaste?: ((e: KeyboardEvent<HTMLInputElement>) => void) | undefined;
  ref?: Ref<HTMLInputElement>;
}

/**
 * Fängt die Tastatur für eine Fläche, die selbst kein Eingabefeld ist - ein
 * Kreuzworträtsel, in dessen Gitter man direkt tippt. Unsichtbar, aber
 * fokussierbar: Am Handy holt erst ein fokussiertes Feld die Tastatur.
 *
 * Wer es benutzt, legt es in ein Element mit `position: relative` und ruft
 * `focus()` beim Antippen der Fläche auf.
 */
export function Tastaturfang({
  beschriftung,
  onZeichen,
  onZurueck,
  onTaste,
  ref,
}: Props) {
  function ansEnde(feld: HTMLInputElement) {
    feld.setSelectionRange(PLATZHALTER.length, PLATZHALTER.length);
  }

  function geaendert(e: ChangeEvent<HTMLInputElement>) {
    const wert = e.target.value;
    if (wert.length < PLATZHALTER.length) onZurueck();
    else if (wert.length > PLATZHALTER.length) onZeichen(wert.slice(PLATZHALTER.length));
    e.target.value = PLATZHALTER;
    ansEnde(e.target);
  }

  return (
    <input
      ref={ref}
      className={stil.fang}
      aria-label={beschriftung}
      defaultValue={PLATZHALTER}
      autoCapitalize="characters"
      autoComplete="off"
      autoCorrect="off"
      spellCheck={false}
      onFocus={(e) => ansEnde(e.target)}
      onChange={geaendert}
      onKeyDown={onTaste}
    />
  );
}
