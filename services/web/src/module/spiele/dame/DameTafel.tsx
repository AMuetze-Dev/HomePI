import type { DameSicht } from "../api";
import stil from "../Brettspiel.module.css";
import type { TafelProps } from "../katalog";
import { Stand } from "../Stand";
import { Dran } from "../Teile";
import { Damebrett } from "./Damebrett";

export function DameTafel({ sicht, namen }: TafelProps<DameSicht>) {
  return (
    <div className={stil.tafel}>
      <Dran dran={sicht.dran} sitz={null} namen={namen} />
      <Damebrett sicht={sicht} sitz={null} namen={namen} />
      <Stand namen={namen} werte={sicht.anzahl.map((n) => `${n} Steine`)} />
    </div>
  );
}
