import type { SudokuSicht } from "../api";
import { Feldbrett } from "../Feldbrett";
import eigen from "./Sudoku.module.css";

const ZAHLEN = [1, 2, 3, 4, 5, 6, 7, 8, 9];

const feldname = (x: number, y: number) => `Zeile ${y + 1}, Spalte ${x + 1}`;

/** Wer eine Zahl eingetragen hat - aus Sicht dieses Geräts. */
function wer(von: number, sitz: number | null, namen: string[]): string {
  if (von === sitz) return "dir";
  return namen[von - 1] ?? `Spieler ${von}`;
}

/**
 * Das Gitter: Vorgaben fett, Eingetragenes in der Farbe dessen, der es
 * geschrieben hat, Notizen klein. Doppelte Zahlen sind sofort zu sehen -
 * das verrät nichts über die Lösung.
 */
export function Sudokubrett({
  sicht,
  sitz,
  namen,
  gewaehlt = null,
  gesperrt = false,
  onWahl,
}: {
  sicht: SudokuSicht;
  sitz: number | null;
  namen: string[];
  gewaehlt?: number | null;
  gesperrt?: boolean;
  onWahl?: (feld: number) => void;
}) {
  const doppelt = new Set(sicht.konflikte);
  const falsch = new Set(sicht.markiert);
  const wert = (i: number) => sicht.vorgabe[i] || sicht.eintraege[i] || 0;
  const gleich = gewaehlt === null ? 0 : wert(gewaehlt);
  const frei = new Set(
    gesperrt || sicht.loesung ? [] : sicht.vorgabe.flatMap((v, i) => (v ? [] : [i])),
  );

  // Der Rahmen nimmt die Größe an, die die Tafel ihm gibt - das Brett füllt ihn.
  return (
    <div>
      <Feldbrett
        name="Sudoku"
        breite={9}
        hoehe={9}
        feldname={feldname}
        brettKlasse={eigen.brett}
        feldKlasse={eigen.feld}
        onTipp={onWahl}
        frei={frei}
        feld={(i) => {
          const x = i % 9;
          const y = Math.floor(i / 9);
          const vorgabe = sicht.vorgabe[i] ?? 0;
          const eintrag = sicht.eintraege[i] ?? 0;
          const von = sicht.von[i] ?? 0;
          const loesung = sicht.loesung?.[i] ?? 0;
          const notizen = sicht.notizen[i] ?? [];
          let zustand: string;
          let art: string;
          let inhalt;
          if (vorgabe) {
            zustand = `${vorgabe}, Vorgabe`;
            art = "vorgabe";
            inhalt = vorgabe;
          } else if (eintrag) {
            zustand = `${eintrag} von ${wer(von, sitz, namen)}`;
            art = "eintrag";
            inhalt = eintrag;
          } else if (loesung) {
            zustand = `${loesung}, Lösung`;
            art = "loesung";
            inhalt = loesung;
          } else {
            zustand = notizen.length ? `leer, Notizen ${notizen.join(" ")}` : "leer";
            art = "leer";
            inhalt = notizen.length ? (
              <span className={eigen.notizen} aria-hidden="true">
                {ZAHLEN.map((n) => (
                  <span key={n}>{notizen.includes(n) ? n : ""}</span>
                ))}
              </span>
            ) : null;
          }
          if (doppelt.has(i)) zustand += ", doppelt";
          if (falsch.has(i)) zustand += ", falsch";
          return {
            zustand,
            inhalt,
            waehlbar: Boolean(onWahl) && !vorgabe,
            gewaehlt: gewaehlt === i,
            daten: {
              art,
              von: art === "eintrag" ? von : undefined,
              doppelt: doppelt.has(i),
              falsch: falsch.has(i),
              gleich: gleich !== 0 && wert(i) === gleich,
              rechts: x % 3 === 2 && x < 8,
              unten: y % 3 === 2 && y < 8,
            },
          };
        }}
      />
    </div>
  );
}
