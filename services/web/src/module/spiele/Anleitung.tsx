import { useState } from "react";

import { Dialog, Zeichenknopf } from "../../ui";
import { BILDANLEITUNG } from "./anleitung/bildanleitung";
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
  const bilder = BILDANLEITUNG[spiel.kennung];
  return (
    <>
      <Zeichenknopf
        zeichen="info"
        groesse="sm"
        beschriftung={`Spielanleitung: ${spiel.titel}`}
        onClick={() => setOffen(true)}
      />
      <Dialog
        titel={spiel.titel}
        offen={offen}
        onSchliessen={() => setOffen(false)}
        breit={bilder !== undefined}
      >
        <div className={stil.anleitung}>
          <p className={stil.ziel}>{spiel.ziel}</p>
          <ol className={stil.ablauf}>
            {spiel.ablauf.map((schritt) => (
              <li key={schritt}>{schritt}</li>
            ))}
          </ol>
          {bilder && (
            <section className={stil.bilder} aria-labelledby={`bilder-${spiel.kennung}`}>
              <h3 id={`bilder-${spiel.kennung}`} className={stil.bilderTitel}>
                In Bildern
              </h3>
              {bilder.map((schritt) => (
                <figure key={schritt.titel} className={stil.bildschritt}>
                  {schritt.bild}
                  <figcaption>
                    <strong>{schritt.titel}</strong> {schritt.text}
                  </figcaption>
                </figure>
              ))}
            </section>
          )}
        </div>
      </Dialog>
    </>
  );
}
