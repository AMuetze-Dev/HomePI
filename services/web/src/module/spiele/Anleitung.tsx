import { useState } from "react";

import { Dialog, Zeichenknopf } from "../../ui";
import type { SpielInfo } from "./api";
import stil from "./Spiele.module.css";

/**
 * Das i neben einem Spiel: worum es geht und wie ein Zug aussieht. Nicht
 * jeder kennt Kalaha oder Sechsundsechzig - die Anleitung kommt mit dem
 * Katalog vom Server, damit sie neben den Regeln steht, die sie erklärt.
 */
export function Anleitung({ spiel }: { spiel: SpielInfo | undefined }) {
  const [offen, setOffen] = useState(false);
  if (!spiel) return null;
  return (
    <>
      <Zeichenknopf
        zeichen="info"
        groesse="sm"
        beschriftung={`Spielanleitung: ${spiel.titel}`}
        onClick={() => setOffen(true)}
      />
      <Dialog titel={spiel.titel} offen={offen} onSchliessen={() => setOffen(false)}>
        <div className={stil.anleitung}>
          <p className={stil.ziel}>{spiel.ziel}</p>
          <ol className={stil.ablauf}>
            {spiel.ablauf.map((schritt) => (
              <li key={schritt}>{schritt}</li>
            ))}
          </ol>
        </div>
      </Dialog>
    </>
  );
}
