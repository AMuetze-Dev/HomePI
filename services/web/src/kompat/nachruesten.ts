/**
 * Browserfunktionen, die core-js nicht abdeckt, weil sie nicht zur Sprache
 * gehören. Jede nur so weit, wie diese Oberfläche sie benutzt.
 */
import { schreibeBedingung } from "./bedingung";

type Horcher = (ereignis: Event) => void;

/* ----------------------------------------------------------- AbortController */

class Abbruchsignal {
  aborted = false;
  reason: unknown = undefined;
  onabort: Horcher | null = null;
  private horcher = new Set<Horcher>();

  addEventListener(_art: string, h: Horcher): void {
    this.horcher.add(h);
  }
  removeEventListener(_art: string, h: Horcher): void {
    this.horcher.delete(h);
  }
  throwIfAborted(): void {
    if (this.aborted) throw this.reason;
  }
  brichAb(grund: unknown): void {
    if (this.aborted) return;
    this.aborted = true;
    this.reason = grund ?? new DOMException("Abgebrochen", "AbortError");
    const ereignis = new Event("abort");
    this.onabort?.(ereignis);
    this.horcher.forEach((h) => h(ereignis));
    this.horcher.clear();
  }
}

class Abbrecher {
  signal = new Abbruchsignal();
  abort(grund?: unknown): void {
    this.signal.brichAb(grund);
  }
}

if (typeof window.AbortController !== "function") {
  const fenster = window as unknown as Record<string, unknown>;
  fenster.AbortController = Abbrecher;
  fenster.AbortSignal = Abbruchsignal;

  // Abbrechen kann dieser Browser eine Anfrage nicht. Es genügt, dass die
  // Antwort niemanden mehr erreicht.
  const hole = window.fetch.bind(window);
  window.fetch = (ziel, init) => {
    const { signal, ...rest } = init ?? {};
    if (!signal) return hole(ziel, rest);
    return new Promise((fertig, gescheitert) => {
      const abbruch = () => {
        gescheitert(signal.reason as Error);
      };
      if (signal.aborted) {
        abbruch();
        return;
      }
      signal.addEventListener("abort", abbruch);
      hole(ziel, rest)
        .then(fertig, gescheitert)
        .finally(() => {
          signal.removeEventListener("abort", abbruch);
        });
    });
  };
}

/* ------------------------------------------------------------ ResizeObserver */

if (typeof window.ResizeObserver !== "function") {
  /** Misst nach, sobald sich am Dokument oder am Fenster etwas ändert. */
  class Groessenwaechter {
    private ziele = new Map<Element, string>();
    private waechter: MutationObserver;
    private geplant = false;

    constructor(private melde: (eintraege: unknown[], selbst: unknown) => void) {
      this.waechter = new MutationObserver(this.plane);
    }
    private plane = () => {
      if (this.geplant) return;
      this.geplant = true;
      requestAnimationFrame(this.miss);
    };
    private miss = () => {
      this.geplant = false;
      const neu: unknown[] = [];
      this.ziele.forEach((alt, ziel) => {
        const contentRect = ziel.getBoundingClientRect();
        const mass = `${contentRect.width}x${contentRect.height}`;
        if (mass === alt) return;
        this.ziele.set(ziel, mass);
        neu.push({ target: ziel, contentRect });
      });
      if (neu.length > 0) this.melde(neu, this);
    };
    observe(ziel: Element): void {
      if (this.ziele.size === 0) {
        window.addEventListener("resize", this.plane);
        this.waechter.observe(document.body, { childList: true, subtree: true });
      }
      this.ziele.set(ziel, "");
      this.plane();
    }
    unobserve(ziel: Element): void {
      this.ziele.delete(ziel);
      if (this.ziele.size === 0) this.disconnect();
    }
    disconnect(): void {
      this.ziele.clear();
      this.waechter.disconnect();
      window.removeEventListener("resize", this.plane);
    }
  }
  (window as unknown as Record<string, unknown>).ResizeObserver = Groessenwaechter;
}

/* ---------------------------------------------------------------- matchMedia */

const frage = window.matchMedia.bind(window);
window.matchMedia = (bedingung) => frage(schreibeBedingung(bedingung));

/* ------------------------------------------------------------------- Vollbild */

// Bis Chrome 70 trägt das Vollbild den Vorsatz - am Fernseher will die
// Anzeigetafel genau das.
const wurzel = Element.prototype as unknown as Record<string, unknown>;
const dokument = document as unknown as Record<string, unknown>;
if (!wurzel.requestFullscreen && wurzel.webkitRequestFullscreen) {
  wurzel.requestFullscreen = wurzel.webkitRequestFullscreen;
  dokument.exitFullscreen = dokument.webkitExitFullscreen;
  Object.defineProperty(document, "fullscreenElement", {
    get: () => dokument.webkitFullscreenElement ?? null,
  });
  document.addEventListener("webkitfullscreenchange", () => {
    document.dispatchEvent(new Event("fullscreenchange"));
  });
}
