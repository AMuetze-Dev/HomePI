import { useState } from "react";

import { Knopf, Knopfzeile } from "../../../ui";
import type { FlugSicht } from "../api";
import brett from "../Brettspiel.module.css";
import { Farbkarte, FarbkartenKnopf } from "../farbkarten/Farbkarte";
import {
  FARBNAME,
  FARBZEICHEN,
  farbeVon,
  kartenname,
  wertVon,
} from "../farbkarten/farbkarten";
import stil from "../farbkarten/Farbkarten.module.css";
import type { SpielerProps } from "../katalog";
import { Dran } from "../Teile";
import { useZug } from "../useZug";
import { FARBEN, wissenSatz } from "./blindflug";
import { FlugMitte } from "./Reihen";

/**
 * Blindflug am Handy: Die eigenen Karten sieht man nicht - nur, was der
 * Partner verraten hat. Seine Karten sieht man offen und gibt ihm Hinweise.
 * Jede Reihe muss von 1 aufwärts gelegt werden.
 */
export function FlugSpieler({ sicht, sitz, namen, ziehe }: SpielerProps<FlugSicht>) {
  const { sende, fehler, arbeitet } = useZug(ziehe);
  const [gewaehlt, setGewaehlt] = useState<string | null>(null);
  const dran = sicht.dran === sitz;
  const partner = namen[(sitz === 1 ? 2 : 1) - 1] ?? "Partner";
  const karte = sicht.eigene.some((k) => k.id === gewaehlt) ? gewaehlt : null;
  const sichtbar = sicht.partner.flatMap((k) => (k.karte ? [k.karte] : []));
  const farben = FARBEN.filter((f) => sichtbar.some((k) => farbeVon(k) === f));
  const zahlen = [1, 2, 3, 4, 5].filter((z) =>
    sichtbar.some((k) => wertVon(k) === String(z)),
  );
  const hinweisAus = !dran || arbeitet || sicht.hinweise === 0;

  async function los(zug: Parameters<typeof sende>[0]) {
    if (await sende(zug)) setGewaehlt(null);
  }

  return (
    <div className={brett.spiel}>
      <Dran dran={sicht.dran} sitz={sitz} namen={namen} />
      <FlugMitte sicht={sicht} />
      {sicht.letztes && (
        <p className={brett.auftrag}>
          {sicht.letztes[0] === sitz ? "Du" : namen[sicht.letztes[0] - 1]}{" "}
          {sicht.letztes[1]}.
        </p>
      )}

      <h3 className={brett.auftrag}>Hand von {partner}</h3>
      <div className={stil.hand} role="group" aria-label={`Hand von ${partner}`}>
        {sicht.partner.map((k, i) => (
          <Farbkarte
            key={k.id}
            karte={k.karte}
            name={`${partner}s Karte ${i + 1}: ${k.karte ? kartenname(k.karte) : "?"}${k.markiert ? ", gerade genannt" : ""} - weiß: ${wissenSatz(k.wissen)}`}
          />
        ))}
      </div>
      {dran && (
        <div className={stil.wahl} role="group" aria-label={`Hinweis an ${partner}`}>
          {farben.map((f) => (
            <Knopf
              key={f}
              groesse="sm"
              disabled={hinweisAus}
              onClick={() => void los({ art: "hinweis", farbe: f })}
            >
              {FARBZEICHEN[f]} {FARBNAME[f]}
            </Knopf>
          ))}
          {zahlen.map((z) => (
            <Knopf
              key={z}
              groesse="sm"
              disabled={hinweisAus}
              onClick={() => void los({ art: "hinweis", zahl: z })}
            >
              Alle {z}er
            </Knopf>
          ))}
        </div>
      )}
      {dran && sicht.hinweise === 0 && (
        <p className={stil.zahl}>
          Keine Hinweise mehr - leg eine Karte ab, um einen zurückzuholen.
        </p>
      )}

      <h3 className={brett.auftrag}>Deine Karten (verdeckt)</h3>
      <div className={stil.hand} role="group" aria-label="Deine Karten">
        {sicht.eigene.map((k, i) => (
          <FarbkartenKnopf
            key={k.id}
            karte={null}
            farbe={k.wissen.farbe}
            wert={k.wissen.zahl === null ? null : String(k.wissen.zahl)}
            gewaehlt={karte === k.id}
            frei={dran && !arbeitet}
            name={`Deine Karte ${i + 1}: ${wissenSatz(k.wissen)}${k.markiert ? ", gerade genannt" : ""}`}
            onClick={() => setGewaehlt(k.id === karte ? null : k.id)}
          />
        ))}
      </div>
      {dran && (
        <Knopfzeile>
          <Knopf
            auspraegung="primaer"
            disabled={karte === null}
            arbeitet={arbeitet}
            onClick={() => karte && void los({ art: "ausspielen", karte })}
          >
            Ausspielen
          </Knopf>
          <Knopf
            disabled={karte === null || sicht.hinweise >= 8}
            arbeitet={arbeitet}
            onClick={() => karte && void los({ art: "ablegen", karte })}
          >
            Ablegen
          </Knopf>
        </Knopfzeile>
      )}
      <p className={brett.fehler} role="alert">
        {fehler}
      </p>
      {sicht.ablage.length > 0 && (
        <details>
          <summary>Abgelegt ({sicht.ablage.length})</summary>
          <div className={stil.hand}>
            {sicht.ablage.map((k, i) => (
              <Farbkarte key={`${k}-${i}`} karte={k} groesse="sm" />
            ))}
          </div>
        </details>
      )}
    </div>
  );
}
