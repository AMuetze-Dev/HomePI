/**
 * Karten, die nach Farbe und Wert heißen: „rot-7", „bunt-plus4-1",
 * „gruen-w2". Der Server schickt sie so; hier steht nur, wie sie heißen.
 */

export const FARBNAME: Record<string, string> = {
  rot: "Rot",
  gelb: "Gelb",
  gruen: "Grün",
  blau: "Blau",
  weiss: "Weiß",
  orange: "Orange",
  lila: "Lila",
  bunt: "Bunt",
  rakete: "Rakete",
};

/**
 * Jede Farbe hat ein eigenes Zeichen - wer Rot und Grün nicht trennt, liest
 * die Form.
 */
export const FARBZEICHEN: Record<string, string> = {
  rot: "●",
  gelb: "▲",
  gruen: "■",
  blau: "◆",
  weiss: "○",
  orange: "★",
  lila: "✚",
  bunt: "✱",
  rakete: "➚",
};

export function farbeVon(karte: string): string {
  return karte.split("-")[0] ?? "";
}

/** Der Wert ohne die laufende Nummer am Ende: „bunt-plus4-1" → „plus4". */
export function wertVon(karte: string): string {
  const teile = karte.split("-");
  return teile[1] ?? "";
}

const WERTNAME: Record<string, string> = {
  aus: "Aussetzen",
  plus2: "Zwei ziehen",
  plus4: "Vier ziehen",
  wunsch: "Farbwunsch",
};

const WERTBILD: Record<string, string> = {
  aus: "⊘",
  plus2: "+2",
  plus4: "+4",
  wunsch: "✱",
};

/** Was groß auf der Karte steht. */
export function wertBild(wert: string): string {
  if (WERTBILD[wert]) return WERTBILD[wert];
  if (/^w\d$/.test(wert)) return "W";
  return wert;
}

/** Vorgelesen: „Rot 7", „Bunt Vier ziehen", „Grün Wette". */
export function kartenname(karte: string): string {
  const farbe = FARBNAME[farbeVon(karte)] ?? farbeVon(karte);
  const wert = wertVon(karte);
  if (WERTNAME[wert])
    return farbeVon(karte) === "bunt" ? WERTNAME[wert] : `${farbe} ${WERTNAME[wert]}`;
  if (/^w\d$/.test(wert)) return `${farbe} Wette`;
  return `${farbe} ${wert}`;
}
