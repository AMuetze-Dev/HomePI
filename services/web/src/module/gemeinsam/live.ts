import { useEffect, useRef, useState } from "react";

/**
 * Ohne Stream: jede anderthalb Sekunden nachfragen, wie bisher. Ein Quiz ist
 * schneller als ein Tischtennisspiel - wer nach dem Zeigen fünf Sekunden auf
 * die Frage wartet, hat ein Drittel seiner Zeit verloren.
 */
export const TAKT = 1500;

/**
 * Mit Stream: nur noch ein Sicherheitsnetz. Der Server meldet jede Änderung
 * sofort; nachgefragt wird trotzdem ab und zu - falls eine Meldung nicht
 * ankommt, und damit die Leitung sieht, wer noch verbunden ist.
 */
export const RUHETAKT = 20_000;

/**
 * Erst nach so langer Stille gilt die Verbindung als getrennt. Der Server
 * schließt jeden Stream nach einigen Minuten selbst, und das Handy wechselt
 * Funkzellen - solche kurzen Lücken sieht niemand.
 */
export const GETRENNT_NACH = 4_000;

/**
 * Hält ein Gerät live: hört auf den Stream der Runde und holt bei jeder
 * Meldung den Stand über `holen` - mit denselben Endpunkten und Prüfungen
 * wie immer. Bricht die Verbindung ab, verbindet der Browser von selbst neu;
 * kommt das Netz oder der Tab zurück, wird sofort nachgeholt.
 *
 * `holen` meldet, ob es geklappt hat. `getrennt` ist wahr, solange weder
 * Stream noch Abruf durchkommen.
 */
export function useLive(
  adresse: string | null,
  holen: () => Promise<boolean>,
  beiReaktion?: (zeichen: string) => void,
): { getrennt: boolean } {
  const [getrennt, setGetrennt] = useState(false);
  const holenAktuell = useRef(holen);
  holenAktuell.current = holen;
  const reaktionAktuell = useRef(beiReaktion);
  reaktionAktuell.current = beiReaktion;

  useEffect(() => {
    if (!adresse) return;
    let vorbei = false;

    const nachfragen = async () => {
      const geklappt = await holenAktuell.current();
      if (!vorbei) setGetrennt(!geklappt);
    };

    const Quelle = typeof EventSource === "function" ? EventSource : null;
    let quelle: EventSource | null = null;
    let warnung: number | undefined;
    let abgerissen = false;

    if (Quelle) {
      quelle = new Quelle(adresse, { withCredentials: true });
      quelle.addEventListener("stand", () => void nachfragen());
      // Eine Reaktion ist kein neuer Stand - nur weiterreichen, nicht nachladen.
      quelle.addEventListener("reaktion", (ereignis) => {
        const zeichen = (ereignis as MessageEvent<string>).data;
        if (zeichen) reaktionAktuell.current?.(zeichen);
      });
      quelle.onopen = () => {
        window.clearTimeout(warnung);
        setGetrennt(false);
        // Nach einem Abriss holen, was in der Lücke passiert ist.
        if (abgerissen) void nachfragen();
        abgerissen = false;
      };
      quelle.onerror = () => {
        abgerissen = true;
        window.clearTimeout(warnung);
        warnung = window.setTimeout(() => {
          if (!vorbei) setGetrennt(true);
        }, GETRENNT_NACH);
      };
    }

    void nachfragen();
    const uhr = window.setInterval(() => void nachfragen(), Quelle ? RUHETAKT : TAKT);
    const zurueck = () => void nachfragen();
    const sichtbar = () => {
      if (document.visibilityState !== "hidden") void nachfragen();
    };
    window.addEventListener("online", zurueck);
    document.addEventListener("visibilitychange", sichtbar);

    return () => {
      vorbei = true;
      quelle?.close();
      window.clearInterval(uhr);
      window.clearTimeout(warnung);
      window.removeEventListener("online", zurueck);
      document.removeEventListener("visibilitychange", sichtbar);
    };
  }, [adresse]);

  return { getrennt };
}
