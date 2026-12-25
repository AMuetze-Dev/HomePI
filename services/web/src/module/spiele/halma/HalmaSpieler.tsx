import { useState } from "react";

import { meldung } from "../../../api/client";
import type { HalmaSicht } from "../api";
import type { SpielerProps } from "../katalog";
import { Dran } from "../Teile";
import stil from "./Halma.module.css";
import { Sternbrett } from "./Sternbrett";

/**
 * Halma am Handy: erst den Stein antippen, dann das Loch. Welche Löcher er
 * erreicht - auch über eine ganze Sprungkette -, rechnet der Server aus.
 */
export function HalmaSpieler({ sicht, sitz, namen, ziehe }: SpielerProps<HalmaSicht>) {
  const [gewaehlt, setGewaehlt] = useState<number | null>(null);
  const [fehler, setFehler] = useState("");
  const [arbeitet, setArbeitet] = useState(false);

  const dran = sicht.dran === sitz && !arbeitet;
  const zuege = new Map(sicht.zuege.map((z) => [z.von, z.nach]));
  // Ein Zug des anderen kann die Wahl überholen.
  const aktiv = gewaehlt !== null && zuege.has(gewaehlt) ? gewaehlt : null;
  const waehlbar = new Set(zuege.keys());
  const ziele = new Set(aktiv !== null ? (zuege.get(aktiv) ?? []) : []);
  const frei = new Set(dran ? [...waehlbar, ...ziele] : []);

  async function tippe(loch: number) {
    if (aktiv !== null && ziele.has(loch)) {
      setGewaehlt(null);
      setFehler("");
      setArbeitet(true);
      try {
        await ziehe({ art: "zug", von: aktiv, nach: loch });
      } catch (f) {
        setFehler(meldung(f));
      } finally {
        setArbeitet(false);
      }
      return;
    }
    setGewaehlt(loch === aktiv ? null : loch);
  }

  return (
    <div className={stil.spiel}>
      <Dran dran={sicht.dran} sitz={sitz} namen={namen} />
      <p className={stil.leise}>Du spielst von unten nach oben.</p>
      <Sternbrett
        sicht={sicht}
        sitz={sitz}
        namen={namen}
        onTipp={(loch) => void tippe(loch)}
        frei={frei}
        gewaehlt={aktiv}
        ziele={ziele}
        waehlbar={waehlbar}
      />
      <p className={stil.fehler} role="alert">
        {fehler}
      </p>
    </div>
  );
}
