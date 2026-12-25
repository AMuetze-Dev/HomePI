import { useState } from "react";

import { meldung } from "../../../api/client";
import type { MuehleSicht, Zug } from "../api";
import type { SpielerProps } from "../katalog";
import { Dran } from "../Teile";
import stil from "./Muehle.module.css";
import { Muehlebrett } from "./Muehlebrett";
import { Steinstand } from "./Steinstand";

/**
 * Mühle am Handy. Was gerade zu tun ist - setzen, ziehen oder einen Stein
 * nehmen -, sagt der Server; antippen lässt sich nur, was dazu passt.
 */
export function MuehleSpieler({ sicht, sitz, namen, ziehe }: SpielerProps<MuehleSicht>) {
  const [gewaehlt, setGewaehlt] = useState<number | null>(null);
  const [fehler, setFehler] = useState("");
  const [arbeitet, setArbeitet] = useState(false);

  const anderer = namen[2 - sitz] ?? "Dein Gegenüber";
  const zuege = new Map(sicht.zuege.map((z) => [z.von, z.nach]));
  const ziehen = sicht.aktion === "ziehen";
  const aktiv = ziehen && gewaehlt !== null && zuege.has(gewaehlt) ? gewaehlt : null;
  const waehlbar = new Set(ziehen ? zuege.keys() : []);
  const ziele = new Set(
    ziehen ? (aktiv !== null ? (zuege.get(aktiv) ?? []) : []) : sicht.ziele,
  );
  const frei = new Set(arbeitet ? [] : ziehen ? [...waehlbar, ...ziele] : sicht.ziele);

  async function sende(zug: Zug) {
    setFehler("");
    setArbeitet(true);
    try {
      await ziehe(zug);
    } catch (f) {
      setFehler(meldung(f));
    } finally {
      setArbeitet(false);
    }
  }

  function tippe(punkt: number) {
    if (sicht.aktion === "setzen") return void sende({ art: "setzen", nach: punkt });
    if (sicht.aktion === "schlagen") return void sende({ art: "schlagen", feld: punkt });
    if (aktiv !== null && ziele.has(punkt)) {
      setGewaehlt(null);
      return void sende({ art: "ziehen", von: aktiv, nach: punkt });
    }
    setGewaehlt(punkt === aktiv ? null : punkt);
  }

  const auftrag =
    sicht.aktion === "setzen"
      ? `Setze einen Stein, noch ${sicht.zu_setzen[sitz - 1] ?? 0}.`
      : sicht.aktion === "schlagen"
        ? `Mühle! Nimm ${anderer} einen Stein.`
        : sicht.aktion === "ziehen"
          ? sicht.springen[sitz - 1]
            ? "Nur noch drei Steine: Du darfst springen."
            : "Ziehe einen Stein."
          : sicht.muss_schlagen && sicht.dran !== null
            ? `${anderer} hat eine Mühle und nimmt dir einen Stein.`
            : null;

  return (
    <div className={stil.spiel}>
      <Dran dran={sicht.dran} sitz={sitz} namen={namen} />
      {auftrag && <p className={stil.auftrag}>{auftrag}</p>}
      <Muehlebrett
        sicht={sicht}
        sitz={sitz}
        namen={namen}
        onTipp={tippe}
        frei={frei}
        gewaehlt={aktiv}
        ziele={ziele}
        waehlbar={waehlbar}
      />
      <p className={stil.fehler} role="alert">
        {fehler}
      </p>
      <Steinstand sicht={sicht} namen={namen} />
    </div>
  );
}
