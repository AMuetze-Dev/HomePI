import { useState } from "react";

import { Knopf, Knopfzeile } from "../../../ui";
import type { BuntSicht, Zug } from "../api";
import brett from "../Brettspiel.module.css";
import { Farbhand } from "../farbkarten/Farbkarte";
import { FARBNAME, FARBZEICHEN, farbeVon, kartenname } from "../farbkarten/farbkarten";
import stil from "../farbkarten/Farbkarten.module.css";
import { VerdeckteHand } from "../karten/Hand";
import type { SpielerProps } from "../katalog";
import { Dran } from "../Teile";
import { useZug } from "../useZug";
import { BuntTisch } from "./BuntTisch";

const FARBEN = ["rot", "gelb", "gruen", "blau"];

/**
 * Kunterbunt am Handy: Eine passende Karte antippen legt sie, eine bunte
 * fragt erst nach der Farbe. Wer mit der vorletzten Karte legt, ruft
 * „Letzte!“ gleich mit - vergisst er es, kann der andere ihn erwischen.
 */
export function BuntSpieler({ sicht, sitz, namen, ziehe }: SpielerProps<BuntSicht>) {
  const { sende, fehler, arbeitet } = useZug(ziehe);
  const [bunt, setBunt] = useState<string | null>(null);
  const [ruf, setRuf] = useState(false);
  const hand = sicht.hand ?? [];
  const dran = sicht.dran === sitz;
  const viele = sicht.karten.length;
  // Die anderen in der Reihenfolge, in der sie nach mir legen.
  const andere = Array.from({ length: viele - 1 }, (_, i) => ((sitz + i) % viele) + 1);
  const gegner = (p: number) => viele === 2 || p % 2 !== sitz % 2;
  const erwischt = andere.find(
    (p) => gegner(p) && sicht.karten[p - 1] === 1 && !sicht.gerufen[p - 1],
  );
  const frei = new Set(dran && !arbeitet && bunt === null ? sicht.spielbar : []);
  const gerufen = sicht.gerufen[sitz - 1] ?? false;
  const vorletzte = dran && hand.length === 2;

  async function lege(karte: string, wunsch?: string) {
    const zug: Zug = { art: "legen", karte };
    if (wunsch) zug.wunsch = wunsch;
    if (vorletzte && ruf) zug.ruf = true;
    if (await sende(zug)) {
      setBunt(null);
      setRuf(false);
    }
  }

  function tippe(karte: string) {
    if (farbeVon(karte) === "bunt") setBunt(karte);
    else void lege(karte);
  }

  return (
    <div className={brett.spiel}>
      <Dran dran={sicht.dran} sitz={sitz} namen={namen} />
      {andere.map((p) => (
        <VerdeckteHand
          key={p}
          anzahl={sicht.karten[p - 1] ?? 0}
          wer={
            (namen[p - 1] ?? (viele === 2 ? "Gegenüber" : `Platz ${p}`)) +
            (viele > 2 && !gegner(p) ? " (dein Team)" : "")
          }
        />
      ))}
      <BuntTisch sicht={sicht} />
      {sicht.letztes && sicht.letztes[0] !== sitz && (
        <p className={brett.auftrag}>
          {namen[sicht.letztes[0] - 1]} {sicht.letztes[1]}.
        </p>
      )}
      {sicht.gezogen && (
        <p className={brett.auftrag}>
          Gezogen: {kartenname(sicht.gezogen)} - legen oder weitergeben.
        </p>
      )}

      {sicht.erwischbar && (
        <Knopf
          auspraegung="primaer"
          arbeitet={arbeitet}
          onClick={() => void sende({ art: "erwischt" })}
        >
          Erwischt! {erwischt ? namen[erwischt - 1] : "Jemand"} hat nicht gerufen
        </Knopf>
      )}
      {hand.length === 1 && !gerufen && sicht.dran !== null && (
        <Knopf
          auspraegung="primaer"
          arbeitet={arbeitet}
          onClick={() => void sende({ art: "ruf" })}
        >
          „Letzte!“ rufen
        </Knopf>
      )}

      {bunt !== null ? (
        <div
          className={stil.wahl}
          role="group"
          aria-label="Welche Farbe wünschst du dir?"
        >
          {FARBEN.map((f) => (
            <Knopf key={f} disabled={arbeitet} onClick={() => void lege(bunt, f)}>
              {FARBZEICHEN[f]} {FARBNAME[f]}
            </Knopf>
          ))}
          <Knopf auspraegung="leise" onClick={() => setBunt(null)}>
            Doch nicht
          </Knopf>
        </div>
      ) : (
        dran && (
          <Knopfzeile>
            {sicht.strafe > 0 ? (
              <Knopf
                auspraegung="primaer"
                arbeitet={arbeitet}
                onClick={() => void sende({ art: "ziehen" })}
              >
                {sicht.strafe} Karten ziehen
              </Knopf>
            ) : sicht.hat_gezogen ? (
              <Knopf arbeitet={arbeitet} onClick={() => void sende({ art: "weiter" })}>
                Weitergeben
              </Knopf>
            ) : (
              <Knopf arbeitet={arbeitet} onClick={() => void sende({ art: "ziehen" })}>
                Karte ziehen
              </Knopf>
            )}
            {vorletzte && (
              <Knopf
                auspraegung={ruf ? "primaer" : "sekundaer"}
                aria-pressed={ruf}
                onClick={() => setRuf(!ruf)}
              >
                {ruf ? "„Letzte!“ wird gerufen" : "„Letzte!“ mitrufen"}
              </Knopf>
            )}
          </Knopfzeile>
        )
      )}
      <p className={brett.fehler} role="alert">
        {fehler}
      </p>
      {sicht.hand && <Farbhand karten={hand} frei={frei} onTipp={tippe} groesse="lg" />}
    </div>
  );
}
