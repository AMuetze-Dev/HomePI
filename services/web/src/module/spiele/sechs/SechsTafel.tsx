import type { SechsSicht } from "../api";
import brett from "../Brettspiel.module.css";
import karten from "../karten/Karten.module.css";
import { VerdeckteHand } from "../karten/Hand";
import type { TafelProps } from "../katalog";
import { Dran } from "../Teile";
import { Rundenende, Sechsstand, Sechstisch } from "./Sechstisch";

export function SechsTafel({ sicht, namen }: TafelProps<SechsSicht>) {
  return (
    <div className={karten.fernseher}>
      <p className={brett.auftrag}>Runde {sicht.runde}</p>
      <Sechsstand sicht={sicht} sitz={null} namen={namen} />
      {sicht.phase === "auswertung" ? (
        <Rundenende sicht={sicht} sitz={null} namen={namen} />
      ) : (
        <>
          <Dran dran={sicht.dran} sitz={null} namen={namen} />
          {[1, 2].map((p) => (
            <VerdeckteHand
              key={p}
              anzahl={sicht.karten[p - 1] ?? 0}
              wer={namen[p - 1] ?? ""}
              groesse="md"
            />
          ))}
          <Sechstisch sicht={sicht} sitz={null} namen={namen} />
        </>
      )}
    </div>
  );
}
