import type { ExpSicht } from "../api";
import brett from "../Brettspiel.module.css";
import stil from "../farbkarten/Farbkarten.module.css";
import type { TafelProps } from "../katalog";
import { Dran } from "../Teile";
import { ExpMitte, Expeditionen } from "./ExpReihen";

export function ExpTafel({ sicht, namen }: TafelProps<ExpSicht>) {
  return (
    <div className={stil.gross}>
      <Dran dran={sicht.dran} sitz={null} namen={namen} />
      {[1, 2].map((p) => (
        <section key={p} aria-label={namen[p - 1]}>
          <p className={brett.auftrag}>
            {namen[p - 1]}: {sicht.punkte[p - 1] ?? 0} Punkte
          </p>
          <Expeditionen
            reihen={sicht.expeditionen[p - 1]}
            name={`Expeditionen von ${namen[p - 1] ?? `Spieler ${p}`}`}
            groesse="md"
          />
        </section>
      ))}
      <ExpMitte sicht={sicht} />
      {sicht.letztes && (
        <p className={brett.auftrag}>
          {namen[sicht.letztes[0] - 1]} {sicht.letztes[1]}.
        </p>
      )}
    </div>
  );
}
