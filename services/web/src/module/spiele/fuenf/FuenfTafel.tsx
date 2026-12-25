import type { FuenfSicht } from "../api";
import stil from "../Brettspiel.module.css";
import type { TafelProps } from "../katalog";
import { Dran } from "../Teile";
import { Fuenfbrett } from "./Fuenfbrett";

export function FuenfTafel({ sicht, namen }: TafelProps<FuenfSicht>) {
  return (
    <div className={stil.tafel}>
      <Dran dran={sicht.dran} sitz={null} namen={namen} />
      <Fuenfbrett sicht={sicht} sitz={null} namen={namen} />
    </div>
  );
}
