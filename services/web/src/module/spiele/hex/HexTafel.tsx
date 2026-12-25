import type { HexSicht } from "../api";
import stil from "../Brettspiel.module.css";
import type { TafelProps } from "../katalog";
import { Dran } from "../Teile";
import { Hexbrett } from "./Hexbrett";
import { Richtung } from "./Richtung";

export function HexTafel({ sicht, namen }: TafelProps<HexSicht>) {
  return (
    <div className={stil.tafel}>
      <Dran dran={sicht.dran} sitz={null} namen={namen} />
      <Richtung sitz={null} namen={namen} />
      {sicht.getauscht && sicht.brett.filter(Boolean).length === 1 && (
        <p className={stil.auftrag}>
          Getauscht - der erste Stein gehört jetzt dem Zweiten.
        </p>
      )}
      <Hexbrett sicht={sicht} sitz={null} namen={namen} />
    </div>
  );
}
