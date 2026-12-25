import { useState } from "react";

import { Knopf, Knopfzeile } from "../../../ui";
import type { NebelSicht } from "../api";
import stil from "../Brettspiel.module.css";
import type { SpielerProps } from "../katalog";
import { Dran } from "../Teile";
import { useZug } from "../useZug";
import { Gefallen } from "./Gefallen";
import { kampfSatz } from "./namen";
import { Nebelfeld } from "./Nebelfeld";

/**
 * Nebelschlacht am Handy. Beim Aufstellen tauscht man zwei Felder der
 * eigenen Reihen, im Gefecht zieht man eine Figur ein Feld weit.
 */
export function NebelSpieler({ sicht, sitz, namen, ziehe }: SpielerProps<NebelSicht>) {
  const [gewaehlt, setGewaehlt] = useState<number | null>(null);
  const { sende, fehler, arbeitet } = useZug(ziehe);
  const anderer = namen[2 - sitz] ?? "Dein Gegenüber";

  if (sicht.phase === "aufstellen") {
    const bereit = sicht.bereit[sitz - 1];
    const eigene = new Set(
      sicht.figuren.filter((f) => f.sitz === sitz).map((f) => f.feld),
    );
    const aktiv = gewaehlt !== null && sicht.reihen.includes(gewaehlt) ? gewaehlt : null;
    const frei = new Set(
      bereit || arbeitet ? [] : aktiv === null ? [...eigene] : sicht.reihen,
    );
    async function tippe(feld: number) {
      if (aktiv === null) return setGewaehlt(feld);
      setGewaehlt(null);
      if (feld !== aktiv) await sende({ art: "tauschen", a: aktiv, b: feld });
    }
    return (
      <div className={stil.spiel}>
        <p className={stil.auftrag}>
          {bereit
            ? `Bereit. Warte auf ${anderer} …`
            : `Stell deine Figuren auf: Figur antippen, dann ihr neues Feld. Die Krone gut verstecken!${sicht.bereit[2 - sitz] ? ` ${anderer} ist schon bereit.` : ""}`}
        </p>
        <Nebelfeld
          sicht={sicht}
          sitz={sitz}
          namen={namen}
          frei={frei}
          gewaehlt={aktiv}
          waehlbar={eigene}
          onTipp={(f) => void tippe(f)}
        />
        {!bereit && (
          <Knopfzeile>
            <Knopf
              auspraegung="primaer"
              arbeitet={arbeitet}
              onClick={() => void sende({ art: "bereit" })}
            >
              Bereit
            </Knopf>
          </Knopfzeile>
        )}
        <p className={stil.fehler} role="alert">
          {fehler}
        </p>
      </div>
    );
  }

  const zuege = new Map(sicht.zuege.map((z) => [z.von, z.nach]));
  const aktiv = gewaehlt !== null && zuege.has(gewaehlt) ? gewaehlt : null;
  const ziele = new Set(aktiv !== null ? (zuege.get(aktiv) ?? []) : []);
  const waehlbar = new Set(zuege.keys());
  const frei = new Set(arbeitet ? [] : [...waehlbar, ...ziele]);
  const satz = kampfSatz(sicht, sitz, namen);

  function tippe(feld: number) {
    if (aktiv !== null && ziele.has(feld)) {
      setGewaehlt(null);
      void sende({ art: "zug", von: aktiv, nach: feld });
      return;
    }
    setGewaehlt(feld === aktiv ? null : feld);
  }

  return (
    <div className={stil.spiel}>
      <Dran dran={sicht.dran} sitz={sitz} namen={namen} />
      {satz && <p className={stil.auftrag}>{satz}</p>}
      <Nebelfeld
        sicht={sicht}
        sitz={sitz}
        namen={namen}
        frei={frei}
        gewaehlt={aktiv}
        ziele={ziele}
        waehlbar={waehlbar}
        onTipp={tippe}
      />
      <p className={stil.fehler} role="alert">
        {fehler}
      </p>
      <Gefallen sicht={sicht} namen={namen} />
    </div>
  );
}
