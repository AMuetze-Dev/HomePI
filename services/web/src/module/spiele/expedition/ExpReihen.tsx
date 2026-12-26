import type { ExpSicht } from "../api";
import { Farbkarte } from "../farbkarten/Farbkarte";
import { FARBNAME } from "../farbkarten/farbkarten";
import stil from "../farbkarten/Farbkarten.module.css";
import { anzahl } from "../karten/karten";
import { FARBEN } from "./expedition";

/** Die fünf Expeditionen eines Spielers, je Farbe eine Spalte. */
export function Expeditionen({
  reihen,
  name,
  groesse = "sm",
}: {
  reihen: Record<string, string[]> | undefined;
  name: string;
  groesse?: "sm" | "md";
}) {
  return (
    <div className={stil.spalten} role="group" aria-label={name}>
      {FARBEN.map((f) => {
        const karten = reihen?.[f] ?? [];
        return (
          <div
            key={f}
            className={`${stil.spalte} ${stil.facher}`}
            role="list"
            aria-label={`${FARBNAME[f]}: ${karten.length === 0 ? "leer" : anzahl(karten.length)}`}
          >
            {karten.length === 0 ? (
              <Farbkarte
                karte={null}
                farbe={f}
                wert=""
                groesse={groesse}
                name={`${FARBNAME[f]} leer`}
              />
            ) : (
              karten.map((k) => (
                <span key={k} role="listitem">
                  <Farbkarte karte={k} groesse={groesse} />
                </span>
              ))
            )}
          </div>
        );
      })}
    </div>
  );
}

/** Stapel und die fünf Ablagen in der Mitte. */
export function ExpMitte({ sicht }: { sicht: ExpSicht }) {
  return (
    <div className={stil.mitte}>
      <Farbkarte karte={null} name={`Stapel: ${sicht.stapel} Karten`} />
      {FARBEN.map((f) => {
        const oben = sicht.ablagen[f]?.at(-1);
        return oben ? (
          <Farbkarte
            key={f}
            karte={oben}
            name={`Ablage ${FARBNAME[f]}: ${FARBNAME[f]} ${oben.split("-")[1]}`}
          />
        ) : (
          <Farbkarte
            key={f}
            karte={null}
            farbe={f}
            wert=""
            name={`Ablage ${FARBNAME[f]}: leer`}
          />
        );
      })}
    </div>
  );
}
