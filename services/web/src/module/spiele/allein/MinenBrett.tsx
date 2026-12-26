import type { MinenSicht } from "../api";
import { Feldbrett, type Feld } from "../Feldbrett";
import stil from "./Allein.module.css";

const feldname = (x: number, y: number) => `Zeile ${y + 1}, Spalte ${x + 1}`;

function beschreibe(wert: string): Feld {
  switch (wert) {
    case "":
      return { zustand: "verdeckt", daten: { art: "zu" } };
    case "F":
      return { zustand: "Fahne", inhalt: "⚑", daten: { art: "fahne" } };
    case "*":
      return { zustand: "Mine", inhalt: "✱", daten: { art: "mine" } };
    case "X":
      return { zustand: "Mine - getroffen", inhalt: "✱", daten: { art: "getroffen" } };
    case "0":
      return { zustand: "leer", daten: { art: "offen" } };
    default:
      return {
        zustand: wert === "1" ? "1 Mine daneben" : `${wert} Minen daneben`,
        inhalt: wert,
        daten: { art: "offen", zahl: wert },
      };
  }
}

export function MinenBrett({
  sicht,
  frei,
  onTipp,
  onZweitTipp,
}: {
  sicht: MinenSicht;
  frei?: ReadonlySet<number>;
  onTipp?: (feld: number) => void;
  onZweitTipp?: (feld: number) => void;
}) {
  return (
    <Feldbrett
      name="Minenfeld"
      breite={sicht.seite}
      hoehe={sicht.seite}
      feldname={feldname}
      brettKlasse={stil.brett}
      feldKlasse={stil.feld}
      frei={frei}
      onTipp={onTipp}
      onZweitTipp={onZweitTipp}
      feld={(i) => beschreibe(sicht.felder[i] ?? "")}
    />
  );
}
