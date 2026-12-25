import { useState } from "react";

import { Druckflaeche, Knopf, Knopfzeile } from "../../../ui";
import type { PokerSicht } from "../api";
import brett from "../Brettspiel.module.css";
import type { SpielerProps } from "../katalog";
import { Dran } from "../Teile";
import { useZug } from "../useZug";
import { Block } from "./Block";
import stil from "./Poker.module.css";
import { Wuerfelbild } from "./Wuerfel";

/**
 * Würfelpoker am Handy: Würfel antippen hält sie fest, dann würfeln; nach
 * dem Wurf zeigt der Block, was wo hinpasst.
 */
export function PokerSpieler({ sicht, sitz, namen, ziehe }: SpielerProps<PokerSicht>) {
  const { sende, fehler, arbeitet } = useZug(ziehe);
  const [halten, setHalten] = useState<boolean[]>(() => sicht.gehalten);
  const [wurfVorher, setWurfVorher] = useState(sicht.wurf);
  // Nach jedem neuen Wurf (oder einem neuen Zug) gilt, was der Server hält.
  if (wurfVorher !== sicht.wurf) {
    setWurfVorher(sicht.wurf);
    setHalten(sicht.gehalten);
  }
  const dran = sicht.dran === sitz;
  const darfHalten = dran && sicht.wurf > 0 && sicht.wurf < sicht.wuerfe;
  const rest = sicht.wuerfe - sicht.wurf;

  function umschalten(i: number) {
    setHalten((h) => h.map((w, j) => (j === i ? !w : w)));
  }

  return (
    <div className={brett.spiel}>
      <Dran dran={sicht.dran} sitz={sitz} namen={namen} />
      {sicht.wurf > 0 && (
        <div className={stil.wurf} role="group" aria-label="Würfel">
          {sicht.wuerfel.map((augen, i) => {
            const gehalten = darfHalten
              ? (halten[i] ?? false)
              : (sicht.gehalten[i] ?? false);
            return (
              <Druckflaeche
                key={i}
                className={stil.wuerfel}
                data-gehalten={gehalten || undefined}
                aria-pressed={darfHalten ? gehalten : undefined}
                aria-label={`Würfel ${i + 1}: ${augen}${gehalten ? ", gehalten" : ""}`}
                disabled={!darfHalten || arbeitet}
                onClick={() => umschalten(i)}
              >
                <Wuerfelbild augen={augen} />
              </Druckflaeche>
            );
          })}
        </div>
      )}
      {dran && (
        <>
          <p className={brett.auftrag}>
            {sicht.wurf === 0
              ? "Würfle los."
              : rest > 0
                ? "Tipp Würfel an, die liegen bleiben sollen - oder trag ein."
                : "Kein Wurf mehr übrig - trag ein."}
          </p>
          <Knopfzeile>
            <Knopf
              auspraegung="primaer"
              disabled={rest === 0}
              arbeitet={arbeitet}
              onClick={() =>
                void sende({
                  art: "wuerfeln",
                  halten: sicht.wurf === 0 ? [false, false, false, false, false] : halten,
                })
              }
            >
              {rest === 0 ? "Keine Würfe mehr" : `Würfeln (noch ${rest})`}
            </Knopf>
          </Knopfzeile>
        </>
      )}
      <p className={brett.fehler} role="alert">
        {fehler}
      </p>
      <Block
        sicht={sicht}
        namen={namen}
        sitz={sitz}
        gesperrt={arbeitet}
        onEintragen={(feld) => void sende({ art: "eintragen", feld })}
      />
    </div>
  );
}
