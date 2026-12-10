import { useState } from "react";

import type { Produkt } from "./api";
import stil from "./Bestellungen.module.css";
import { Fenster } from "./Fenster";
import { Taste } from "./Taste";
import { mengeAus, mengeText } from "./zahl";

const ZIFFERN = ["1", "2", "3", "4", "5", "6", "7", "8", "9", ",", "0"];

/** Eigene große Ziffern statt der Bildschirmtastatur: Die ist für eine
 *  unsichere Hand zu klein und verdeckt die halbe Liste. */
export function Ziffernfeld({
  produkt,
  onFertig,
  onAbbrechen,
}: {
  produkt: Produkt;
  onFertig: (menge: number) => void;
  onAbbrechen: () => void;
}) {
  const [wert, setWert] = useState(mengeText(produkt.menge));
  // Die erste Ziffer ersetzt die alte Menge, statt sich anzuhängen.
  const [frisch, setFrisch] = useState(true);

  function tippe(zeichen: string) {
    const bisher = frisch ? "" : wert;
    const neu =
      (bisher === "0" && zeichen !== "," ? "" : bisher || (zeichen === "," ? "0" : "")) +
      zeichen;
    if (!/^\d{1,4}(,\d{0,2})?$/.test(neu)) return;
    setWert(neu);
    setFrisch(false);
  }

  function loesche() {
    setWert(wert.slice(0, -1) || "0");
    setFrisch(false);
  }

  return (
    <Fenster
      titel={[produkt.name, produkt.packung].filter(Boolean).join(" · ")}
      schliessen={onAbbrechen}
    >
      <div className={stil.ziffernfeld}>
        <output className={stil.anzeige} aria-label="Menge">
          {wert}
        </output>
        <div className={stil.ziffern}>
          {ZIFFERN.map((z) => (
            <Taste
              key={z}
              zaehlt
              taste={`ziffer:${z}`}
              aria-label={z === "," ? "Komma" : undefined}
              onClick={() => tippe(z)}
            >
              {z}
            </Taste>
          ))}
          <Taste
            zaehlt
            taste="ziffer:weg"
            aria-label="Letzte Ziffer löschen"
            onClick={loesche}
          >
            ⌫
          </Taste>
        </div>
        <div className={stil.antworten}>
          <Taste taste="abbrechen" onClick={onAbbrechen}>
            Abbrechen
          </Taste>
          <Taste taste="fertig" art="haupt" onClick={() => onFertig(mengeAus(wert))}>
            Fertig
          </Taste>
        </div>
      </div>
    </Fenster>
  );
}
