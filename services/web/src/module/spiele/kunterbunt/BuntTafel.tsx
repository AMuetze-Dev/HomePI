import type { BuntSicht } from "../api";
import brett from "../Brettspiel.module.css";
import stil from "../farbkarten/Farbkarten.module.css";
import { VerdeckteHand } from "../karten/Hand";
import type { TafelProps } from "../katalog";
import { Dran } from "../Teile";
import { BuntTisch } from "./BuntTisch";

export function BuntTafel({ sicht, namen }: TafelProps<BuntSicht>) {
  return (
    <div className={stil.gross}>
      <Dran dran={sicht.dran} sitz={null} namen={namen} />
      {sicht.karten
        .map((_, i) => i + 1)
        .map((p) => (
          <div key={p} className={stil.wahl}>
            <VerdeckteHand
              anzahl={sicht.karten[p - 1] ?? 0}
              wer={namen[p - 1] ?? `Spieler ${p}`}
              groesse="md"
            />
            {sicht.gerufen[p - 1] && <span className={stil.marke}>„Letzte!“</span>}
          </div>
        ))}
      <BuntTisch sicht={sicht} />
      {sicht.letztes && (
        <p className={brett.auftrag}>
          {namen[sicht.letztes[0] - 1]} {sicht.letztes[1]}.
        </p>
      )}
    </div>
  );
}
