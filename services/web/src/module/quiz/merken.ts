/**
 * Die Runde, in der dieses Gerät gerade mitspielt.
 *
 * Der Code steht nur in der Adresse. Ein Tipp auf „Mitspielen“ in der
 * Kopfleiste oder ein neu geöffneter Browser wirft ihn weg, und wer den Code
 * nicht abgeschrieben hat, steht vor der Tür. Gemerkt wird nur der Code -
 * wer man ist, weiß weiterhin das Cookie.
 */
const SCHLUESSEL = "homepi-quiz-runde";
const GILT = 12 * 60 * 60 * 1000;

export function merkeRunde(code: string, jetzt = Date.now()): void {
  try {
    window.localStorage.setItem(SCHLUESSEL, JSON.stringify({ code, seit: jetzt }));
  } catch {
    // Ohne Speicher muss der Code eben noch einmal eingetippt werden.
  }
}

export function vergissRunde(code: string): void {
  try {
    if (gemerkteRunde() === code) window.localStorage.removeItem(SCHLUESSEL);
  } catch {
    // siehe oben
  }
}

export function gemerkteRunde(jetzt = Date.now()): string | null {
  try {
    const roh: unknown = JSON.parse(window.localStorage.getItem(SCHLUESSEL) ?? "null");
    if (typeof roh !== "object" || roh === null) return null;
    const { code, seit } = roh as { code?: unknown; seit?: unknown };
    if (typeof code !== "string" || typeof seit !== "number") return null;
    return jetzt - seit < GILT ? code : null;
  } catch {
    return null;
  }
}
