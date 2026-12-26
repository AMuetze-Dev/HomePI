import { useState } from "react";

import { Segmentwahl } from "../../../ui";
import type { MinenSicht } from "../api";
import brett from "../Brettspiel.module.css";
import type { SpielerProps } from "../katalog";
import { useZug } from "../useZug";
import stil from "./Allein.module.css";
import { minenVorbei } from "./minen";
import { MinenBrett } from "./MinenBrett";

const MODI = [
  { wert: "aufdecken", wort: "Aufdecken" },
  { wert: "fahne", wort: "Fahne" },
] as const;

type Modus = (typeof MODI)[number]["wert"];

/**
 * Minenfeld: Ein Tipp deckt auf oder setzt eine Fahne - je nachdem, was
 * oben gewählt ist. Ein Rechtsklick setzt oder nimmt die Fahne immer, ohne
 * umzuschalten. Unter einer Fahne deckt ein Tipp nicht auf, damit ein
 * Verrutschen nicht das Spiel kostet.
 */
export function MinenSpieler({ sicht, ziehe }: SpielerProps<MinenSicht>) {
  const { sende, fehler, arbeitet } = useZug(ziehe);
  const [modus, setModus] = useState<Modus>("aufdecken");
  const vorbei = minenVorbei(sicht);
  // Verdeckte Felder bleiben antippbar, auch unter einer Fahne - sonst
  // käme dort kein Rechtsklick an. Was ein Tipp darauf tut, sagt `tipp`.
  const frei = new Set(
    vorbei || arbeitet
      ? []
      : sicht.felder.flatMap((f, i) => (f === "" || f === "F" ? [i] : [])),
  );

  function tipp(feld: number) {
    if (modus === "aufdecken" && sicht.felder[feld] === "F") return;
    void sende({ art: modus, feld });
  }

  return (
    <div className={brett.spiel}>
      <p className={stil.zahl} role="status">
        Minen: {sicht.minen} · Fahnen: {sicht.fahnen} · noch{" "}
        {sicht.seite * sicht.seite - sicht.minen - sicht.offen} Felder
      </p>
      {!vorbei && (
        <p className={brett.auftrag}>
          {sicht.offen === 0
            ? "Tipp irgendwo hin - das erste Feld ist immer sicher."
            : "Rechtsklick setzt eine Fahne - oder unten umschalten."}
        </p>
      )}
      {!vorbei && (
        <Segmentwahl
          beschriftung="Was ein Tipp macht"
          optionen={MODI}
          wert={modus}
          beiWahl={setModus}
        />
      )}
      <MinenBrett
        sicht={sicht}
        frei={frei}
        onTipp={tipp}
        onZweitTipp={(feld) => void sende({ art: "fahne", feld })}
      />
      <p className={brett.fehler} role="alert">
        {fehler}
      </p>
    </div>
  );
}

export function MinenTafel({ sicht }: { sicht: MinenSicht }) {
  return (
    <div className={brett.tafel}>
      <p className={stil.zahl}>
        Minen: {sicht.minen} · Fahnen: {sicht.fahnen}
      </p>
      <MinenBrett sicht={sicht} />
    </div>
  );
}
