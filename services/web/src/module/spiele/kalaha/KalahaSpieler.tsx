import type { KalahaSicht } from "../api";
import stil from "../Brettspiel.module.css";
import type { SpielerProps } from "../katalog";
import { Dran } from "../Teile";
import { useZug } from "../useZug";
import { Kalahabrett } from "./Kalahabrett";

/** Kalaha am Handy: eine eigene Mulde antippen, der Server sät. */
export function KalahaSpieler({ sicht, sitz, namen, ziehe }: SpielerProps<KalahaSicht>) {
  const { sende, fehler, arbeitet } = useZug(ziehe);
  const wer = sicht.letzter?.[0] ?? null;
  const satz =
    sicht.dran !== null && sicht.nochmal && wer !== null
      ? wer === sitz
        ? "Im Speicher gelandet - nochmal!"
        : `${namen[wer - 1] ?? "Dein Gegenüber"} ist im Speicher gelandet und nochmal dran.`
      : sicht.gefangen > 0 && wer !== null
        ? wer === sitz
          ? `Gefangen: ${sicht.gefangen} Steine von gegenüber.`
          : `${namen[wer - 1] ?? "Dein Gegenüber"} hat dir ${sicht.gefangen} Steine weggefangen.`
        : null;
  return (
    <div className={stil.spiel}>
      <Dran dran={sicht.dran} sitz={sitz} namen={namen} />
      {satz && <p className={stil.auftrag}>{satz}</p>}
      <Kalahabrett
        sicht={sicht}
        sitz={sitz}
        namen={namen}
        gesperrt={arbeitet || sicht.dran !== sitz}
        onMulde={(mulde) => void sende({ art: "mulde", mulde })}
      />
      <p className={stil.fehler} role="alert">
        {fehler}
      </p>
    </div>
  );
}
