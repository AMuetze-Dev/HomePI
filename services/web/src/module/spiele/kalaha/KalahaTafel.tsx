import type { KalahaSicht } from "../api";
import stil from "../Brettspiel.module.css";
import type { TafelProps } from "../katalog";
import { Dran } from "../Teile";
import { Kalahabrett } from "./Kalahabrett";

export function KalahaTafel({ sicht, namen }: TafelProps<KalahaSicht>) {
  const wer = sicht.letzter?.[0] ?? null;
  return (
    <div className={stil.tafel}>
      <Dran dran={sicht.dran} sitz={null} namen={namen} />
      {wer !== null && sicht.gefangen > 0 && (
        <p className={stil.auftrag}>
          {namen[wer - 1]} fängt {sicht.gefangen} Steine.
        </p>
      )}
      <Kalahabrett sicht={sicht} sitz={null} namen={namen} />
    </div>
  );
}
