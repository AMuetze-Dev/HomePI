import { createContext, useContext, useEffect, useRef, useState } from "react";

import { ladeVorrat, vorratsAdresse, type Vorratsteil } from "./api";

/**
 * Der Vorrat: die Bilder der Runde, schon vor der Frage auf dem Handy.
 *
 * Ein Bild ist erst mit der Frage öffentlich - es ist oft die halbe
 * Antwort. Wer es dann erst laden muss, sieht die Frage bei schlechtem Netz
 * Sekunden später als die anderen. Deshalb holt jedes Gerät die Bilder
 * vorab, klein und verschlüsselt; mit der Frage kommt im Rundenstand nur der
 * Schlüssel, ein paar Byte. Das Bild steht dann sofort da.
 *
 * Ohne WebCrypto (eine Seite ohne https, außer localhost) lädt der Vorrat
 * nichts: Öffnen ließe es sich ohnehin nicht. Dann holt die Seite das Bild
 * wie bisher - aber in der kleinen Fassung.
 */

/** Ob dieser Browser AES-GCM kann - nur in einem sicheren Kontext. */
export function webcryptoDa(): boolean {
  return typeof globalThis.crypto?.subtle?.decrypt === "function";
}

/** base64url ohne Auffüllung, wie der Server den Schlüssel schickt. */
export function alsBytes(text: string): Uint8Array<ArrayBuffer> {
  const normal = text.replace(/-/g, "+").replace(/_/g, "/");
  const roh = atob(normal + "=".repeat((4 - (normal.length % 4)) % 4));
  return Uint8Array.from(roh, (zeichen) => zeichen.charCodeAt(0));
}

const kennung = (frage: number, teil: string) => `${frage}/${teil}`;

/** Die verschlüsselten Bilder im Speicher der Seite. */
export class Vorratsspeicher {
  private readonly daten = new Map<string, { teil: Vorratsteil; geheim: ArrayBuffer }>();

  hat(frage: number, teil: string): boolean {
    return this.daten.has(kennung(frage, teil));
  }

  /** Noch nicht da, oder in einer alten Fassung. */
  braucht(teil: Vorratsteil): boolean {
    return this.daten.get(kennung(teil.frage, teil.teil))?.teil.version !== teil.version;
  }

  ablegen(teil: Vorratsteil, geheim: ArrayBuffer): void {
    this.daten.set(kennung(teil.frage, teil.teil), { teil, geheim });
  }

  /** Das Bild als Blob - oder `null`, wenn es fehlt oder der Schlüssel nicht passt. */
  async entsperren(
    frage: number,
    teil: string,
    schluessel: string,
  ): Promise<Blob | null> {
    const eintrag = this.daten.get(kennung(frage, teil));
    if (!eintrag || !webcryptoDa()) return null;
    try {
      const key = await crypto.subtle.importKey(
        "raw",
        alsBytes(schluessel),
        "AES-GCM",
        false,
        ["decrypt"],
      );
      const klar = await crypto.subtle.decrypt(
        { name: "AES-GCM", iv: new Uint8Array(eintrag.geheim, 0, 12) },
        key,
        new Uint8Array(eintrag.geheim, 12),
      );
      return new Blob([klar], { type: eintrag.teil.mime });
    } catch {
      // Falscher Schlüssel oder kaputte Daten: dann lädt die Seite normal.
      return null;
    }
  }
}

/** So oft wird ein Bild versucht, bevor der Vorrat es lässt. */
const VERSUCHE = 3;

/**
 * Lädt den Vorrat einer Runde - ein Bild nach dem anderen, mit niedriger
 * Priorität. Solange eine Frage offen ist, pausiert er: Dann hat die
 * Antwort Vorrang vor dem Bild der übernächsten Frage.
 */
export function useVorrat(
  code: string | null,
  frageOffen: boolean,
  { pause = 3000 }: { pause?: number } = {},
): Vorratsspeicher {
  const [vorrat] = useState(() => new Vorratsspeicher());
  const offen = useRef(frageOffen);
  offen.current = frageOffen;

  useEffect(() => {
    if (!code || !webcryptoDa()) return;
    const abbruch = new AbortController();
    const schlafen = (ms: number) =>
      new Promise<void>((weiter) => {
        const uhr = window.setTimeout(weiter, ms);
        abbruch.signal.addEventListener("abort", () => window.clearTimeout(uhr));
      });

    async function laden(rundencode: string) {
      let liste: Vorratsteil[];
      try {
        liste = await ladeVorrat(rundencode, abbruch.signal);
      } catch {
        return; // Kein Vorrat - die Seite lädt Bilder dann wie bisher.
      }
      for (const teil of liste) {
        let versuche = 0;
        while (!abbruch.signal.aborted && vorrat.braucht(teil) && versuche < VERSUCHE) {
          if (offen.current) {
            await schlafen(Math.min(pause, 500));
            continue;
          }
          versuche += 1;
          try {
            const antwort = await fetch(vorratsAdresse(rundencode, teil), {
              credentials: "include",
              signal: abbruch.signal,
              priority: "low",
            });
            if (antwort.ok) vorrat.ablegen(teil, await antwort.arrayBuffer());
            else await schlafen(pause);
          } catch {
            if (abbruch.signal.aborted) return;
            await schlafen(pause);
          }
        }
        if (abbruch.signal.aborted) return;
      }
    }

    void laden(code);
    return () => abbruch.abort();
  }, [code, vorrat, pause]);

  return vorrat;
}

export interface Entsperrt {
  /** Fertig mit Entschlüsseln. Vorher keine Ersatzadresse laden - das wäre
   *  ein Abruf übers Netz für ein Bild, das in Millisekunden da ist. */
  bereit: boolean;
  /** Adresse je Teil (`bild`, `option-0` …), nur für die entsperrten. */
  urls: Record<string, string>;
}

/** Öffnet die Bilder der gezeigten Frage mit den Schlüsseln aus dem Stand. */
export function useEntsperrt(
  vorrat: Vorratsspeicher,
  frage: number | null,
  schluessel: Record<string, string> | undefined,
): Entsperrt {
  const teile = Object.entries(schluessel ?? {}).filter(
    ([teil]) => frage !== null && vorrat.hat(frage, teil),
  );
  const fingerabdruck = `${frage}|${teile.map(([t, s]) => `${t}=${s}`).join(",")}`;
  const [ergebnis, setErgebnis] = useState<{
    fuer: string;
    urls: Record<string, string>;
  }>({
    fuer: "",
    urls: {},
  });

  useEffect(() => {
    if (frage === null || teile.length === 0) return;
    let vorbei = false;
    const erzeugt: string[] = [];
    void (async () => {
      const urls: Record<string, string> = {};
      for (const [teil, s] of teile) {
        const blob = await vorrat.entsperren(frage, teil, s);
        if (vorbei) return;
        if (blob) {
          urls[teil] = URL.createObjectURL(blob);
          erzeugt.push(urls[teil]);
        }
      }
      setErgebnis({ fuer: fingerabdruck, urls });
    })();
    return () => {
      vorbei = true;
      erzeugt.forEach((url) => URL.revokeObjectURL(url));
    };
    // `teile` folgt aus dem Fingerabdruck.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [vorrat, fingerabdruck]);

  if (teile.length === 0) return { bereit: true, urls: {} };
  if (ergebnis.fuer !== fingerabdruck) return { bereit: false, urls: {} };
  return { bereit: true, urls: ergebnis.urls };
}

/** Der Vorrat der Seite. Ohne Anbieter ein leerer: dann lädt alles wie bisher. */
export const VorratKontext = createContext<Vorratsspeicher>(new Vorratsspeicher());

export function useVorratKontext(): Vorratsspeicher {
  return useContext(VorratKontext);
}
