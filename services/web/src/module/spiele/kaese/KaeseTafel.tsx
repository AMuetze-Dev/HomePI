import type { KaeseSicht } from "../api";
import stil from "../Brettspiel.module.css";
import type { TafelProps } from "../katalog";
import { Stand } from "../Stand";
import { Dran } from "../Teile";
import { Kaesefeld } from "./Kaesefeld";

export function KaeseTafel({ sicht, namen }: TafelProps<KaeseSicht>) {
  return (
    <div className={stil.tafel}>
      <Dran dran={sicht.dran} sitz={null} namen={namen} />
      <Kaesefeld sicht={sicht} namen={namen} />
      <Stand namen={namen} werte={sicht.punkte.map(String)} />
    </div>
  );
}
