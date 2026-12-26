import { useState } from "react";

import { Knopf, Knopfzeile } from "../../../ui";
import type { FuenfSicht } from "../api";
import stil from "../Brettspiel.module.css";
import type { SpielerProps } from "../katalog";
import { Dran } from "../Teile";
import { useZug } from "../useZug";
import { punktname } from "../feldnamen";
import { Fuenfbrett } from "./Fuenfbrett";

/**
 * Fünf in einer Reihe am Handy. Auf 375 px ist ein Punkt kaum größer als
 * eine Fingerkuppe - deshalb erst wählen, dann mit einem Knopf setzen.
 */
export function FuenfSpieler({
  sicht,
  sitz,
  namen,
  ziehe,
  zugrecht,
}: SpielerProps<FuenfSicht>) {
  const [gewaehlt, setGewaehlt] = useState<number | null>(null);
  const { sende, fehler, arbeitet } = useZug(ziehe);
  const dran = sicht.dran === sitz && (zugrecht?.darf ?? true);
  const frei = new Set(
    dran && !arbeitet ? sicht.brett.flatMap((s, i) => (s === 0 ? [i] : [])) : [],
  );
  const aktiv = gewaehlt !== null && frei.has(gewaehlt) ? gewaehlt : null;

  async function setzen() {
    if (aktiv === null) return;
    if (await sende({ art: "setzen", feld: aktiv })) setGewaehlt(null);
  }

  return (
    <div className={stil.spiel}>
      <Dran dran={sicht.dran} sitz={sitz} namen={namen} zugrecht={zugrecht} />
      <Fuenfbrett
        sicht={sicht}
        sitz={sitz}
        namen={namen}
        frei={frei}
        gewaehlt={aktiv}
        onTipp={setGewaehlt}
      />
      <Knopfzeile>
        <Knopf
          auspraegung="primaer"
          disabled={aktiv === null}
          arbeitet={arbeitet}
          onClick={() => void setzen()}
        >
          {aktiv === null
            ? dran
              ? "Punkt wählen"
              : "Warten …"
            : `Auf ${punktname(aktiv, sicht.groesse)} setzen`}
        </Knopf>
      </Knopfzeile>
      <p className={stil.fehler} role="alert">
        {fehler}
      </p>
    </div>
  );
}
