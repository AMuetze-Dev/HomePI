import { useState } from "react";

import { Knopf, Knopfzeile } from "../../../ui";
import type { SchwimmSicht } from "../api";
import brett from "../Brettspiel.module.css";
import { Hand, VerdeckteHand } from "../karten/Hand";
import { kartenname } from "../karten/karten";
import type { SpielerProps } from "../katalog";
import { Dran } from "../Teile";
import { useZug } from "../useZug";
import { Auswertung, Leben } from "./Teile";
import { zahl } from "./zahl";

/**
 * Schwimmen am Handy: je eine Karte aus Hand und Mitte wählen und tauschen
 * - oder alle, schieben, klopfen.
 */
export function SchwimmSpieler({
  sicht,
  sitz,
  namen,
  ziehe,
}: SpielerProps<SchwimmSicht>) {
  const { sende, fehler, arbeitet } = useZug(ziehe);
  const [aus, setAus] = useState<string | null>(null);
  const [ein, setEin] = useState<string | null>(null);
  const hand = sicht.haende[sitz - 1] ?? [];
  const anderer = sitz === 1 ? 2 : 1;
  const dran = sicht.dran === sitz;
  const meinAus = aus !== null && hand.includes(aus) ? aus : null;
  const meinEin = ein !== null && sicht.mitte.includes(ein) ? ein : null;
  const letztes = sicht.letztes;

  async function tu(zug: Parameters<typeof sende>[0]) {
    if (await sende(zug)) {
      setAus(null);
      setEin(null);
    }
  }

  if (sicht.phase === "auswertung") {
    return (
      <div className={brett.spiel}>
        <Leben sicht={sicht} sitz={sitz} namen={namen} />
        <Auswertung sicht={sicht} sitz={sitz} namen={namen} />
        <Knopfzeile>
          <Knopf
            auspraegung="primaer"
            arbeitet={arbeitet}
            onClick={() => void tu({ art: "weiter" })}
          >
            Nächste Runde
          </Knopf>
        </Knopfzeile>
        <p className={brett.fehler} role="alert">
          {fehler}
        </p>
      </div>
    );
  }

  return (
    <div className={brett.spiel}>
      <Dran dran={sicht.dran} sitz={sitz} namen={namen} />
      <Leben sicht={sicht} sitz={sitz} namen={namen} />
      <VerdeckteHand anzahl={3} wer={namen[anderer - 1] ?? "Gegenüber"} />
      {sicht.geklopft !== null && (
        <p className={brett.auftrag} role="status">
          {sicht.geklopft === sitz
            ? "Du hast geklopft."
            : `${namen[sicht.geklopft - 1]} hat geklopft - dein letzter Zug.`}
        </p>
      )}
      {letztes && letztes[0] !== sitz && sicht.geklopft === null && (
        <p className={brett.auftrag}>
          {namen[letztes[0] - 1]} {letztes[1]}.
        </p>
      )}
      <Hand
        karten={sicht.mitte}
        name="Mitte"
        groesse="lg"
        gewaehlt={new Set(meinEin ? [meinEin] : [])}
        frei={new Set(dran && !arbeitet ? sicht.mitte : [])}
        onTipp={(k) => setEin(k === meinEin ? null : k)}
      />
      {dran && (
        <Knopfzeile>
          <Knopf
            auspraegung="primaer"
            disabled={meinAus === null || meinEin === null}
            arbeitet={arbeitet}
            onClick={() => void tu({ art: "tauschen", hand: meinAus, mitte: meinEin })}
          >
            {meinAus && meinEin
              ? `${kartenname(meinAus)} gegen ${kartenname(meinEin)}`
              : "Je eine Karte wählen"}
          </Knopf>
          <Knopf disabled={arbeitet} onClick={() => void tu({ art: "alle" })}>
            Alle tauschen
          </Knopf>
          <Knopf disabled={arbeitet} onClick={() => void tu({ art: "schieben" })}>
            Schieben
          </Knopf>
          {sicht.geklopft === null && (
            <Knopf disabled={arbeitet} onClick={() => void tu({ art: "klopfen" })}>
              Klopfen
            </Knopf>
          )}
        </Knopfzeile>
      )}
      <p className={brett.fehler} role="alert">
        {fehler}
      </p>
      <p className={brett.auftrag}>Deine Hand zählt {zahl(sicht.werte[sitz - 1])}</p>
      <Hand
        karten={hand}
        groesse="lg"
        gewaehlt={new Set(meinAus ? [meinAus] : [])}
        frei={new Set(dran && !arbeitet ? hand : [])}
        onTipp={(k) => setAus(k === meinAus ? null : k)}
      />
    </div>
  );
}
