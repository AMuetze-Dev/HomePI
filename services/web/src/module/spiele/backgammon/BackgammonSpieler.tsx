import { useState } from "react";

import { Knopf, Knopfzeile } from "../../../ui";
import type { BackgammonSicht } from "../api";
import stil from "../Brettspiel.module.css";
import type { SpielerProps } from "../katalog";
import { Stand } from "../Stand";
import { Dran } from "../Teile";
import { useZug } from "../useZug";
import { verfallenSatz } from "./backgammon";
import eigen from "./Backgammon.module.css";
import { Backgammonbrett } from "./Backgammonbrett";
import { Wurf } from "./Wurf";

type Quelle = number | "bar";

/**
 * Backgammon am Handy: Zunge (oder Bar) antippen, dann das Ziel. Welche
 * Züge mit dem Wurf gehen, rechnet der Server - auch, dass beide Würfel
 * gesetzt werden müssen, wenn es geht.
 */
export function BackgammonSpieler({
  sicht,
  sitz,
  namen,
  ziehe,
}: SpielerProps<BackgammonSicht>) {
  const [gewaehlt, setGewaehlt] = useState<Quelle | null>(null);
  const { sende, fehler, arbeitet } = useZug(ziehe);
  const zuege = new Map<Quelle, (number | "aus")[]>(
    sicht.zuege.map((z) => [z.von, z.nach]),
  );
  const aktiv = gewaehlt !== null && zuege.has(gewaehlt) ? gewaehlt : null;
  const ziele = new Set<Quelle | "aus">(aktiv !== null ? (zuege.get(aktiv) ?? []) : []);
  const quellen = new Set<Quelle>(zuege.keys());
  const frei = new Set<Quelle>(
    arbeitet ? [] : [...quellen, ...[...ziele].filter((z): z is number => z !== "aus")],
  );

  function ziehen(nach: number | "aus") {
    if (aktiv === null) return;
    setGewaehlt(null);
    void sende({ art: "zug", von: aktiv, nach });
  }

  function tippe(ort: Quelle) {
    if (aktiv !== null && typeof ort === "number" && ziele.has(ort)) return ziehen(ort);
    setGewaehlt(ort === aktiv ? null : ort);
  }

  const satz = verfallenSatz(sicht.verfallen, sitz, namen);
  return (
    <div className={stil.spiel}>
      <div className={eigen.kopf}>
        <Dran dran={sicht.dran} sitz={sitz} namen={namen} />
        <Wurf sicht={sicht} />
      </div>
      {satz && <p className={stil.auftrag}>{satz}</p>}
      {sicht.dran === sitz && (sicht.bar[sitz - 1] ?? 0) > 0 && (
        <p className={stil.auftrag}>Erst von der Bar wieder hinein.</p>
      )}
      <Backgammonbrett
        sicht={sicht}
        sitz={sitz}
        namen={namen}
        onTipp={tippe}
        frei={frei}
        gewaehlt={aktiv}
        ziele={ziele}
      />
      <Knopfzeile>
        <Knopf disabled={!ziele.has("aus") || arbeitet} onClick={() => ziehen("aus")}>
          Abtragen
        </Knopf>
      </Knopfzeile>
      <p className={stil.fehler} role="alert">
        {fehler}
      </p>
      <Stand namen={namen} werte={sicht.ab.map((n) => `${n} von 15 abgetragen`)} />
    </div>
  );
}
