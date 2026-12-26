import type { CSSProperties } from "react";

import type { KreuzSicht } from "../api";
import { Feldbrett } from "../Feldbrett";
import { nummern, wortZellen } from "./kreuz";
import eigen from "./Kreuz.module.css";

/**
 * Das Gitter: schwarze Felder, Nummern in der Ecke, Buchstaben in der Farbe
 * dessen, der sie geschrieben hat. Am Ende steht die Lösung darin.
 */
export function Kreuzgitter({
  sicht,
  sitz,
  namen,
  wort = null,
  cursor = null,
  gesperrt = false,
  onTipp,
}: {
  sicht: KreuzSicht;
  sitz: number | null;
  namen: string[];
  /** Das gewählte Wort - seine Felder sind hervorgehoben. */
  wort?: number | null;
  /** Das Feld, in das der nächste Buchstabe kommt. */
  cursor?: number | null;
  gesperrt?: boolean;
  onTipp?: (feld: number) => void;
}) {
  const nummer = nummern(sicht);
  const gewaehltes = wort === null ? undefined : sicht.woerter[wort];
  const markiert = new Set(gewaehltes ? wortZellen(gewaehltes, sicht.breite) : []);
  const frei = new Set(
    gesperrt ? [] : sicht.felder.flatMap((f, i) => (f === null ? [] : [i])),
  );
  // Nie höher als der Bildschirm: die Breite folgt dem Seitenverhältnis.
  const verhaeltnis = { "--verhaeltnis": sicht.breite / sicht.hoehe } as CSSProperties;
  return (
    <div className={eigen.rahmen} style={verhaeltnis}>
      <Feldbrett
        name="Kreuzworträtsel"
        breite={sicht.breite}
        hoehe={sicht.hoehe}
        feldname={(x, y) => `Zeile ${y + 1}, Spalte ${x + 1}`}
        brettKlasse={eigen.brett}
        feldKlasse={eigen.feld}
        onTipp={onTipp}
        frei={frei}
        feld={(i) => {
          const f = sicht.felder[i];
          if (f === null || f === undefined)
            return { zustand: "schwarz", daten: { schwarz: true } };
          const loesung = sicht.loesung?.[i] ?? null;
          const zeigen = f || loesung || "";
          const von = sicht.von[i] ?? 0;
          const n = nummer.get(i);
          const wer = von === sitz ? "dir" : (namen[von - 1] ?? "");
          const teile = [];
          if (n !== undefined) teile.push(`Nummer ${n}`);
          teile.push(zeigen ? (f && von ? `${f} von ${wer}` : zeigen) : "leer");
          if (loesung && f && f !== loesung) teile.push(`richtig: ${loesung}`);
          return {
            zustand: teile.join(", "),
            daten: {
              von: f ? von : undefined,
              loesung: !f && Boolean(loesung),
              falsch: Boolean(loesung && f && f !== loesung),
              wort: markiert.has(i),
              cursor: i === cursor,
            },
            inhalt: (
              <>
                {n !== undefined && (
                  <span className={eigen.nummer} aria-hidden="true">
                    {n}
                  </span>
                )}
                <span aria-hidden="true">
                  {loesung && f !== loesung ? loesung : zeigen}
                </span>
              </>
            ),
          };
        }}
      />
    </div>
  );
}
