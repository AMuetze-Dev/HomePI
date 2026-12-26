import { useState } from "react";

import { Knopf, Knopfzeile, useBestaetigung } from "../../../ui";
import type { GoSicht } from "../api";
import stil from "../Brettspiel.module.css";
import { punktname } from "../feldnamen";
import type { SpielerProps } from "../katalog";
import { Dran } from "../Teile";
import { useZug } from "../useZug";
import { Gobrett } from "./Gobrett";
import { Gostand } from "./Gostand";

/** Go am Handy: Punkt wählen, setzen - oder passen. */
export function GoSpieler({
  sicht,
  sitz,
  namen,
  ziehe,
  zugrecht,
}: SpielerProps<GoSicht>) {
  const [gewaehlt, setGewaehlt] = useState<number | null>(null);
  const { sende, fehler, arbeitet } = useZug(ziehe);
  const [bestaetige, dialog] = useBestaetigung();
  const dran = sicht.dran === sitz && (zugrecht?.darf ?? true);
  const frei = new Set(
    dran && !arbeitet ? sicht.brett.flatMap((s, i) => (s === 0 ? [i] : [])) : [],
  );
  const aktiv = gewaehlt !== null && frei.has(gewaehlt) ? gewaehlt : null;
  const anderer = namen[(sitz === 1 ? 2 : 1) - 1] ?? "Dein Gegenüber";

  async function setzen() {
    if (aktiv === null) return;
    if (await sende({ art: "setzen", feld: aktiv })) setGewaehlt(null);
  }

  async function passen() {
    const endet = sicht.gepasst === 1;
    const ja = await bestaetige({
      titel: endet ? "Passen und zählen?" : "Passen?",
      text: endet
        ? `${anderer} hat schon gepasst - danach wird gezählt. Tote Steine, die noch stehen, zählen als lebendig.`
        : "Passt danach auch der andere, ist die Partie vorbei.",
      ja: "Passen",
      nein: "Weiterspielen",
    });
    if (ja) await sende({ art: "passen" });
  }

  return (
    <div className={stil.spiel}>
      <Dran dran={sicht.dran} sitz={sitz} namen={namen} zugrecht={zugrecht} />
      <Gostand sicht={sicht} sitz={sitz} namen={namen} />
      {dran && sicht.gepasst === 1 && (
        <p className={stil.auftrag}>{anderer} hat gepasst.</p>
      )}
      <Gobrett
        sicht={sicht}
        sitz={sitz}
        namen={namen}
        frei={frei}
        gewaehlt={aktiv}
        onTipp={setGewaehlt}
      />
      {sicht.dran !== null && (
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
          {dran && (
            <Knopf disabled={arbeitet} onClick={() => void passen()}>
              Passen
            </Knopf>
          )}
        </Knopfzeile>
      )}
      <p className={stil.fehler} role="alert">
        {fehler}
      </p>
      {dialog}
    </div>
  );
}
