import type { MauSicht } from "../api";
import brett from "../Brettspiel.module.css";
import karten from "../karten/Karten.module.css";
import { VerdeckteHand } from "../karten/Hand";
import type { TafelProps } from "../katalog";
import { Dran } from "../Teile";
import { MauTisch } from "./MauTisch";

export function MauTafel({ sicht, namen }: TafelProps<MauSicht>) {
  const letztes = sicht.letztes;
  return (
    <div className={karten.fernseher}>
      <Dran dran={sicht.dran} sitz={null} namen={namen} />
      {[1, 2].map((p) => (
        <VerdeckteHand
          key={p}
          anzahl={sicht.karten[p - 1] ?? 0}
          wer={namen[p - 1] ?? `Spieler ${p}`}
          groesse="md"
        />
      ))}
      <MauTisch sicht={sicht} />
      {letztes && (
        <p className={brett.auftrag}>
          {namen[letztes[0] - 1]} {letztes[1]}.
        </p>
      )}
    </div>
  );
}
