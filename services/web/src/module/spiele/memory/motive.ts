/**
 * Die Bilder der Memory-Karten, in der Reihenfolge der Nummern vom Server.
 *
 * Bunte Tiere, Obst und Spielzeug - zu erkennen, ohne lesen zu können, und
 * jedes in einer anderen Grundfarbe, damit zwei Karten nicht nur am Umriss
 * unterschieden werden müssen. Der Name ist für den Vorleser.
 */
export const MOTIVE: readonly { zeichen: string; name: string }[] = [
  { zeichen: "🐶", name: "Hund" },
  { zeichen: "🐱", name: "Katze" },
  { zeichen: "🐰", name: "Hase" },
  { zeichen: "🐻", name: "Bär" },
  { zeichen: "🦊", name: "Fuchs" },
  { zeichen: "🐸", name: "Frosch" },
  { zeichen: "🐷", name: "Schwein" },
  { zeichen: "🐮", name: "Kuh" },
  { zeichen: "🦁", name: "Löwe" },
  { zeichen: "🐵", name: "Affe" },
  { zeichen: "🐧", name: "Pinguin" },
  { zeichen: "🐢", name: "Schildkröte" },
  { zeichen: "🦋", name: "Schmetterling" },
  { zeichen: "🐞", name: "Marienkäfer" },
  { zeichen: "🐳", name: "Wal" },
  { zeichen: "🦄", name: "Einhorn" },
  { zeichen: "🍎", name: "Apfel" },
  { zeichen: "🍌", name: "Banane" },
  { zeichen: "🍓", name: "Erdbeere" },
  { zeichen: "🍉", name: "Melone" },
  { zeichen: "🌻", name: "Sonnenblume" },
  { zeichen: "🚗", name: "Auto" },
  { zeichen: "🚂", name: "Zug" },
  { zeichen: "🎈", name: "Luftballon" },
];

export function motiv(nummer: number) {
  return MOTIVE[nummer] ?? { zeichen: "?", name: `Bild ${nummer + 1}` };
}
