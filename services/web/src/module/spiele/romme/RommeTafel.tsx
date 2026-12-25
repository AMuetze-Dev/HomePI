import type { RommeSicht } from "../api";
import brett from "../Brettspiel.module.css";
import karten from "../karten/Karten.module.css";
import { Hand, VerdeckteHand } from "../karten/Hand";
import type { TafelProps } from "../katalog";
import { Dran } from "../Teile";
import { Auslage } from "./Auslage";

export function RommeTafel({ sicht, namen }: TafelProps<RommeSicht>) {
  const letztes = sicht.letztes;
  return (
    <div className={karten.fernseher}>
      <Dran dran={sicht.dran} sitz={null} namen={namen} />
      {[1, 2].map((p) => (
        <VerdeckteHand
          key={p}
          anzahl={sicht.karten[p - 1] ?? 0}
          wer={`${namen[p - 1] ?? ""}${sicht.draussen[p - 1] ? " (draußen)" : ""}`}
          groesse="md"
        />
      ))}
      {letztes && (
        <p className={brett.auftrag}>
          {namen[letztes[0] - 1]} {letztes[1]}.
        </p>
      )}
      <Auslage sicht={sicht} />
      {sicht.rest && sicht.rest.length > 0 && (
        <Hand karten={sicht.rest} name="Übrig geblieben" groesse="sm" />
      )}
    </div>
  );
}
