import type { ReversiSicht } from "../api";
import stil from "../Brettspiel.module.css";
import type { SpielerProps } from "../katalog";
import { Stand } from "../Stand";
import { Dran } from "../Teile";
import { useZug } from "../useZug";
import { Reversibrett } from "./Reversibrett";

/** Reversi am Handy: antippbar ist nur, wo sich etwas umdreht. */
export function ReversiSpieler({
  sicht,
  sitz,
  namen,
  ziehe,
  zugrecht,
}: SpielerProps<ReversiSicht>) {
  const { sende, fehler, arbeitet } = useZug(ziehe);
  const frei = new Set(arbeitet || zugrecht?.darf === false ? [] : sicht.ziele);
  const aussetzer = sicht.ausgesetzt ? namen[sicht.ausgesetzt - 1] : null;
  return (
    <div className={stil.spiel}>
      <Dran dran={sicht.dran} sitz={sitz} namen={namen} zugrecht={zugrecht} />
      {aussetzer && sicht.dran !== null && (
        <p className={stil.auftrag}>
          {sicht.ausgesetzt === sitz
            ? "Du konntest nicht setzen - du setzt aus."
            : `${aussetzer} konnte nicht setzen - du bist nochmal dran.`}
        </p>
      )}
      <Reversibrett
        sicht={sicht}
        sitz={sitz}
        namen={namen}
        frei={frei}
        onTipp={(feld) => void sende({ art: "setzen", feld })}
      />
      <p className={stil.fehler} role="alert">
        {fehler}
      </p>
      <Stand namen={namen} werte={sicht.zaehler.map(String)} />
    </div>
  );
}
