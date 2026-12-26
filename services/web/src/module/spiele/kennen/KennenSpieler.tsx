import { useState } from "react";

import { Druckflaeche, Knopf, Knopfzeile } from "../../../ui";
import type { KennenSicht } from "../api";
import brett from "../Brettspiel.module.css";
import type { SpielerProps } from "../katalog";
import { useZug } from "../useZug";
import { Aufgedeckt, Punkte } from "./Teile";
import stil from "./Kennen.module.css";

function Wahl({
  name,
  optionen,
  gewaehlt,
  onWahl,
}: {
  name: string;
  optionen: string[];
  gewaehlt: number | null;
  onWahl: (i: number) => void;
}) {
  return (
    <fieldset className={stil.wahl}>
      <legend className={stil.legende}>{name}</legend>
      {optionen.map((o, i) => (
        <Druckflaeche
          key={o}
          className={stil.option}
          aria-pressed={gewaehlt === i}
          onClick={() => onWahl(i)}
        >
          {o}
        </Druckflaeche>
      ))}
    </fieldset>
  );
}

/** Für sich antworten, den anderen tippen - dann aufdecken. */
export function KennenSpieler({ sicht, sitz, namen, ziehe }: SpielerProps<KennenSicht>) {
  const { sende, fehler, arbeitet } = useZug(ziehe);
  const [selbst, setSelbst] = useState<number | null>(null);
  const [tipp, setTipp] = useState<number | null>(null);
  const [runde, setRunde] = useState(sicht.runde);
  const partner = sicht.partner[sitz - 1] ?? 3 - sitz;
  const anderer = namen[partner - 1] ?? "Dein Gegenüber";
  const meine = sicht.antworten[sitz - 1];

  // Neue Frage: Auswahl zurücksetzen - ohne Effekt, beim Rendern.
  if (runde !== sicht.runde) {
    setRunde(sicht.runde);
    setSelbst(null);
    setTipp(null);
  }

  return (
    <div className={brett.spiel}>
      <p className={stil.zaehler}>
        Frage {sicht.runde} von {sicht.runden}
      </p>
      <h3 className={stil.frage}>{sicht.frage}</h3>
      {sicht.phase === "aufgedeckt" ? (
        <>
          <Aufgedeckt sicht={sicht} sitz={sitz} namen={namen} />
          <Punkte sicht={sicht} sitz={sitz} namen={namen} />
          {sicht.runde < sicht.runden && (
            <Knopfzeile>
              <Knopf
                auspraegung="primaer"
                arbeitet={arbeitet}
                onClick={() => void sende({ art: "weiter" })}
              >
                Nächste Frage
              </Knopf>
            </Knopfzeile>
          )}
        </>
      ) : meine ? (
        <p className={brett.auftrag}>
          Du: {sicht.optionen[meine[0]]} - Tipp für {anderer}: {sicht.optionen[meine[1]]}.
          {sicht.beantwortet.every(Boolean)
            ? ""
            : ` Warte auf ${
                namen.filter((_, i) => !sicht.beantwortet[i]).join(", ") || "die anderen"
              } …`}
        </p>
      ) : (
        <>
          <Wahl
            name="Deine Antwort"
            optionen={sicht.optionen}
            gewaehlt={selbst}
            onWahl={setSelbst}
          />
          <Wahl
            name={`Was antwortet ${anderer}?`}
            optionen={sicht.optionen}
            gewaehlt={tipp}
            onWahl={setTipp}
          />
          <Knopfzeile>
            <Knopf
              auspraegung="primaer"
              disabled={selbst === null || tipp === null}
              arbeitet={arbeitet}
              onClick={() =>
                selbst !== null &&
                tipp !== null &&
                void sende({ art: "antworten", selbst, tipp })
              }
            >
              Antworten
            </Knopf>
          </Knopfzeile>
        </>
      )}
      <p className={brett.fehler} role="alert">
        {fehler}
      </p>
    </div>
  );
}
