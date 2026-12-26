import { useState } from "react";

import { Knopf, Knopfzeile } from "../../../ui";
import type { HexSicht } from "../api";
import stil from "../Brettspiel.module.css";
import { punktname } from "../feldnamen";
import type { SpielerProps } from "../katalog";
import { Dran } from "../Teile";
import { useZug } from "../useZug";
import { Hexbrett } from "./Hexbrett";
import { Richtung } from "./Richtung";

/** Hex am Handy: ein Feld wählen, dann setzen - die Felder sind klein. */
export function HexSpieler({
  sicht,
  sitz,
  namen,
  ziehe,
  zugrecht,
}: SpielerProps<HexSicht>) {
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
      <Richtung sitz={sitz} namen={namen} />
      {dran && sicht.darf_tauschen && (
        <p className={stil.auftrag}>
          Der erste Stein liegt gut? Dann übernimm ihn - oder setz wie immer.
        </p>
      )}
      <Hexbrett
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
              ? "Feld wählen"
              : "Warten …"
            : `Auf ${punktname(aktiv, sicht.groesse)} setzen`}
        </Knopf>
        {dran && sicht.darf_tauschen && (
          <Knopf disabled={arbeitet} onClick={() => void sende({ art: "tauschen" })}>
            Ersten Stein übernehmen
          </Knopf>
        )}
      </Knopfzeile>
      <p className={stil.fehler} role="alert">
        {fehler}
      </p>
    </div>
  );
}
