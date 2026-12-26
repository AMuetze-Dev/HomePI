import { useState } from "react";

import type { SteckSicht } from "../api";
import brett from "../Brettspiel.module.css";
import { Feldbrett } from "../Feldbrett";
import type { SpielerProps, TafelProps } from "../katalog";
import { useZug } from "../useZug";
import stil from "./Raetsel.module.css";

const feldname = (x: number, y: number) => `${"abcdefg"[x] ?? "?"}${7 - y}`;

function Brett({
  sicht,
  gewaehlt = null,
  onTipp,
  frei,
}: {
  sicht: SteckSicht;
  gewaehlt?: number | null;
  onTipp?: (i: number) => void;
  frei?: ReadonlySet<number>;
}) {
  const ziele = new Set(gewaehlt === null ? [] : (sicht.spruenge[gewaehlt] ?? []));
  return (
    <Feldbrett
      name="Steckbrett"
      breite={7}
      hoehe={7}
      feldname={feldname}
      brettKlasse={stil.steck}
      feldKlasse={stil.loch}
      onTipp={onTipp}
      frei={frei}
      feld={(i) => ({
        zustand: !sicht.loecher[i] ? "kein Loch" : sicht.stifte[i] ? "Stift" : "frei",
        waehlbar: i in sicht.spruenge,
        gewaehlt: gewaehlt === i,
        daten: {
          loch: sicht.loecher[i],
          stift: sicht.stifte[i],
          gewaehlt: gewaehlt === i,
          ziel: ziele.has(i),
        },
      })}
    />
  );
}

/** Steckbrett: erst den Stift antippen, dann das Loch, in das er springt. */
export function SteckbrettSpieler({ sicht, ziehe }: SpielerProps<SteckSicht>) {
  const { sende, fehler, arbeitet } = useZug(ziehe);
  const [gewaehlt, setGewaehlt] = useState<number | null>(null);
  const ziele = gewaehlt === null ? [] : (sicht.spruenge[gewaehlt] ?? []);
  const springer = Object.keys(sicht.spruenge).map(Number);
  const frei = new Set(arbeitet ? [] : [...springer, ...ziele]);

  async function tippe(i: number) {
    if (gewaehlt !== null && ziele.includes(i)) {
      await sende({ art: "springen", von: gewaehlt, nach: i });
      setGewaehlt(null);
      return;
    }
    setGewaehlt(i === gewaehlt ? null : i);
  }

  return (
    <div className={brett.spiel}>
      <p className={stil.zahl} role="status">
        Noch {sicht.uebrig} Stifte
      </p>
      <p className={brett.auftrag}>
        {gewaehlt === null
          ? "Tipp einen Stift an, der springen kann."
          : "Wohin soll er springen?"}
      </p>
      <Brett
        sicht={sicht}
        gewaehlt={gewaehlt}
        onTipp={(i) => void tippe(i)}
        frei={frei}
      />
      <p className={brett.fehler} role="alert">
        {fehler}
      </p>
    </div>
  );
}

export function SteckbrettTafel({ sicht }: TafelProps<SteckSicht>) {
  return (
    <div className={brett.tafel}>
      <p className={stil.zahl}>Noch {sicht.uebrig} Stifte</p>
      <Brett sicht={sicht} />
    </div>
  );
}
