import type { BackgammonSicht } from "../api";
import stil from "../Brettspiel.module.css";
import type { TafelProps } from "../katalog";
import { Stand } from "../Stand";
import { Dran } from "../Teile";
import { verfallenSatz } from "./backgammon";
import eigen from "./Backgammon.module.css";
import { Backgammonbrett } from "./Backgammonbrett";
import { Wurf } from "./Wurf";

export function BackgammonTafel({ sicht, namen }: TafelProps<BackgammonSicht>) {
  const satz = verfallenSatz(sicht.verfallen, null, namen);
  return (
    <div className={stil.tafel}>
      <div className={eigen.kopf}>
        <Dran dran={sicht.dran} sitz={null} namen={namen} />
        <Wurf sicht={sicht} />
      </div>
      {satz && <p className={stil.auftrag}>{satz}</p>}
      <Backgammonbrett sicht={sicht} sitz={null} namen={namen} />
      <Stand namen={namen} werte={sicht.ab.map((n) => `${n} von 15 abgetragen`)} />
    </div>
  );
}
