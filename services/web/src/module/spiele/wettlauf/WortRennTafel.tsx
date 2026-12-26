import type { WortRennSicht } from "../api";
import brett from "../Brettspiel.module.css";
import type { TafelProps } from "../katalog";
import { Wortraster } from "../wort/Raster";
import { Gegnerstand } from "./Gegnerstand";
import stil from "./Wettlauf.module.css";

/** Während des Rennens nur der Stand; am Ende beide Raster und das Wort. */
export function WortRennTafel({ sicht, namen }: TafelProps<WortRennSicht>) {
  return (
    <div className={stil.tafel}>
      {sicht.tageswort && <p className={brett.auftrag}>Das Tageswort</p>}
      <Gegnerstand sicht={sicht} namen={namen} sitz={null} />
      {sicht.wort !== null && (
        <>
          <p className={brett.auftrag}>Das Wort war {sicht.wort}.</p>
          <div className={stil.spalten}>
            {[1, 2].map((p) => (
              <Wortraster
                key={p}
                versuche={sicht.versuche[p - 1] ?? []}
                grenze={(sicht.versuche[p - 1] ?? []).length}
                laenge={sicht.laenge}
                name={`Versuche von ${namen[p - 1] ?? `Spieler ${p}`}`}
                klein
              />
            ))}
          </div>
        </>
      )}
    </div>
  );
}
