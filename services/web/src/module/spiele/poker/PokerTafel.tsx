import type { PokerSicht } from "../api";
import brett from "../Brettspiel.module.css";
import type { TafelProps } from "../katalog";
import { Dran } from "../Teile";
import { Block } from "./Block";
import { FELDNAME } from "./poker";
import stil from "./Poker.module.css";
import { Wuerfelbild } from "./Wuerfel";

export function PokerTafel({ sicht, namen }: TafelProps<PokerSicht>) {
  const letzter = sicht.letzter;
  return (
    <div className={stil.tafel}>
      <div className={stil.tafelspalte}>
        <Dran dran={sicht.dran} sitz={null} namen={namen} />
        {sicht.wurf > 0 ? (
          <div
            className={stil.wurf}
            role="img"
            aria-label={`Wurf ${sicht.wurf} von ${sicht.wuerfe}: ${sicht.wuerfel.join(", ")}`}
          >
            {sicht.wuerfel.map((augen, i) => (
              <span
                key={i}
                className={stil.wuerfel}
                data-gehalten={sicht.gehalten[i] || undefined}
              >
                <Wuerfelbild augen={augen} />
              </span>
            ))}
          </div>
        ) : (
          letzter && (
            <p className={brett.auftrag}>
              {namen[letzter[0] - 1]}: {FELDNAME[letzter[1]]} - {letzter[2]} Punkte
            </p>
          )
        )}
        {sicht.wurf > 0 && (
          <p className={brett.auftrag}>
            Wurf {sicht.wurf} von {sicht.wuerfe}
          </p>
        )}
      </div>
      <Block sicht={sicht} namen={namen} />
    </div>
  );
}
