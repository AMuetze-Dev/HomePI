import type { FlugSicht } from "../api";
import brett from "../Brettspiel.module.css";
import { Farbkarte } from "../farbkarten/Farbkarte";
import stil from "../farbkarten/Farbkarten.module.css";
import type { TafelProps } from "../katalog";
import { Dran } from "../Teile";
import { FlugMitte } from "./Reihen";

/**
 * Die Tafel zeigt die Reihen und den Stand - die Hände nur als Rückseiten,
 * denn der Fernseher steht vor beiden.
 */
export function FlugTafel({ sicht, namen }: TafelProps<FlugSicht>) {
  return (
    <div className={stil.gross}>
      <Dran dran={sicht.dran} sitz={null} namen={namen} />
      <FlugMitte sicht={sicht} />
      {sicht.letztes && (
        <p className={brett.auftrag}>
          {namen[sicht.letztes[0] - 1]} {sicht.letztes[1]}.
        </p>
      )}
      {sicht.ablage.length > 0 && (
        <div className={stil.hand} role="group" aria-label="Abgelegt">
          {sicht.ablage.map((k, i) => (
            <Farbkarte key={`${k}-${i}`} karte={k} groesse="sm" />
          ))}
        </div>
      )}
    </div>
  );
}
