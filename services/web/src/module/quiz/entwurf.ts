import type { AntwortEingabe, OeffentlicheFrage } from "./api";

/**
 * Was ein Spieler gerade eintippt, je Fragetyp.
 *
 * Bewusst ein Entwurf neben dem gespeicherten Stand: Das Handy fragt jede
 * anderthalb Sekunden nach, und ein Abruf darf nicht mitten ins Tippen
 * hinein überschreiben, was noch nicht abgeschickt ist.
 */
export interface Entwurf {
  text: string;
  zahl: string;
  auswahl: number[];
  x: number | null;
  y: number | null;
  reihenfolge: string[];
  /** Zuordnen: Zeile links (als Text) -> Kennung rechts. */
  zuordnung: Record<string, string>;
}

/**
 * Eine Zahl so, wie sie jemand hinschreibt: "3,5", "1.800", "1 800",
 * "24 Türchen". `Number` allein machte aus 1.800 eine 1,8 - und aus einer
 * richtigen Antwort eine falsche, ohne dass es jemand merkt.
 */
export function leseZahl(text: string): number | null {
  if (/^\d+e\d+$/i.test(text.trim())) return Number(text);
  const treffer = /^([+-]?\d[\d.,\s]*)(?:[^\d]*)$/.exec(text.trim());
  if (!treffer) return null;
  let roh = treffer[1]!.replace(/\s/g, "").replace(/[.,]+$/, "");
  if (/^[+-]?[1-9]\d{0,2}(\.\d{3})+(,\d+)?$/.test(roh)) roh = roh.replace(/\./g, "");
  const zahl = Number(roh.replace(",", "."));
  return Number.isFinite(zahl) ? zahl : null;
}

export function leererEntwurf(frage: OeffentlicheFrage): Entwurf {
  const mitte =
    frage.minimum !== null && frage.maximum !== null
      ? String((frage.minimum + frage.maximum) / 2)
      : "";
  return {
    text: "",
    zahl: frage.typ === "schaetzung" ? mitte : "",
    auswahl: [],
    x: null,
    y: null,
    reihenfolge: frage.elemente.map((e) => e.kennung),
    zuordnung: {},
  };
}

/** Aus einer schon abgegebenen Antwort - nach einem Neuladen der Seite. */
export function entwurfAus(
  frage: OeffentlicheFrage,
  wert: Record<string, unknown>,
): Entwurf {
  const leer = leererEntwurf(frage);
  return {
    text: typeof wert.text === "string" ? wert.text : leer.text,
    zahl:
      typeof wert.zahl !== "number"
        ? leer.zahl
        : frage.typ === "zahl"
          ? String(wert.zahl).replace(".", ",")
          : String(wert.zahl),
    auswahl: Array.isArray(wert.auswahl) ? (wert.auswahl as number[]) : leer.auswahl,
    x: typeof wert.x === "number" ? wert.x : null,
    y: typeof wert.y === "number" ? wert.y : null,
    reihenfolge: Array.isArray(wert.reihenfolge)
      ? (wert.reihenfolge as string[])
      : leer.reihenfolge,
    zuordnung:
      typeof wert.zuordnung === "object" && wert.zuordnung !== null
        ? (wert.zuordnung as Record<string, string>)
        : leer.zuordnung,
  };
}

/** Der Entwurf als Anfrage - nur das Feld, das für den Typ zählt. */
export function alsEingabe(frage: OeffentlicheFrage, entwurf: Entwurf): AntwortEingabe {
  switch (frage.typ) {
    case "zahl":
      return { zahl: leseZahl(entwurf.zahl) ?? NaN, eingeloggt: true };
    case "schaetzung":
      return { zahl: Number(entwurf.zahl.replace(",", ".")), eingeloggt: true };
    case "auswahl":
    case "bildauswahl":
      return { auswahl: entwurf.auswahl, eingeloggt: true };
    case "zuordnen":
      return { zuordnung: entwurf.zuordnung, eingeloggt: true };
    case "hotspot":
      return entwurf.x === null || entwurf.y === null
        ? { eingeloggt: true }
        : { x: entwurf.x, y: entwurf.y, eingeloggt: true };
    case "sortieren":
      return { reihenfolge: entwurf.reihenfolge, eingeloggt: true };
    default:
      return { text: entwurf.text, eingeloggt: true };
  }
}

/** Ob sich der Entwurf abschicken lässt - sonst bleibt der Knopf grau. */
export function vollstaendig(frage: OeffentlicheFrage, entwurf: Entwurf): boolean {
  switch (frage.typ) {
    case "zahl":
      return leseZahl(entwurf.zahl) !== null;
    case "schaetzung":
      return (
        entwurf.zahl !== "" && Number.isFinite(Number(entwurf.zahl.replace(",", ".")))
      );
    case "auswahl":
    case "bildauswahl":
      return entwurf.auswahl.length > 0;
    case "zuordnen":
      return frage.links.every((_, i) => Boolean(entwurf.zuordnung[String(i)]));
    case "hotspot":
      return entwurf.x !== null && entwurf.y !== null;
    case "sortieren":
      return entwurf.reihenfolge.length > 0;
    default:
      return entwurf.text.trim() !== "";
  }
}

/**
 * Ob sich der Entwurf schon merken lässt, ohne dass jemand auf „Abgeben“
 * tippt. Anders als beim Abgeben darf eine Zuordnung noch Lücken haben.
 */
export function merkbar(frage: OeffentlicheFrage, entwurf: Entwurf): boolean {
  if (frage.typ === "zuordnen") return Object.keys(entwurf.zuordnung).length > 0;
  return vollstaendig(frage, entwurf);
}
