import type { ReversiSicht } from "../api";
import stil from "../Brettspiel.module.css";
import type { TafelProps } from "../katalog";
import { Stand } from "../Stand";
import { Dran } from "../Teile";
import { Reversibrett } from "./Reversibrett";

export function ReversiTafel({ sicht, namen }: TafelProps<ReversiSicht>) {
  const aussetzer = sicht.ausgesetzt ? namen[sicht.ausgesetzt - 1] : null;
  return (
    <div className={stil.tafel}>
      <Dran dran={sicht.dran} sitz={null} namen={namen} />
      {aussetzer && <p className={stil.auftrag}>{aussetzer} muss aussetzen.</p>}
      <Reversibrett sicht={sicht} sitz={null} namen={namen} />
      <Stand namen={namen} werte={sicht.zaehler.map(String)} />
    </div>
  );
}
