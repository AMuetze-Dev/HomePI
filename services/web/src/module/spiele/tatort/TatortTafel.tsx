import type { TatortSicht } from "../api";
import stil from "../Brettspiel.module.css";
import type { TafelProps } from "../katalog";
import { Grundriss, Raeume } from "./Grundriss";
import { Hinweise, Regeln } from "./Hinweise";
import { versucheSatz } from "./tatort";
import eigen from "./Tatort.module.css";

/** Auf dem Fernseher: links der Grundriss, rechts die Hinweise. */
export function TatortTafel({ sicht }: TafelProps<TatortSicht>) {
  const daneben = sicht.angeklagt.map((p) => sicht.personen[p]).join(", ");
  return (
    <div className={eigen.tafel}>
      <div className={stil.spiel}>
        <Grundriss sicht={sicht} />
        <Raeume sicht={sicht} />
      </div>
      <div className={stil.spiel}>
        <p className={stil.auftrag}>
          {sicht.taeter !== null
            ? `${sicht.personen[sicht.taeter] ?? ""} war es.`
            : `Wer war es? ${versucheSatz(sicht)}`}
          {daneben && ` Nicht: ${daneben}.`}
        </p>
        <Regeln sicht={sicht} />
        <Hinweise sicht={sicht} />
      </div>
    </div>
  );
}
