import type { NebelSicht } from "../api";
import stil from "../Brettspiel.module.css";
import type { TafelProps } from "../katalog";
import { Dran } from "../Teile";
import { Gefallen } from "./Gefallen";
import { kampfSatz } from "./namen";
import { Nebelfeld } from "./Nebelfeld";

export function NebelTafel({ sicht, namen }: TafelProps<NebelSicht>) {
  const satz = kampfSatz(sicht, null, namen);
  return (
    <div className={stil.tafel}>
      {sicht.phase === "aufstellen" ? (
        <p className={stil.auftrag}>
          Aufstellen …{" "}
          {namen
            .filter((_, i) => sicht.bereit[i])
            .map((n) => `${n} ist bereit.`)
            .join(" ")}
        </p>
      ) : (
        <Dran dran={sicht.dran} sitz={null} namen={namen} />
      )}
      {satz && <p className={stil.auftrag}>{satz}</p>}
      <Nebelfeld sicht={sicht} sitz={null} namen={namen} />
      <Gefallen sicht={sicht} namen={namen} />
    </div>
  );
}
