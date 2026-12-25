import { Knopf, Knopfzeile } from "../../../ui";
import type { SechsSicht } from "../api";
import brett from "../Brettspiel.module.css";
import { Hand, VerdeckteHand } from "../karten/Hand";
import type { SpielerProps } from "../katalog";
import { Dran } from "../Teile";
import { useZug } from "../useZug";
import { Rundenende, Sechsstand, Sechstisch } from "./Sechstisch";

/** Sechsundsechzig am Handy: Eine erlaubte Karte antippen legt sie. */
export function SechsSpieler({ sicht, sitz, namen, ziehe }: SpielerProps<SechsSicht>) {
  const { sende, fehler, arbeitet } = useZug(ziehe);
  const anderer = sitz === 1 ? 2 : 1;
  const dran = sicht.dran === sitz;
  const frei = new Set(dran && !arbeitet ? sicht.spielbar : []);
  const auswertung = sicht.phase === "auswertung";

  return (
    <div className={brett.spiel}>
      <Dran dran={sicht.dran} sitz={sitz} namen={namen} />
      <Sechsstand sicht={sicht} sitz={sitz} namen={namen} />
      {auswertung ? (
        <>
          <Rundenende sicht={sicht} sitz={sitz} namen={namen} />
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
          <VerdeckteHand
            anzahl={sicht.karten[anderer - 1] ?? 0}
            wer={namen[anderer - 1] ?? "Gegenüber"}
          />
          <Sechstisch sicht={sicht} sitz={sitz} namen={namen} />
          {dran && sicht.darf_tauschen && (
            <Knopfzeile>
              <Knopf disabled={arbeitet} onClick={() => void sende({ art: "tauschen" })}>
                Trumpf-Neun gegen die offene Karte tauschen
              </Knopf>
            </Knopfzeile>
          )}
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
