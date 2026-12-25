import { useState } from "react";

import type { DameSicht } from "../api";
import stil from "../Brettspiel.module.css";
import type { SpielerProps } from "../katalog";
import { Stand } from "../Stand";
import { Dran } from "../Teile";
import { useZug } from "../useZug";
import { Damebrett } from "./Damebrett";

/**
 * Dame am Handy: Stein antippen, dann Feld für Feld den Weg. Eine
 * Sprungkette geht erst an den Server, wenn sie zu Ende ist - welche Wege
 * es gibt, sagt der Server.
 */
export function DameSpieler({ sicht, sitz, namen, ziehe }: SpielerProps<DameSicht>) {
  const [weg, setWeg] = useState<number[]>([]);
  const { sende, fehler, arbeitet } = useZug(ziehe);

  const passend = sicht.zuege.filter((w) => weg.every((f, i) => w[i] === f));
  const aktiv = weg.length > 0 && passend.length > 0 ? weg : [];
  const waehlbar = new Set(sicht.zuege.map((w) => w[0] ?? -1));
  const ziele = new Set(
    aktiv.length ? passend.map((w) => w[aktiv.length] ?? -1).filter((f) => f >= 0) : [],
  );
  const frei = new Set(arbeitet ? [] : [...waehlbar, ...ziele]);

  function tippe(feld: number) {
    if (waehlbar.has(feld) && !ziele.has(feld)) {
      setWeg(aktiv[0] === feld ? [] : [feld]);
      return;
    }
    const neu = [...aktiv, feld];
    if (
      sicht.zuege.some((w) => w.length === neu.length && w.every((f, i) => f === neu[i]))
    ) {
      setWeg([]);
      void sende({ art: "zug", weg: neu });
    } else {
      setWeg(neu);
    }
  }

  return (
    <div className={stil.spiel}>
      <Dran dran={sicht.dran} sitz={sitz} namen={namen} />
      {sicht.dran === sitz && sicht.schlagzwang && (
        <p className={stil.auftrag}>Du musst schlagen.</p>
      )}
      <Damebrett
        sicht={sicht}
        sitz={sitz}
        namen={namen}
        onTipp={tippe}
        frei={frei}
        weg={aktiv}
        ziele={ziele}
        waehlbar={waehlbar}
      />
      <p className={stil.fehler} role="alert">
        {fehler}
      </p>
      <Stand namen={namen} werte={sicht.anzahl.map((n) => `${n} Steine`)} />
    </div>
  );
}
