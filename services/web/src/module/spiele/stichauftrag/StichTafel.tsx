import type { StichSicht } from "../api";
import brett from "../Brettspiel.module.css";
import { Farbhand } from "../farbkarten/Farbkarte";
import stil from "../farbkarten/Farbkarten.module.css";
import { VerdeckteHand } from "../karten/Hand";
import type { TafelProps } from "../katalog";
import { Dran } from "../Teile";
import { Auftraege, StichMitte } from "./StichTeile";

export function StichTafel({ sicht, namen }: TafelProps<StichSicht>) {
  return (
    <div className={stil.gross}>
      <Dran dran={sicht.dran} sitz={null} namen={namen} />
      {sicht.phase === "stufe" && (
        <p className={brett.auftrag}>Wie viele Aufträge? Wählt am Handy.</p>
      )}
      {sicht.phase === "auftraege" && <Farbhand karten={sicht.angebot} name="Angebot" />}
      <Auftraege sicht={sicht} ich={null} namen={namen} />
      {[1, 2].map((p) => (
        <VerdeckteHand
          key={p}
          anzahl={sicht.karten[p - 1] ?? 0}
          wer={namen[p - 1] ?? `Spieler ${p}`}
          groesse="md"
        />
      ))}
      {sicht.phase === "spiel" && <StichMitte sicht={sicht} ich={null} namen={namen} />}
      {sicht.letztes && (
        <p className={brett.auftrag}>
          {namen[sicht.letztes[0] - 1]} {sicht.letztes[1]}.
        </p>
      )}
    </div>
  );
}
