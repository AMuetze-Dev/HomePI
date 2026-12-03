import { useCallback, useEffect, useState } from "react";
import type { ReactNode } from "react";

import * as api from "../api/anmeldung";
import type { Benutzer, Rolle } from "../api/anmeldung";
import { AnmeldungKontext, RANG, type Anmeldung } from "./kontext";

/** Fragt beim Start einmal, wer angemeldet ist, und hält die Antwort. */
export function AnmeldungProvider({ children }: { children: ReactNode }) {
  const [benutzer, setBenutzer] = useState<Benutzer | null>(null);
  const [laedt, setLaedt] = useState(true);
  const [startpasswort, setStartpasswort] = useState<string | null>(null);

  useEffect(() => {
    const controller = new AbortController();

    api
      .holeIch(controller.signal)
      .then(setBenutzer)
      .catch(() => {
        // Ein nicht erreichbares Gateway ist etwas anderes als "nicht
        // angemeldet" - für diese Ansicht bleibt das Ergebnis dasselbe.
        setBenutzer(null);
      })
      .finally(() => {
        if (!controller.signal.aborted) setLaedt(false);
      });

    return () => controller.abort();
  }, []);

  const anmelden = useCallback(async (name: string, passwort: string) => {
    const angemeldet = await api.anmelden(name, passwort);
    setStartpasswort(angemeldet.passwort_wechseln ? passwort : null);
    setBenutzer(angemeldet);
  }, []);

  const abmelden = useCallback(async () => {
    try {
      await api.abmelden();
    } catch {
      // Bewusst geschluckt. Scheitert der Aufruf, bleibt die Sitzung auf dem
      // Server bis zum Ablauf bestehen - dagegen kann das Frontend nichts
      // ausrichten. Angemeldet zu bleiben, weil das Netz kurz weg war, wäre
      // aber das schlechtere von beiden.
    }
    setStartpasswort(null);
    setBenutzer(null);
  }, []);

  // Die Ersteinrichtung legt den ersten Verwalter an und meldet ihn in
  // einem Zug an. Ohne diesen Weg muesste die Oberflaeche danach neu
  // laden, nur um zu erfahren, was sie schon weiss.
  const uebernimm = useCallback((neuer: Benutzer) => {
    if (!neuer.passwort_wechseln) setStartpasswort(null);
    setBenutzer(neuer);
  }, []);

  const darf = useCallback(
    (artefakt: string, benoetigt: Rolle = "leser") => {
      const vorhanden = benutzer?.rechte[artefakt];
      return vorhanden !== undefined && RANG[vorhanden] >= RANG[benoetigt];
    },
    [benutzer],
  );

  const wert: Anmeldung = {
    zustand: laedt ? "laedt" : benutzer ? "angemeldet" : "abgemeldet",
    mussPasswortWechseln: benutzer?.passwort_wechseln ?? false,
    benutzer,
    anmelden,
    abmelden,
    uebernimm,
    darf,
    startpasswort,
  };

  return <AnmeldungKontext.Provider value={wert}>{children}</AnmeldungKontext.Provider>;
}
