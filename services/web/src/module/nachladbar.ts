import { lazy, useEffect } from "react";
import type { ComponentType, LazyExoticComponent } from "react";

/*
 * Ohne Vorladen lief das Öffnen eines Moduls als Kette: erst das Hauptbündel,
 * dann „wer ist angemeldet?", dann die Liste der Artefakte - und erst danach
 * fragte React nach der Oberfläche des Moduls. Im Mobilnetz kostet jedes
 * Glied eine Rundreise; der Spieler, der den Quiz-Link öffnet, wartete auf
 * drei, bevor sein Teil überhaupt losging.
 *
 * Vorgeladen wird deshalb an zwei Stellen: beim Start für die Adresse, die
 * gerade aufgerufen wurde, und bei der ersten Absicht - Zeiger, Fokus,
 * Finger - für einen Link, der gleich angeklickt wird.
 */

export type Nachladbar<P> = LazyExoticComponent<ComponentType<P>> & {
  /** Holt das Stück, ohne es zu zeigen. Scheitert nie laut. */
  vorladen: () => Promise<void>;
};

export function nachladbar<P extends object>(
  laden: () => Promise<ComponentType<P>>,
): Nachladbar<P> {
  let unterwegs: Promise<ComponentType<P>> | undefined;

  // Ein gescheitertes Vorladen darf nichts festschreiben: Das Netz kann
  // beim Zeigen wieder da sein, und dann soll es noch einmal versucht werden.
  const einmal = () =>
    (unterwegs ??= laden().catch((fehler: unknown) => {
      unterwegs = undefined;
      throw fehler;
    }));

  const Teil = lazy(() => einmal().then((Komponente) => ({ default: Komponente })));
  return Object.assign(Teil, {
    vorladen: () =>
      einmal().then(
        () => undefined,
        () => undefined,
      ),
  });
}

const MODULPFAD = /^\/modul\/([^/]+)/;

/** Die Kennung des Moduls, das eine Adresse öffnet. */
export function modulAusPfad(pfad: string): string | undefined {
  return MODULPFAD.exec(pfad)?.[1];
}

/**
 * Lädt die Oberfläche hinter einem Modullink vor, sobald sich abzeichnet,
 * dass er benutzt wird.
 *
 * Am Rechner liegen zwischen Zeiger-über-dem-Link und Klick meist ein paar
 * hundert Millisekunden, am Telefon zwischen Berühren und Loslassen rund
 * hundert. Eine einzige Stelle für alle Links, statt jeder Kachel und jedem
 * Navigationseintrag einen eigenen Griff zu geben.
 */
export function useVorladenBeiAbsicht(vorladen: (id: string) => void) {
  useEffect(() => {
    const absicht = (ereignis: Event) => {
      if (!(ereignis.target instanceof Element)) return;
      const link = ereignis.target.closest("a[href]");
      if (!(link instanceof HTMLAnchorElement)) return;
      if (link.origin !== window.location.origin) return;
      const id = modulAusPfad(link.pathname);
      if (id) vorladen(id);
    };

    const arten = ["pointerover", "focusin", "touchstart"] as const;
    for (const art of arten) {
      document.addEventListener(art, absicht, { passive: true, capture: true });
    }
    return () => {
      for (const art of arten) {
        document.removeEventListener(art, absicht, { capture: true });
      }
    };
  }, [vorladen]);
}
