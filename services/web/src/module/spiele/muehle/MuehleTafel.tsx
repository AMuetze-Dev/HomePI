import type { MuehleSicht } from "../api";
import type { TafelProps } from "../katalog";
import { Dran } from "../Teile";
import stil from "./Muehle.module.css";
import { Muehlebrett } from "./Muehlebrett";
import { Steinstand } from "./Steinstand";

export function MuehleTafel({ sicht, namen }: TafelProps<MuehleSicht>) {
  const wer =
    sicht.dran !== null ? (namen[sicht.dran - 1] ?? `Spieler ${sicht.dran}`) : null;
  return (
    <div className={stil.tafel} data-tafel>
      <Muehlebrett sicht={sicht} sitz={null} namen={namen} />
      <div className={stil.seite}>
        <Dran dran={sicht.dran} sitz={null} namen={namen} />
        {sicht.muss_schlagen && wer && (
          <p className={stil.auftrag}>Mühle! {wer} nimmt einen Stein.</p>
        )}
        <Steinstand sicht={sicht} namen={namen} />
      </div>
    </div>
  );
}
