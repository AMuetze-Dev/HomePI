import type { VierSicht } from "../api";
import type { TafelProps } from "../katalog";
import { Dran } from "../Teile";
import { Brett } from "./Brett";
import stil from "./Vier.module.css";

export function VierTafel({ sicht, namen }: TafelProps<VierSicht>) {
  return (
    <div className={stil.spiel} data-tafel>
      <Dran dran={sicht.dran} sitz={null} namen={namen} />
      <Brett sicht={sicht} namen={namen} />
    </div>
  );
}
