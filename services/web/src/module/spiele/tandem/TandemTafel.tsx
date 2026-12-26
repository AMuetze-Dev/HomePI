import type { TandemSicht } from "../api";
import type { TafelProps } from "../katalog";
import { Schachbrett } from "../schach/Schachbrett";
import schach from "../schach/Schach.module.css";
import { Dran } from "../Teile";
import stil from "./Tandem.module.css";
import { Reserve } from "./Reserve";
import { brettname, dranAn } from "./tandem";

/** Die Tafel: beide Bretter nebeneinander, unter jedem wer spielt und was er in der Hand hat. */
export function TandemTafel({ sicht, namen }: TafelProps<TandemSicht>) {
  const name = (p: number) => namen[p - 1] ?? `Platz ${p}`;
  return (
    <div className={stil.tafel} data-tafel>
      {sicht.bretter.map((brett, i) => (
        <section key={i} className={stil.seite} aria-label={brettname(i)}>
          <p className={stil.titel}>
            {brettname(i)}: {name(brett.weiss)} (Weiß) gegen {name(brett.schwarz)}{" "}
            (Schwarz)
          </p>
          <Schachbrett sicht={brett} name={brettname(i)} weissUnten />
          <Dran dran={dranAn(sicht, brett)} sitz={null} namen={namen} />
          {dranAn(sicht, brett) !== null && brett.schach && (
            <p className={schach.schach}>Schach!</p>
          )}
          <Reserve
            codes={sicht.reserven[brett.weiss - 1] ?? []}
            wer={name(brett.weiss)}
          />
          <Reserve
            codes={sicht.reserven[brett.schwarz - 1] ?? []}
            wer={name(brett.schwarz)}
          />
        </section>
      ))}
    </div>
  );
}
