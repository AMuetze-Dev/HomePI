/**
 * Die Oberfläche auf dem Fernseher.
 *
 * Ein Fernseher meldet 1920 Pixel Breite wie ein Monitor, steht aber drei
 * Meter entfernt: Was am Schreibtisch lesbar ist, ist dort Kleingedrucktes.
 * Deshalb wird die ganze Oberfläche gezeichnet, als wäre das Bild 1280 breit -
 * alle Maße hängen an rem, also genügt die Grundschrift. Die Umbrüche in den
 * Media Queries rechnen mit der Schrift des Browsers und müssen mitwachsen,
 * sonst bekäme das vergrößerte Layout den Platz eines kleinen.
 */
const KENNUNG =
  /SMART-?TV|Tizen.*\bTV\b|Web0S|BRAVIA|HbbTV|GoogleTV|Android TV|\bAFT[A-Z]/i;

/** Auf diese Breite ist das Bild entworfen, das am Sofa noch lesbar ist. */
const ENTWURF = 1280;

export function istFernseher(kennung = globalThis.navigator?.userAgent ?? ""): boolean {
  return KENNUNG.test(kennung);
}

export function vergroesserung(breite: number): number {
  return Math.min(3, Math.max(1, breite / ENTWURF));
}

/** `(min-width: 48rem)` bei 1,5-facher Vergrößerung: `(min-width: 72rem)`. */
export function dehneBedingung(text: string, faktor: number): string {
  return text.replace(
    /([\d.]+)rem\b/g,
    (_, zahl: string) => `${Number((Number(zahl) * faktor).toFixed(3))}rem`,
  );
}

const urtext = new WeakMap<CSSMediaRule, string>();

function dehneRegeln(regeln: CSSRuleList, faktor: number): void {
  for (const regel of Array.from(regeln)) {
    if (!(regel instanceof CSSMediaRule)) continue;
    const text = urtext.get(regel) ?? regel.media.mediaText;
    urtext.set(regel, text);
    const neu = dehneBedingung(text, faktor);
    if (regel.media.mediaText !== neu) regel.media.mediaText = neu;
    dehneRegeln(regel.cssRules, faktor);
  }
}

/** Vor dem ersten Rendern aufrufen. Auf allem anderen geschieht nichts. */
export function richteFernseherEin(): void {
  if (!istFernseher()) return;
  const wurzel = document.documentElement;
  wurzel.setAttribute("data-geraet", "fernseher");

  const anpassen = () => {
    const faktor = vergroesserung(window.innerWidth);
    wurzel.style.fontSize = `${16 * faktor}px`;
    for (const blatt of Array.from(document.styleSheets)) {
      try {
        dehneRegeln(blatt.cssRules, faktor);
      } catch {
        // Ein fremdes Stylesheet gibt seine Regeln nicht her.
      }
    }
  };
  anpassen();
  window.addEventListener("resize", anpassen);
  // Jedes Artefakt bringt sein CSS erst mit, wenn man es öffnet.
  document.addEventListener(
    "load",
    (ereignis) => {
      if (ereignis.target instanceof HTMLLinkElement) anpassen();
    },
    true,
  );
}
