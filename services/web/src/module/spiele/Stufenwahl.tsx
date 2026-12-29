import { useCallback, useEffect, useRef, useState, type ReactNode } from "react";

import { Dialog, Druckflaeche } from "../../ui";
import type { SpielInfo, Stufe } from "./api";
import stil from "./Stufenwahl.module.css";

const NAME: Record<Stufe, string> = {
  leicht: "Leicht",
  mittel: "Mittel",
  schwer: "Schwer",
};
const MERKER = "homepi.spiele.stufen";

/** Die zuletzt gewählte Stufe je Spiel - auf diesem Gerät. */
export function gemerkteStufe(kennung: string): Stufe | undefined {
  try {
    const alle = JSON.parse(localStorage.getItem(MERKER) ?? "{}") as Record<
      string,
      Stufe
    >;
    return alle[kennung];
  } catch {
    return undefined;
  }
}

function merke(kennung: string, stufe: Stufe) {
  try {
    const alle = JSON.parse(localStorage.getItem(MERKER) ?? "{}") as Record<
      string,
      Stufe
    >;
    localStorage.setItem(MERKER, JSON.stringify({ ...alle, [kennung]: stufe }));
  } catch {
    // Ohne Speicher wird eben jedes Mal mittel vorgeschlagen.
  }
}

export function stufenName(stufe: Stufe): string {
  return NAME[stufe];
}

/**
 * Fragt vor einem Rätsel, das der Computer legt, wie schwer es sein soll.
 * Antwortet mit der Stufe - oder `null`, wenn doch nicht gespielt wird.
 * Ein Spiel ohne Stufen fragt nicht und antwortet sofort mit `undefined`.
 *
 * Die zuletzt gewählte Stufe steht im Fokus: Ein Tipp, und es geht los wie
 * beim letzten Mal.
 */
export function useStufenwahl(): [
  (spiel: SpielInfo | undefined) => Promise<Stufe | null | undefined>,
  ReactNode,
] {
  const [spiel, setSpiel] = useState<SpielInfo | null>(null);
  const antwort = useRef<((stufe: Stufe | null) => void) | null>(null);
  const vorschlag = useRef<HTMLButtonElement>(null);

  const frage = useCallback((neu: SpielInfo | undefined) => {
    if (!neu?.stufen?.length) return Promise.resolve(undefined);
    return new Promise<Stufe | null>((aufloesen) => {
      antwort.current?.(null);
      antwort.current = aufloesen;
      setSpiel(neu);
    });
  }, []);

  const beende = (stufe: Stufe | null) => {
    if (spiel && stufe) merke(spiel.kennung, stufe);
    antwort.current?.(stufe);
    antwort.current = null;
    setSpiel(null);
  };

  // Nach dem Öffnen: Der Dialog setzt den Fokus auf seinen ersten Knopf,
  // gewollt ist die vorgeschlagene Stufe.
  useEffect(() => {
    if (spiel) vorschlag.current?.focus();
  }, [spiel]);

  const zuletzt = spiel ? gemerkteStufe(spiel.kennung) : undefined;
  const vorgeschlagen = zuletzt ?? "mittel";

  const element = (
    <Dialog
      titel={spiel ? `${spiel.titel} - wie schwer?` : ""}
      offen={spiel !== null}
      onSchliessen={() => beende(null)}
    >
      <ul className={stil.stufen}>
        {spiel?.stufen?.map((s) => (
          <li key={s.wert}>
            <Druckflaeche
              {...(s.wert === vorgeschlagen ? { ref: vorschlag } : {})}
              className={stil.stufe}
              data-stufe={s.wert}
              data-vorschlag={s.wert === vorgeschlagen || undefined}
              onClick={() => beende(s.wert)}
            >
              <span className={stil.kopf}>
                <span className={stil.name}>{NAME[s.wert]}</span>
                {s.wert === zuletzt && <span className={stil.zuletzt}>zuletzt</span>}
              </span>
              <span className={stil.text}>{s.text}</span>
            </Druckflaeche>
          </li>
        ))}
      </ul>
    </Dialog>
  );

  return [frage, element];
}
