import type { GrenzSicht } from "../api";
import brett from "../Brettspiel.module.css";
import stil from "../farbkarten/Farbkarten.module.css";
import type { TafelProps } from "../katalog";
import { Dran } from "../Teile";
import { Steine } from "./Steine";

export function GrenzTafel({ sicht, namen }: TafelProps<GrenzSicht>) {
  const zaehle = (p: number) => {
    const n = sicht.steine.filter((s) => s.besitzer === p).length;
    return n === 1 ? "1 Stein" : `${n} Steine`;
  };
  return (
    <div className={stil.gross}>
      <Dran dran={sicht.dran} sitz={null} namen={namen} />
      <p className={brett.auftrag}>
        {namen[1]}: {zaehle(2)}
      </p>
      <Steine sicht={sicht} ich={null} namen={namen} />
      <p className={brett.auftrag}>
        {namen[0]}: {zaehle(1)}
      </p>
      {sicht.letztes && (
        <p className={brett.auftrag}>
          {namen[sicht.letztes[0] - 1]} {sicht.letztes[1]}.
        </p>
      )}
    </div>
  );
}
