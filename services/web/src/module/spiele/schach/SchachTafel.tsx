import type { SchachSicht } from "../api";
import type { TafelProps } from "../katalog";
import { Dran } from "../Teile";
import { Schachbrett } from "./Schachbrett";
import stil from "./Schach.module.css";
import { Geschlagen, Zugliste } from "./Teile";

/** Die Tafel: das Brett groß, Weiß unten, daneben wer spielt und was geschah. */
export function SchachTafel({ sicht, namen }: TafelProps<SchachSicht>) {
  const name = (sitz: number) => namen[sitz - 1] ?? `Spieler ${sitz}`;
  const schwarz = 3 - sicht.weiss;
  return (
    <div className={stil.tafel} data-tafel>
      <Schachbrett sicht={sicht} weissUnten />
      <div className={stil.seite}>
        <Dran dran={sicht.dran} sitz={null} namen={namen} />
        {sicht.dran !== null && sicht.schach && <p className={stil.schach}>Schach!</p>}
        <p className={stil.farbe}>{name(sicht.weiss)} spielt Weiß</p>
        <p className={stil.farbe}>{name(schwarz)} spielt Schwarz</p>
        {sicht.dran !== null && sicht.remis_angeboten !== null && (
          <p className={stil.leise}>{name(sicht.remis_angeboten)} bietet Remis an.</p>
        )}
        <Geschlagen figuren={sicht.geschlagen} />
        {sicht.notation.length > 0 && (
          <Zugliste notation={sicht.notation} hoechstens={12} />
        )}
      </div>
    </div>
  );
}
