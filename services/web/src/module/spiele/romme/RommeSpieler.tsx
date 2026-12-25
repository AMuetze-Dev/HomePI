import { useState } from "react";

import { Knopf, Knopfzeile } from "../../../ui";
import type { RommeSicht } from "../api";
import brett from "../Brettspiel.module.css";
import { Hand, VerdeckteHand } from "../karten/Hand";
import { kartenname } from "../karten/karten";
import { Karte } from "../karten/Karte";
import type { SpielerProps } from "../katalog";
import { Dran } from "../Teile";
import { useZug } from "../useZug";
import { Auslage } from "./Auslage";
import stil from "./Romme.module.css";

/**
 * Rommé am Handy. Karten antippen wählt sie aus; aus der Auswahl wird eine
 * Gruppe zum Auslegen vorgemerkt - so lassen sich für die Erstauslage
 * mehrere Meldungen auf einmal legen. Eine einzelne gewählte Karte lässt
 * sich anlegen oder ablegen.
 */
export function RommeSpieler({ sicht, sitz, namen, ziehe }: SpielerProps<RommeSicht>) {
  const { sende, fehler, arbeitet } = useZug(ziehe);
  const [wahl, setWahl] = useState<string[]>([]);
  const [gruppen, setGruppen] = useState<string[][]>([]);
  const hand = sicht.hand ?? [];
  const vorgemerkt = new Set(gruppen.flat());
  const offen = hand.filter((k) => !vorgemerkt.has(k));
  const gewaehlt = wahl.filter((k) => offen.includes(k));
  const dran = sicht.dran === sitz;
  const handeln = dran && sicht.schritt === "handeln";
  const draussen = sicht.draussen[sitz - 1] ?? false;
  const anderer = sitz === 1 ? 2 : 1;
  const einzeln = gewaehlt.length === 1 ? (gewaehlt[0] ?? null) : null;
  const letztes = sicht.letztes;

  function tippe(karte: string) {
    setWahl((w) => (w.includes(karte) ? w.filter((k) => k !== karte) : [...w, karte]));
  }

  async function tu(zug: Parameters<typeof sende>[0], danach?: () => void) {
    if (await sende(zug)) {
      setWahl([]);
      danach?.();
    }
  }

  return (
    <div className={brett.spiel}>
      <Dran dran={sicht.dran} sitz={sitz} namen={namen} />
      <VerdeckteHand
        anzahl={sicht.karten[anderer - 1] ?? 0}
        wer={`${namen[anderer - 1] ?? "Gegenüber"}${sicht.draussen[anderer - 1] ? " (draußen)" : ""}`}
      />
      {letztes && letztes[0] !== sitz && (
        <p className={brett.auftrag}>
          {namen[letztes[0] - 1]} {letztes[1]}.
        </p>
      )}
      <Auslage
        sicht={sicht}
        gesperrt={arbeitet}
        anlegen={
          handeln && draussen && einzeln
            ? (an) => void tu({ art: "anlegen", karte: einzeln, an })
            : undefined
        }
      />
      {dran && sicht.schritt === "ziehen" && (
        <Knopfzeile>
          <Knopf
            auspraegung="primaer"
            arbeitet={arbeitet}
            onClick={() => void tu({ art: "ziehen", von: "stapel" })}
          >
            Vom Stapel ziehen
          </Knopf>
          {sicht.ablage && (
            <Knopf
              disabled={arbeitet}
              onClick={() => void tu({ art: "ziehen", von: "ablage" })}
            >
              {kartenname(sicht.ablage)} nehmen
            </Knopf>
          )}
        </Knopfzeile>
      )}
      {handeln && (
        <>
          <p className={brett.auftrag}>
            {draussen
              ? "Auslegen, anlegen - und zum Schluss eine Karte ablegen."
              : `Erstes Auslegen: zusammen mindestens ${sicht.erstauslage} Punkte. Oder gleich ablegen.`}
          </p>
          {gruppen.length > 0 && (
            <ul className={stil.plan} aria-label="Zum Auslegen vorgemerkt">
              {gruppen.map((g, i) => (
                <li key={i} className={stil.meldung}>
                  <span className={stil.reihe}>
                    {g.map((k) => (
                      <Karte key={k} karte={k} groesse="sm" />
                    ))}
                  </span>
                  <Knopf
                    auspraegung="leise"
                    groesse="sm"
                    onClick={() => setGruppen((alt) => alt.filter((_, j) => j !== i))}
                  >
                    Zurück auf die Hand
                  </Knopf>
                </li>
              ))}
            </ul>
          )}
          <Knopfzeile>
            <Knopf
              disabled={gewaehlt.length < 3}
              onClick={() => {
                setGruppen((alt) => [...alt, gewaehlt]);
                setWahl([]);
              }}
            >
              Als Gruppe vormerken
            </Knopf>
            <Knopf
              auspraegung="primaer"
              disabled={gruppen.length === 0}
              arbeitet={arbeitet}
              onClick={() =>
                void tu({ art: "auslegen", meldungen: gruppen }, () => setGruppen([]))
              }
            >
              {gruppen.length === 0
                ? "Auslegen"
                : gruppen.length === 1
                  ? "1 Gruppe auslegen"
                  : `${gruppen.length} Gruppen auslegen`}
            </Knopf>
            <Knopf
              disabled={einzeln === null || arbeitet}
              onClick={() => einzeln && void tu({ art: "ablegen", karte: einzeln })}
            >
              {einzeln
                ? `${kartenname(einzeln)} ablegen`
                : "Eine Karte zum Ablegen wählen"}
            </Knopf>
          </Knopfzeile>
        </>
      )}
      <p className={brett.fehler} role="alert">
        {fehler}
      </p>
      <Hand
        karten={offen}
        gewaehlt={new Set(gewaehlt)}
        frei={new Set(handeln && !arbeitet ? offen : [])}
        onTipp={tippe}
      />
    </div>
  );
}
