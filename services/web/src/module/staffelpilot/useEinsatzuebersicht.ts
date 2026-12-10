import { useCallback, useEffect, useState } from "react";

import { meldung } from "../../api/client";
import {
  fordereEinsatzuebersichtAn,
  ladeAuftrag,
  type Auftrag,
  type Seite,
  type SpielZeile,
} from "./api";

/** Wie oft nachgesehen wird, solange eine unterwegs ist. */
const TAKT_MS = 2000;

export interface Uebersichtslauf {
  spiel: SpielZeile;
  seite: Seite;
  /** `null`, solange die Anforderung unterwegs ist - oder abgewiesen wurde. */
  auftrag: Auftrag | null;
  fehler: string;
}

export function mannschaftVon(spiel: SpielZeile, seite: Seite): string {
  return seite === "heim" ? spiel.heim : spiel.gast;
}

/**
 * Eine Einsatzübersicht anfordern und zusehen, bis sie da ist.
 *
 * Auf der Seite und nicht im Menü: das Menü ist nach dem Klick zu, und das
 * Lesen aus DFBnet dauert eine Minute.
 */
export function useEinsatzuebersicht() {
  const [lauf, setLauf] = useState<Uebersichtslauf | null>(null);

  const starte = useCallback(async (spiel: SpielZeile, seite: Seite) => {
    const neu: Uebersichtslauf = { spiel, seite, auftrag: null, fehler: "" };
    setLauf(neu);
    try {
      setLauf({ ...neu, auftrag: await fordereEinsatzuebersichtAn(spiel.id, seite) });
    } catch (fehler) {
      setLauf({ ...neu, fehler: meldung(fehler) });
    }
  }, []);

  const auftrag = lauf?.auftrag ?? null;
  const unterwegs =
    auftrag !== null &&
    (auftrag.zustand === "angefordert" || auftrag.zustand === "laeuft")
      ? auftrag.id
      : null;

  useEffect(() => {
    if (unterwegs === null) return;
    const controller = new AbortController();
    const uhr = setInterval(() => {
      ladeAuftrag(unterwegs, controller.signal)
        .then((stand) => {
          // Inzwischen kann eine andere angefordert oder diese
          // ausgeblendet worden sein.
          setLauf((vorher) =>
            vorher?.auftrag?.id === stand.id ? { ...vorher, auftrag: stand } : vorher,
          );
        })
        .catch(() => {
          // Ein verpasster Blick. Der nächste kommt in zwei Sekunden.
        });
    }, TAKT_MS);
    return () => {
      clearInterval(uhr);
      controller.abort();
    };
  }, [unterwegs]);

  const ausblenden = useCallback(() => setLauf(null), []);

  return { lauf, starte, ausblenden };
}
