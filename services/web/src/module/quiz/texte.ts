import type { Frage, Fragetyp } from "./api";

/** Die Fragetypen so, wie sie in der Oberfläche heißen. */
export const TYPWORT: Record<Fragetyp, string> = {
  freitext: "Freitext",
  zahl: "Zahl",
  schaetzung: "Schätzfrage",
  auswahl: "Auswahl",
  buzzer: "Buzzer",
  bild: "Bildfrage",
  hotspot: "Bild antippen",
  sortieren: "Sortieren",
  zuordnen: "Zuordnen",
  bildauswahl: "Bildauswahl",
};

export function zahl(wert: number, einheit = ""): string {
  return `${String(wert).replace(".", ",")} ${einheit}`.trim();
}

/** Die Lösung einer Frage in einer Zeile - für die Leitung. */
export function loesungstext(frage: Frage): string {
  const d = frage.daten;
  switch (d.typ) {
    case "freitext":
      return d.loesungen.length ? d.loesungen.join(" / ") : "bewertest du von Hand";
    case "bild":
      return d.loesungen.length ? d.loesungen.join(" / ") : "bewertest du von Hand";
    case "zahl":
      return d.toleranz
        ? `${zahl(d.loesung, d.einheit)} (± ${zahl(d.toleranz)})`
        : zahl(d.loesung, d.einheit);
    case "schaetzung":
      return `${zahl(d.loesung, d.einheit)} - wer am nächsten liegt`;
    case "auswahl":
      return d.optionen
        .filter((o) => o.richtig)
        .map((o) => o.text)
        .join(", ");
    case "buzzer":
      return d.loesung || "bewertest du von Hand";
    case "hotspot":
      return `${d.ziele.length} ${d.ziele.length === 1 ? "Stelle" : "Stellen"} im Bild`;
    case "sortieren":
      return d.elemente.join(" → ");
    case "zuordnen":
      return d.paare.map((p) => `${p.links} → ${p.rechts}`).join(", ");
    case "bildauswahl":
      return d.optionen
        .map((o, i) => (o.richtig ? o.text || `Bild ${i + 1}` : null))
        .filter(Boolean)
        .join(", ");
  }
}

/**
 * "28.11." - im laufenden Jahr ohne Jahreszahl, sonst "28.11.2025". Für
 * "gespielt am" und "gelöscht am", wo der Tag zählt, nicht die Uhrzeit.
 */
export function kurzdatum(iso: string, jetzt: Date = new Date()): string {
  const datum = new Date(iso);
  if (Number.isNaN(datum.getTime())) return "";
  const tag = `${String(datum.getDate()).padStart(2, "0")}.${String(datum.getMonth() + 1).padStart(2, "0")}.`;
  return datum.getFullYear() === jetzt.getFullYear()
    ? tag
    : `${tag}${datum.getFullYear()}`;
}
