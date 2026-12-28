import { useState } from "react";

import { Knopf, Knopfzeile } from "../../../ui";
import type { SchockHand, SchockSicht } from "../api";
import brett from "../Brettspiel.module.css";
import karten from "../karten/Karten.module.css";
import type { SpielerProps, TafelProps } from "../katalog";
import { useZug } from "../useZug";
import abend from "./Abend.module.css";
import { Stand, Wuerfel } from "./Teile";
import { wer } from "./zocken";
import stil from "./Zocken.module.css";

function Deckel({
  sicht,
  sitz,
  namen,
}: {
  sicht: SchockSicht;
  sitz: number | null;
  namen: string[];
}) {
  return (
    <>
      <Stand
        name="Deckel"
        sitz={sitz}
        namen={namen}
        zahl={(p) => `${sicht.deckel[p - 1]} Deckel`}
        unter={(p) => (p === sicht.vorlage ? "Vorlage" : "")}
      />
      <p className={stil.leise}>In der Mitte: {sicht.mitte} Deckel</p>
    </>
  );
}

function Wurf({ hand, name }: { hand: SchockHand; name: string }) {
  return (
    <div className={abend.paar}>
      {hand.wuerfel.map((w, i) => (
        <span key={i} className={abend.klein}>
          <Wuerfel augen={w} name={`${name}: ${w}`} />
        </span>
      ))}
    </div>
  );
}

function Runden({
  sicht,
  sitz,
  namen,
}: {
  sicht: SchockSicht;
  sitz: number | null;
  namen: string[];
}) {
  const l = sicht.letzte;
  return (
    <>
      {sicht.erste && sicht.erste_name && (
        <section className={stil.bereich} aria-label="Vorlage">
          <p className={stil.titel}>
            {wer(sicht.vorlage, sitz, namen)} legt vor: {sicht.erste_name} in{" "}
            {sicht.erste.wuerfe === 1 ? "einem Wurf" : `${sicht.erste.wuerfe} Würfen`}
          </p>
          <Wurf hand={sicht.erste} name="Vorlage" />
        </section>
      )}
      {l && !sicht.erste && sicht.wuerfe === 0 && (
        <section className={stil.bereich} aria-label="Letzte Runde">
          <p className={stil.titel}>
            Letzte Runde: {wer(l.gewinner, sitz, namen)} gewinnt mit{" "}
            {l.namen[l.gewinner - 1]} -{" "}
            {l.deckel === 1 ? "ein Deckel" : `${l.deckel} Deckel`} für{" "}
            {wer(l.gewinner === 1 ? 2 : 1, sitz, namen)}
          </p>
          {l.haende.map((h, i) => (
            <div key={i} className={abend.paar}>
              <span className={stil.wer}>{wer(i + 1, sitz, namen)}</span>
              <Wurf hand={h} name={wer(i + 1, sitz, namen)} />
              <span className={stil.leise}>{l.namen[i]}</span>
            </div>
          ))}
        </section>
      )}
    </>
  );
}

/** Schocken am Handy: würfeln, Würfel liegen lassen, fertig sagen. */
export function SchockSpieler({ sicht, sitz, namen, ziehe }: SpielerProps<SchockSicht>) {
  const { sende, fehler, arbeitet } = useZug(ziehe);
  const [halten, setHalten] = useState<number[]>([]);
  const [stand, setStand] = useState(`${sicht.wuerfe}-${sicht.dran}`);
  if (stand !== `${sicht.wuerfe}-${sicht.dran}`) {
    setStand(`${sicht.wuerfe}-${sicht.dran}`);
    setHalten([]);
  }
  const dran = sicht.dran === sitz;
  const rest = sicht.grenze - sicht.wuerfe;
  const darfHalten = dran && sicht.wuerfe > 0 && rest > 0;
  const anderer = sitz === 1 ? 2 : 1;

  return (
    <div className={brett.spiel}>
      <Deckel sicht={sicht} sitz={sitz} namen={namen} />
      <Runden sicht={sicht} sitz={sitz} namen={namen} />
      {sicht.wuerfe > 0 && (
        <section className={stil.bereich} aria-label="Würfel">
          <div className={abend.wuerfelreihe} data-anzahl="3">
            {sicht.wuerfel.map((w, i) => (
              <Wuerfel
                key={i}
                augen={w}
                name={`Würfel ${i + 1}: ${w}${halten.includes(i) ? ", bleibt liegen" : ""}`}
                gehalten={darfHalten ? halten.includes(i) : undefined}
                gesperrt={!darfHalten || arbeitet}
                onClick={() =>
                  setHalten((h) => (h.includes(i) ? h.filter((j) => j !== i) : [...h, i]))
                }
              />
            ))}
          </div>
          {sicht.name && <p className={stil.gross}>{sicht.name}</p>}
        </section>
      )}
      {dran ? (
        <>
          <p className={brett.auftrag}>
            {sicht.wuerfe === 0
              ? sicht.erste
                ? `Du hast ${sicht.grenze === 1 ? "einen Wurf" : `bis zu ${sicht.grenze} Würfe`}.`
                : "Du legst vor: bis zu drei Würfe."
              : "Tipp Würfel an, die liegen bleiben sollen."}
          </p>
          <Knopfzeile>
            <Knopf
              auspraegung="primaer"
              arbeitet={arbeitet}
              disabled={rest <= 0 || halten.length === 3}
              onClick={() =>
                void sende({ art: "wuerfeln", halten: sicht.wuerfe === 0 ? [] : halten })
              }
            >
              Würfeln (noch {rest})
            </Knopf>
            {sicht.wuerfe > 0 && (
              <Knopf arbeitet={arbeitet} onClick={() => void sende({ art: "fertig" })}>
                Fertig
              </Knopf>
            )}
          </Knopfzeile>
        </>
      ) : (
        sicht.dran !== null && (
          <p className={brett.auftrag} role="status">
            {wer(anderer, sitz, namen)} würfelt …
          </p>
        )
      )}
      <p className={brett.fehler} role="alert">
        {fehler}
      </p>
    </div>
  );
}

export function SchockTafel({ sicht, namen }: TafelProps<SchockSicht>) {
  return (
    <div className={karten.fernseher}>
      <Deckel sicht={sicht} sitz={null} namen={namen} />
      <Runden sicht={sicht} sitz={null} namen={namen} />
      {sicht.wuerfe > 0 && sicht.dran !== null && (
        <section className={stil.bereich} aria-label="Würfel">
          <p className={stil.titel}>
            {wer(sicht.dran, null, namen)} · Wurf {sicht.wuerfe} von {sicht.grenze}
          </p>
          <div className={abend.wuerfelreihe} data-anzahl="3">
            {sicht.wuerfel.map((w, i) => (
              <Wuerfel key={i} augen={w} name={`Würfel ${i + 1}: ${w}`} />
            ))}
          </div>
          {sicht.name && <p className={stil.gross}>{sicht.name}</p>}
        </section>
      )}
    </div>
  );
}
