/**
 * Wie lange eine Anfrage auf den Pi warten darf.
 *
 * Ohne Frist wartet der Browser bei einer hängenden Verbindung minutenlang -
 * im Mobilnetz, beim Wechsel der Funkzelle, im Keller. Die Seite zeigt so
 * lange ihren Platzhalter und sagt nichts. Mit Frist bekommt der Benutzer
 * nach überschaubarer Zeit einen Satz und kann es noch einmal versuchen.
 *
 * Lesen und Schreiben bekommen verschiedene Fristen und verschiedene Sätze:
 * Eine Leseanfrage zu wiederholen schadet nie. Bei einer schreibenden kann
 * der Pi längst gespeichert haben, nur die Antwort kam nicht durch - wer
 * dann blind noch einmal drückt, legt etwas doppelt an. Deshalb wartet sie
 * länger und sagt ehrlich, dass unklar ist, was geschah.
 *
 * Downloads großer Dateien (PDFs) bekommen keine Frist: Sie dürfen im
 * schlechten Netz lange dauern und sind trotzdem auf dem Weg.
 */

export const LESEFRIST_MS = 20_000;
export const SCHREIBFRIST_MS = 60_000;

export const KEINE_ANTWORT =
  "Der Pi antwortet nicht. Bitte gleich noch einmal versuchen.";
export const KEINE_ANTWORT_SCHREIBEN =
  "Keine Antwort vom Pi - ob es gespeichert ist, ist unklar. Bitte neu laden und nachsehen.";

export class KeineAntwort extends Error {
  override name = "KeineAntwort";
}

/**
 * Führt `arbeit` mit einem Signal aus, das spätestens nach `ms` abbricht.
 *
 * Bricht der Aufrufer selbst ab (`aussen`), bleibt es ein gewöhnlicher
 * Abbruch - den ignorieren die Ansichten, wie bisher. Nur das Ablaufen der
 * Frist wird zu `KeineAntwort` mit einem Satz für Menschen.
 */
export async function mitFrist<T>(
  ms: number,
  nachricht: string,
  aussen: AbortSignal | null | undefined,
  arbeit: (signal: AbortSignal) => Promise<T>,
): Promise<T> {
  // Schon abgebrochen: gar nicht erst anfangen. `throwIfAborted` wirft
  // den Grund des Aufrufers - wie fetch es auch täte.
  aussen?.throwIfAborted();

  const innen = new AbortController();
  let abgelaufen = false;
  const weiter = () => innen.abort(aussen?.reason);
  aussen?.addEventListener("abort", weiter, { once: true });

  const uhr = setTimeout(() => {
    abgelaufen = true;
    innen.abort();
  }, ms);

  try {
    return await arbeit(innen.signal);
  } catch (fehler) {
    if (abgelaufen) throw new KeineAntwort(nachricht);
    throw fehler;
  } finally {
    clearTimeout(uhr);
    aussen?.removeEventListener("abort", weiter);
  }
}

/** Lesen oder Schreiben - nach der Methode einer Anfrage. */
export function fristFuer(methode: string | undefined): {
  ms: number;
  nachricht: string;
} {
  const lesend = methode === undefined || /^(GET|HEAD)$/i.test(methode);
  return lesend
    ? { ms: LESEFRIST_MS, nachricht: KEINE_ANTWORT }
    : { ms: SCHREIBFRIST_MS, nachricht: KEINE_ANTWORT_SCHREIBEN };
}
