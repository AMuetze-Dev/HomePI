import { useState } from "react";

import { Knopf } from "../../../ui";
import type { GrenzSicht } from "../api";
import brett from "../Brettspiel.module.css";
import { Farbhand } from "../farbkarten/Farbkarte";
import { kartenname } from "../farbkarten/farbkarten";
import stil from "../farbkarten/Farbkarten.module.css";
import { VerdeckteHand } from "../karten/Hand";
import type { SpielerProps } from "../katalog";
import { Dran } from "../Teile";
import { useZug } from "../useZug";
import { Steine } from "./Steine";

/**
 * Grenzsteine am Handy: Karte wählen, dann den Stein antippen. Steht eine
 * Seite schon fest, kann man den Stein beanspruchen, bevor der andere
 * fertig ist - der Server prüft, ob er es nicht mehr schlagen kann.
 */
export function GrenzSpieler({ sicht, sitz, namen, ziehe }: SpielerProps<GrenzSicht>) {
  const { sende, fehler, arbeitet } = useZug(ziehe);
  const [gewaehlt, setGewaehlt] = useState<string | null>(null);
  const hand = sicht.hand ?? [];
  const dran = sicht.dran === sitz;
  const anderer = sitz === 1 ? 2 : 1;
  const karte = gewaehlt !== null && hand.includes(gewaehlt) ? gewaehlt : null;

  function frei(i: number): boolean {
    const stein = sicht.steine[i];
    if (!stein || !dran || karte === null || arbeitet) return false;
    return stein.besitzer === null && (stein.seiten[sitz - 1]?.length ?? 0) < 3;
  }

  async function lege(stein: number) {
    if (karte !== null && (await sende({ art: "legen", karte, stein })))
      setGewaehlt(null);
  }

  const beweisbar = sicht.beweisbar.flatMap((b, i) => (b ? [i] : []));

  return (
    <div className={brett.spiel}>
      <Dran dran={sicht.dran} sitz={sitz} namen={namen} />
      <VerdeckteHand
        anzahl={sicht.karten[anderer - 1] ?? 0}
        wer={namen[anderer - 1] ?? "Gegenüber"}
      />
      <Steine
        sicht={sicht}
        ich={sitz}
        namen={namen}
        frei={frei}
        onStein={(i) => void lege(i)}
      />
      {sicht.letztes && sicht.letztes[0] !== sitz && (
        <p className={brett.auftrag}>
          {namen[sicht.letztes[0] - 1]} {sicht.letztes[1]}.
        </p>
      )}
      {dran && (
        <p className={brett.auftrag}>
          {karte === null
            ? "Wähle eine Karte, dann den Stein."
            : `${kartenname(karte)} - an welchen Stein?`}
        </p>
      )}
      {beweisbar.length > 0 && (
        <div className={stil.wahl} role="group" aria-label="Beanspruchen">
          {beweisbar.map((i) => (
            <Knopf
              key={i}
              auspraegung="primaer"
              arbeitet={arbeitet}
              onClick={() => void sende({ art: "anspruch", stein: i })}
            >
              Stein {i + 1} beanspruchen
            </Knopf>
          ))}
        </div>
      )}
      <p className={brett.fehler} role="alert">
        {fehler}
      </p>
      {sicht.hand && (
        <Farbhand
          karten={hand}
          gewaehlt={karte}
          frei={new Set(dran && !arbeitet ? hand : [])}
          onTipp={(k) => setGewaehlt(k === karte ? null : k)}
          groesse="lg"
        />
      )}
      <p className={stil.zahl}>Stapel: {sicht.stapel}</p>
    </div>
  );
}
