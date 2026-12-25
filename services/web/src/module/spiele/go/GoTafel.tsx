import type { GoSicht } from "../api";
import stil from "../Brettspiel.module.css";
import type { TafelProps } from "../katalog";
import { Dran } from "../Teile";
import { Gobrett } from "./Gobrett";
import { Gostand } from "./Gostand";

export function GoTafel({ sicht, namen }: TafelProps<GoSicht>) {
  const passer =
    sicht.dran !== null && sicht.gepasst === 1 ? (sicht.dran === 1 ? 2 : 1) : null;
  return (
    <div className={stil.tafel}>
      <Dran dran={sicht.dran} sitz={null} namen={namen} />
      <Gostand sicht={sicht} sitz={null} namen={namen} />
      {passer !== null && (
        <p className={stil.auftrag}>{namen[passer - 1]} hat gepasst.</p>
      )}
      <Gobrett sicht={sicht} sitz={null} namen={namen} />
    </div>
  );
}
