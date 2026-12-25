import type { SchwimmSicht } from "../api";
import brett from "../Brettspiel.module.css";
import karten from "../karten/Karten.module.css";
import { Hand, VerdeckteHand } from "../karten/Hand";
import type { TafelProps } from "../katalog";
import { Dran } from "../Teile";
import { Auswertung, Leben } from "./Teile";

export function SchwimmTafel({ sicht, namen }: TafelProps<SchwimmSicht>) {
  const letztes = sicht.letztes;
  return (
    <div className={karten.fernseher}>
      <p className={brett.auftrag}>Runde {sicht.runde}</p>
      <Leben sicht={sicht} sitz={null} namen={namen} />
      {sicht.phase === "auswertung" ? (
        <Auswertung sicht={sicht} sitz={null} namen={namen} />
      ) : (
        <>
          <Dran dran={sicht.dran} sitz={null} namen={namen} />
          {[1, 2].map((p) => (
            <VerdeckteHand key={p} anzahl={3} wer={namen[p - 1] ?? ""} groesse="md" />
          ))}
          <Hand karten={sicht.mitte} name="Mitte" groesse="lg" />
          {letztes && (
            <p className={brett.auftrag}>
              {namen[letztes[0] - 1]} {letztes[1]}.
            </p>
          )}
        </>
      )}
    </div>
  );
}
