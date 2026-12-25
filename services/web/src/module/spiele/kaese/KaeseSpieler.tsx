import type { KaeseSicht } from "../api";
import stil from "../Brettspiel.module.css";
import type { SpielerProps } from "../katalog";
import { Stand } from "../Stand";
import { Dran } from "../Teile";
import { useZug } from "../useZug";
import { Kaesefeld } from "./Kaesefeld";

/** Käsekästchen am Handy: einen freien Strich antippen. */
export function KaeseSpieler({ sicht, sitz, namen, ziehe }: SpielerProps<KaeseSicht>) {
  const { sende, fehler, arbeitet } = useZug(ziehe);
  return (
    <div className={stil.spiel}>
      <Dran dran={sicht.dran} sitz={sitz} namen={namen} />
      <Kaesefeld
        sicht={sicht}
        namen={namen}
        gesperrt={arbeitet || sicht.dran !== sitz}
        onStrich={(richtung, x, y) => void sende({ art: "strich", richtung, x, y })}
      />
      <p className={stil.fehler} role="alert">
        {fehler}
      </p>
      <Stand namen={namen} werte={sicht.punkte.map(String)} />
    </div>
  );
}
