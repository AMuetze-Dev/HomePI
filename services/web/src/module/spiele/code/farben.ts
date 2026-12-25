/** Die sechs Farben, jede mit Namen und Ziffer - Farbe allein reicht nicht. */
export const FARBEN = ["Blau", "Orange", "Grün", "Gelb", "Rosa", "Weiß"];

export function farbname(farbe: number): string {
  return FARBEN[farbe] ?? `Farbe ${farbe + 1}`;
}

export function bewertungSatz(schwarz: number, weiss: number): string {
  return `${schwarz} richtig, ${weiss} an anderer Stelle`;
}
