import type { HalmaSicht } from "../api";
import type { TafelProps } from "../katalog";
import { Dran } from "../Teile";
import stil from "./Halma.module.css";
import { Sternbrett } from "./Sternbrett";

const STEINE = 10;

export function HalmaTafel({ sicht, namen }: TafelProps<HalmaSicht>) {
  return (
    <div className={stil.tafel} data-tafel>
      <Sternbrett sicht={sicht} sitz={null} namen={namen} />
      <div className={stil.seite}>
        <Dran dran={sicht.dran} sitz={null} namen={namen} />
        <ul className={stil.stand}>
          {[1, 2].map((sitz) => (
            <li key={sitz} data-sitz={sitz}>
              {namen[sitz - 1] ?? `Spieler ${sitz}`}: {sicht.im_ziel[sitz - 1] ?? 0} von{" "}
              {STEINE} im Ziel
            </li>
          ))}
        </ul>
        <p className={stil.leise}>
          {sicht.zugzahl === 1 ? "1 Zug" : `${sicht.zugzahl} Züge`}
        </p>
      </div>
    </div>
  );
}
