import { useState } from "react";

import { Knopf, Knopfzeile } from "../../../ui";
import type { MauSicht } from "../api";
import brett from "../Brettspiel.module.css";
import { Hand, VerdeckteHand } from "../karten/Hand";
import { FARBNAME, SYMBOL, rang } from "../karten/karten";
import stil from "../karten/Karten.module.css";
import type { SpielerProps } from "../katalog";
import { Dran } from "../Teile";
import { useZug } from "../useZug";
import { MauTisch } from "./MauTisch";

const FARBEN = ["kreuz", "pik", "herz", "karo"];

/**
 * Mau-Mau am Handy: Eine passende Karte antippen legt sie; ein Bube fragt
 * erst nach der Wunschfarbe.
 */
export function MauSpieler({ sicht, sitz, namen, ziehe }: SpielerProps<MauSicht>) {
  const { sende, fehler, arbeitet } = useZug(ziehe);
  const [bube, setBube] = useState<string | null>(null);
  const dran = sicht.dran === sitz;
  const anderer = sitz === 1 ? 2 : 1;
  const frei = new Set(dran && !arbeitet ? sicht.spielbar : []);
  const letztes = sicht.letztes;

  async function legen(karte: string) {
    if (rang(karte) === "B") {
      setBube(karte);
      return;
    }
    await sende({ art: "legen", karte });
  }

  async function wuensche(farbe: string) {
    if (bube === null) return;
    if (await sende({ art: "legen", karte: bube, wunsch: farbe })) setBube(null);
  }

  return (
    <div className={brett.spiel}>
      <Dran dran={sicht.dran} sitz={sitz} namen={namen} />
      <VerdeckteHand
        anzahl={sicht.karten[anderer - 1] ?? 0}
        wer={namen[anderer - 1] ?? "Gegenüber"}
      />
      <MauTisch sicht={sicht} />
      {letztes && letztes[0] !== sitz && (
        <p className={brett.auftrag}>
          {namen[letztes[0] - 1]} {letztes[1]}.
        </p>
      )}
      {bube !== null ? (
        <div className={stil.zeile} role="group" aria-label="Wunschfarbe">
          {FARBEN.map((f) => (
            <Knopf key={f} disabled={arbeitet} onClick={() => void wuensche(f)}>
              {SYMBOL[f]} {FARBNAME[f]}
            </Knopf>
          ))}
          <Knopf auspraegung="leise" onClick={() => setBube(null)}>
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
            ) : sicht.gezogen ? (
              <Knopf arbeitet={arbeitet} onClick={() => void sende({ art: "weiter" })}>
                Weitergeben
              </Knopf>
            ) : (
              <Knopf arbeitet={arbeitet} onClick={() => void sende({ art: "ziehen" })}>
                Karte ziehen
              </Knopf>
            )}
          </Knopfzeile>
        )
      )}
      <p className={brett.fehler} role="alert">
        {fehler}
      </p>
      {sicht.hand && (
        <Hand
          karten={sicht.hand}
          frei={frei}
          onTipp={(k) => void legen(k)}
          groesse="lg"
        />
      )}
    </div>
  );
}
