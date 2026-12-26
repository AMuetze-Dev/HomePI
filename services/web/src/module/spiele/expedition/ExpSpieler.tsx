import { useState } from "react";

import { Knopf, Knopfzeile } from "../../../ui";
import type { ExpSicht } from "../api";
import brett from "../Brettspiel.module.css";
import { Farbhand } from "../farbkarten/Farbkarte";
import { FARBNAME, farbeVon, kartenname } from "../farbkarten/farbkarten";
import stil from "../farbkarten/Farbkarten.module.css";
import type { SpielerProps } from "../katalog";
import { Dran } from "../Teile";
import { useZug } from "../useZug";
import { ExpMitte, Expeditionen } from "./ExpReihen";
import { FARBEN } from "./expedition";

/**
 * Expedition am Handy: erst eine Karte wählen und an die eigene Expedition
 * legen oder ablegen, dann eine Karte ziehen - vom Stapel oder von einer
 * Ablage. Die gerade abgelegte darf nicht gleich zurück.
 */
export function ExpSpieler({ sicht, sitz, namen, ziehe }: SpielerProps<ExpSicht>) {
  const { sende, fehler, arbeitet } = useZug(ziehe);
  const [gewaehlt, setGewaehlt] = useState<string | null>(null);
  const dran = sicht.dran === sitz;
  const anderer = sitz === 1 ? 2 : 1;
  const hand = sicht.hand ?? [];
  const legen = dran && sicht.phase === "legen";
  const karte = gewaehlt !== null && hand.includes(gewaehlt) ? gewaehlt : null;
  const legbar = karte !== null && sicht.legbar.includes(karte);

  async function los(zug: Parameters<typeof sende>[0]) {
    if (await sende(zug)) setGewaehlt(null);
  }

  return (
    <div className={brett.spiel}>
      <Dran dran={sicht.dran} sitz={sitz} namen={namen} />
      <p className={stil.zahl}>
        Punkte: du {sicht.punkte[sitz - 1] ?? 0} · {namen[anderer - 1]}{" "}
        {sicht.punkte[anderer - 1] ?? 0}
      </p>
      <Expeditionen
        reihen={sicht.expeditionen[anderer - 1]}
        name={`Expeditionen von ${namen[anderer - 1] ?? "Gegenüber"}`}
      />
      <ExpMitte sicht={sicht} />
      <Expeditionen reihen={sicht.expeditionen[sitz - 1]} name="Deine Expeditionen" />
      {sicht.letztes && sicht.letztes[0] !== sitz && (
        <p className={brett.auftrag}>
          {namen[sicht.letztes[0] - 1]} {sicht.letztes[1]}.
        </p>
      )}

      {legen && (
        <>
          <p className={brett.auftrag}>
            {karte === null
              ? "Wähle eine Karte aus deiner Hand."
              : legbar
                ? `${kartenname(karte)}: anlegen oder ablegen?`
                : `${kartenname(karte)} passt nicht mehr an deine Expedition - nur ablegen.`}
          </p>
          <Knopfzeile>
            <Knopf
              auspraegung="primaer"
              disabled={!legbar}
              arbeitet={arbeitet}
              onClick={() => karte && void los({ art: "legen", karte })}
            >
              Anlegen
            </Knopf>
            <Knopf
              disabled={karte === null}
              arbeitet={arbeitet}
              onClick={() => karte && void los({ art: "ablegen", karte })}
            >
              Ablegen
            </Knopf>
          </Knopfzeile>
        </>
      )}

      {dran && sicht.phase === "ziehen" && (
        <div className={stil.wahl} role="group" aria-label="Karte ziehen">
          <Knopf
            auspraegung="primaer"
            arbeitet={arbeitet}
            onClick={() => void sende({ art: "ziehen", quelle: "stapel" })}
          >
            Vom Stapel ({sicht.stapel})
          </Knopf>
          {FARBEN.map((f) => {
            const oben = sicht.ablagen[f]?.at(-1);
            if (!oben) return null;
            const gesperrt = oben === sicht.abgelegt;
            return (
              <Knopf
                key={f}
                disabled={gesperrt || arbeitet}
                onClick={() => void sende({ art: "ziehen", quelle: f })}
                title={
                  gesperrt ? "Gerade abgelegt - darf nicht gleich zurück" : undefined
                }
              >
                {kartenname(oben)} nehmen
              </Knopf>
            );
          })}
        </div>
      )}

      <p className={brett.fehler} role="alert">
        {fehler}
      </p>
      {sicht.hand && (
        <Farbhand
          karten={hand}
          gewaehlt={karte}
          frei={new Set(legen && !arbeitet ? hand : [])}
          onTipp={(k) => setGewaehlt(k === karte ? null : k)}
          groesse="lg"
        />
      )}
      {sicht.hand && legen && (
        <p className={stil.zahl}>
          Anlegbar:{" "}
          {sicht.legbar.length === 0
            ? "keine"
            : [...new Set(sicht.legbar.map(farbeVon))].map((f) => FARBNAME[f]).join(", ")}
        </p>
      )}
    </div>
  );
}
