/**
 * `(width >= 48rem)` in der Schreibweise, die auch Chrome 63 liest.
 *
 * Gebraucht an zwei Stellen: beim Übersetzen des CSS (kompat/css.ts) und im
 * Browser, wenn eine Ansicht `matchMedia()` fragt.
 */
export function schreibeBedingung(text: string): string {
  // "kleiner als" gibt es dort nicht, nur "höchstens".
  const knapp = (mass: string) =>
    mass.replace(/^[\d.]+/, (z) => String(Number((Number(z) - 0.01).toFixed(2))));
  const hoechstens = (zeichen: string, mass: string) =>
    zeichen === "<" ? knapp(mass) : mass;
  return text
    .replace(
      /\(\s*([\d.]+\w+)\s*<=?\s*(width|height)\s*(<=?)\s*([\d.]+\w+)\s*\)/g,
      (_, ab: string, was: string, zeichen: string, bis: string) =>
        `(min-${was}: ${ab}) and (max-${was}: ${hoechstens(zeichen, bis)})`,
    )
    .replace(
      /\(\s*(width|height)\s*(>=?|<=?)\s*([\d.]+\w+)\s*\)/g,
      (_, was: string, zeichen: string, mass: string) =>
        zeichen.startsWith(">")
          ? `(min-${was}: ${mass})`
          : `(max-${was}: ${hoechstens(zeichen, mass)})`,
    );
}
