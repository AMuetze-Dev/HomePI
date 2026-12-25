import type { SchiffeSicht } from "../api";
import { Raster } from "../Raster";
import { Dran } from "../Teile";
import { zellen } from "./felder";
import { Flottenstand } from "./SchiffeSpieler";
import stil from "./Schiffe.module.css";

/**
 * Das Schlachtfeld für den Fernseher: beide Felder nebeneinander, mit allem,
 * was beide wissen dürfen - Schüsse, Treffer, versenkte Schiffe. Den Rest
 * hat der Server gar nicht erst geschickt.
 */
export function SchiffeTafel({ sicht, namen }: { sicht: SchiffeSicht; namen: string[] }) {
  return (
    <div className={stil.tafel}>
      <Dran
        dran={sicht.phase === "gefecht" ? sicht.dran : null}
        sitz={null}
        namen={namen}
      />
      <div className={stil.spalten}>
        {sicht.felder.map((feld, i) => {
          const name = namen[i] ?? `Spieler ${i + 1}`;
          return (
            <section key={i} aria-label={name} className={stil.tafelfeld}>
              <p className={stil.kopf}>
                <span
                  className={i === 0 ? stil.marke1 : stil.marke2}
                  aria-hidden="true"
                />
                {name}
              </p>
              {sicht.phase === "aufstellen" && (
                <p className={stil.leise}>
                  {sicht.bereit[i] ? `${name} ist bereit` : `${name} stellt auf …`}
                </p>
              )}
              <Raster
                name={`Feld von ${name}`}
                breite={sicht.groesse}
                hoehe={sicht.groesse}
                feldKlasse={stil.feld}
                zelle={zellen(feld, sicht.letzter_schuss, i + 1)}
              />
              {sicht.phase !== "aufstellen" && (
                <Flottenstand flotte={sicht.flotten[i] ?? []} name={name} />
              )}
            </section>
          );
        })}
      </div>
    </div>
  );
}
