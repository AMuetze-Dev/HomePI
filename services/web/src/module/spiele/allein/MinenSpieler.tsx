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
 * oben gewählt ist. Unter einer Fahne deckt ein Tipp nicht auf, damit ein
 * Verrutschen nicht das Spiel kostet.
 */
export function MinenSpieler({ sicht, ziehe }: SpielerProps<MinenSicht>) {
  const { sende, fehler, arbeitet } = useZug(ziehe);
  const [modus, setModus] = useState<Modus>("aufdecken");
  const vorbei = minenVorbei(sicht);
  const frei = new Set(
    vorbei || arbeitet
      ? []
      : sicht.felder.flatMap((f, i) =>
          f === "" || (f === "F" && modus === "fahne") ? [i] : [],
        ),
  );

  return (
    <div className={brett.spiel}>
      <p className={stil.zahl} role="status">
        Minen: {sicht.minen} · Fahnen: {sicht.fahnen} · noch{" "}
        {sicht.seite * sicht.seite - sicht.minen - sicht.offen} Felder
      </p>
      {sicht.offen === 0 && (
        <p className={brett.auftrag}>
          Tipp irgendwo hin - das erste Feld ist immer sicher.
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
        onTipp={(feld) => void sende({ art: modus, feld })}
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
