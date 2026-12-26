import { Knopf, Knopfzeile } from "../../../ui";
import type { WhistSicht } from "../api";
import brett from "../Brettspiel.module.css";
import { Hand, VerdeckteHand } from "../karten/Hand";
import type { SpielerProps, TafelProps } from "../katalog";
import { Dran } from "../Teile";
import { useZug } from "../useZug";
import { Rundenende, Whiststand, Whisttisch } from "./Whisttisch";

/** Whist am Handy: Eine erlaubte Karte antippen legt sie. */
export function WhistSpieler({ sicht, sitz, namen, ziehe }: SpielerProps<WhistSicht>) {
  const { sende, fehler, arbeitet } = useZug(ziehe);
  const frei = new Set(sicht.dran === sitz && !arbeitet ? sicht.spielbar : []);
  const auswertung = sicht.phase === "auswertung";
  // Die anderen in der Reihenfolge, in der sie nach mir legen.
  const andere = [1, 2, 3].map((i) => ((sitz - 1 + i) % 4) + 1);
  return (
    <div className={brett.spiel}>
      <Dran dran={sicht.dran} sitz={sitz} namen={namen} />
      <Whiststand sicht={sicht} namen={namen} />
      {auswertung ? (
        <>
          <Rundenende sicht={sicht} namen={namen} />
          <Knopfzeile>
            <Knopf
              auspraegung="primaer"
              arbeitet={arbeitet}
              onClick={() => void sende({ art: "weiter" })}
            >
              Nächste Runde
            </Knopf>
          </Knopfzeile>
        </>
      ) : (
        <>
          {andere.map((p) => (
            <VerdeckteHand
              key={p}
              anzahl={sicht.karten[p - 1] ?? 0}
              wer={`${namen[p - 1] ?? `Platz ${p}`}${p % 2 === sitz % 2 ? " (Partner)" : ""}`}
            />
          ))}
          <Whisttisch sicht={sicht} sitz={sitz} namen={namen} />
        </>
      )}
      <p className={brett.fehler} role="alert">
        {fehler}
      </p>
      {sicht.hand && !auswertung && (
        <Hand
          karten={sicht.hand}
          frei={frei}
          groesse="lg"
          onTipp={(karte) => void sende({ art: "legen", karte })}
        />
      )}
    </div>
  );
}

export function WhistTafel({ sicht, namen }: TafelProps<WhistSicht>) {
  return (
    <div className={brett.tafel}>
      <Dran dran={sicht.dran} sitz={null} namen={namen} />
      <Whiststand sicht={sicht} namen={namen} />
      {sicht.phase === "auswertung" ? (
        <Rundenende sicht={sicht} namen={namen} />
      ) : (
        <Whisttisch sicht={sicht} sitz={null} namen={namen} groesse="lg" />
      )}
    </div>
  );
}
