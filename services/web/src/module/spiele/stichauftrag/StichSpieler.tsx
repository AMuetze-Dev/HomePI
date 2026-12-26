import { useState } from "react";

import { Knopf, Knopfzeile } from "../../../ui";
import type { StichSicht } from "../api";
import brett from "../Brettspiel.module.css";
import { Farbhand } from "../farbkarten/Farbkarte";
import { farbeVon } from "../farbkarten/farbkarten";
import stil from "../farbkarten/Farbkarten.module.css";
import type { SpielerProps } from "../katalog";
import { Dran } from "../Teile";
import { useZug } from "../useZug";
import { Auftraege, StichMitte } from "./StichTeile";

const STUFEN = [1, 2, 3, 4, 5, 6];

/**
 * Stichauftrag am Handy: erst festlegen, wie viele Aufträge, dann sie
 * verteilen, dann Stiche spielen. Reden über die Karten ist verboten -
 * einmal pro Partie darf man eine Karte melden.
 */
export function StichSpieler({ sicht, sitz, namen, ziehe }: SpielerProps<StichSicht>) {
  const { sende, fehler, arbeitet } = useZug(ziehe);
  const [melden, setMelden] = useState(false);
  const dran = sicht.dran === sitz;
  const hand = sicht.hand ?? [];
  const gemeldet = sicht.meldungen[sitz - 1] !== null;
  const kannMelden =
    sicht.phase === "spiel" &&
    !gemeldet &&
    sicht.stich.length === 0 &&
    sicht.dran !== null;
  const meldbar = new Set(melden ? hand.filter((k) => farbeVon(k) !== "rakete") : []);
  const frei = melden
    ? meldbar
    : new Set(dran && !arbeitet && sicht.phase === "spiel" ? sicht.spielbar : []);

  async function tippe(karte: string) {
    if (melden) {
      if (await sende({ art: "melden", karte })) setMelden(false);
    } else await sende({ art: "legen", karte });
  }

  return (
    <div className={brett.spiel}>
      <Dran dran={sicht.dran} sitz={sitz} namen={namen} />

      {sicht.phase === "stufe" && (
        <>
          <p className={brett.auftrag}>
            Wie viele Aufträge wollt ihr schaffen? Einer von euch wählt.
          </p>
          <div className={stil.wahl} role="group" aria-label="Wie viele Aufträge">
            {STUFEN.map((n) => (
              <Knopf
                key={n}
                disabled={arbeitet}
                onClick={() => void sende({ art: "stufe", anzahl: n })}
              >
                {n}
              </Knopf>
            ))}
          </div>
        </>
      )}

      {sicht.phase === "auftraege" && (
        <>
          <p className={brett.auftrag}>
            {dran
              ? "Nimm einen Auftrag - diese Karte musst du in einem Stich gewinnen."
              : `${namen[(sicht.dran ?? 1) - 1]} nimmt einen Auftrag …`}
          </p>
          <Farbhand
            karten={sicht.angebot}
            name="Angebot"
            frei={new Set(dran && !arbeitet ? sicht.angebot : [])}
            onTipp={(k) => void sende({ art: "nehmen", karte: k })}
          />
        </>
      )}

      <Auftraege sicht={sicht} ich={sitz} namen={namen} />
      {sicht.phase === "spiel" && <StichMitte sicht={sicht} ich={sitz} namen={namen} />}
      {sicht.letztes && sicht.letztes[0] !== sitz && (
        <p className={brett.auftrag}>
          {namen[sicht.letztes[0] - 1]} {sicht.letztes[1]}.
        </p>
      )}

      {kannMelden && (
        <Knopfzeile>
          <Knopf
            auspraegung={melden ? "primaer" : "sekundaer"}
            aria-pressed={melden}
            onClick={() => setMelden(!melden)}
          >
            {melden ? "Welche Karte melden? (abbrechen)" : "Eine Karte melden"}
          </Knopf>
        </Knopfzeile>
      )}
      {melden && (
        <p className={brett.auftrag}>
          Tipp eine Karte an. Der Server sagt dazu, ob sie deine höchste, niedrigste oder
          einzige ihrer Farbe ist - Raketen werden nicht gemeldet.
        </p>
      )}

      <p className={brett.fehler} role="alert">
        {fehler}
      </p>
      {sicht.hand && sicht.phase !== "stufe" && (
        <Farbhand karten={hand} frei={frei} onTipp={(k) => void tippe(k)} groesse="lg" />
      )}
      {sicht.hand && sicht.phase === "stufe" && <Farbhand karten={hand} />}
    </div>
  );
}
