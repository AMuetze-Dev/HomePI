import { useState } from "react";

import { Druckflaeche, Knopf } from "../../../ui";
import type { PatienceSicht, Zug } from "../api";
import brett from "../Brettspiel.module.css";
import { Karte, KartenKnopf } from "../karten/Karte";
import { FARBNAME, SYMBOL, kartenname } from "../karten/karten";
import type { SpielerProps } from "../katalog";
import { Dran } from "../Teile";
import { useZug } from "../useZug";
import stil from "./Allein.module.css";

const ZIELE = ["herz", "karo", "pik", "kreuz"];

interface Wahl {
  von: string;
  karte: string;
}

/**
 * Patience: Eine Karte antippen wählt sie (in einer Reihe samt allem, was
 * darauf liegt), dann das Ziel oder eine Reihe antippen. Wer nur auf das
 * Ziel will, tippt danach „Aufs Ziel".
 */
export function PatienceSpieler({
  sicht,
  sitz,
  namen,
  ziehe,
}: SpielerProps<PatienceSicht>) {
  const zug = useZug(ziehe);
  const { sende, fehler } = zug;
  // Zu zweit legt nur, wer dran ist - der andere schaut mit.
  const zuZweit = sicht.dran !== undefined && sicht.dran !== null;
  const arbeitet = zug.arbeitet || (zuZweit && sicht.dran !== sitz);
  const [wahl, setWahl] = useState<Wahl | null>(null);
  const vorbei = sicht.abgelegt === 52;

  async function los(zug: Zug) {
    if (await sende(zug)) setWahl(null);
  }

  function waehle(von: string, karte: string) {
    setWahl(wahl?.karte === karte ? null : { von, karte });
  }

  function nach(ziel: string) {
    if (wahl) void los({ art: "bewegen", von: wahl.von, karte: wahl.karte, nach: ziel });
  }

  const oben = sicht.abfall.at(-1);

  return (
    <div className={brett.spiel}>
      {zuZweit && <Dran dran={sicht.dran ?? null} sitz={sitz} namen={namen} />}
      {zuZweit && sicht.dran === sitz && (
        <p className={stil.zahl}>
          Leg an, so viel du siehst - wer vom Stapel zieht, gibt ab.
        </p>
      )}
      <p className={stil.zahl} role="status">
        Auf dem Ziel: {sicht.abgelegt} von 52 · {sicht.zuege} Züge
      </p>
      <div className={stil.oben}>
        <div className={stil.gruppe}>
          <Druckflaeche
            className={stil.leer}
            disabled={
              arbeitet || vorbei || (sicht.stapel === 0 && sicht.abfall.length === 0)
            }
            aria-label={
              sicht.stapel > 0
                ? `Stapel: ${sicht.stapel} Karten - eine ziehen`
                : "Stapel leer - Abfall umdrehen"
            }
            onClick={() => void los({ art: "ziehen" })}
          >
            {sicht.stapel > 0 ? sicht.stapel : "↻"}
          </Druckflaeche>
          {oben ? (
            <KartenKnopf
              karte={oben}
              groesse="sm"
              gewaehlt={wahl?.karte === oben}
              frei={!arbeitet && !vorbei}
              onClick={() => waehle("abfall", oben)}
            />
          ) : (
            <span className={stil.leer} role="img" aria-label="Abfall leer" />
          )}
        </div>
        <div className={stil.gruppe} role="group" aria-label="Ziele">
          {ZIELE.map((f) => {
            const karte = sicht.ziele[f]?.at(-1);
            return karte ? (
              <KartenKnopf
                key={f}
                karte={karte}
                groesse="sm"
                gewaehlt={wahl?.karte === karte}
                frei={!arbeitet && !vorbei}
                onClick={() => (wahl ? nach("ziel") : waehle(`ziel-${f}`, karte))}
              />
            ) : (
              <Druckflaeche
                key={f}
                className={stil.ziel}
                disabled={!wahl || arbeitet}
                aria-label={`Ziel ${FARBNAME[f]}: leer`}
                onClick={() => nach("ziel")}
              >
                {SYMBOL[f]}
              </Druckflaeche>
            );
          })}
        </div>
      </div>

      {/* Steht immer da, auch ohne Wahl - sonst springen die Reihen beim
          Antippen nach unten. */}
      <div
        className={`${brett.auftrag} ${stil.wahl}`}
        role="group"
        aria-label="Gewählte Karte"
      >
        <span>{wahl ? `${kartenname(wahl.karte)} - wohin?` : "Karte antippen"}</span>
        <Knopf
          groesse="sm"
          auspraegung="primaer"
          disabled={!wahl || arbeitet}
          onClick={() => nach("ziel")}
        >
          Aufs Ziel
        </Knopf>
        <Knopf
          groesse="sm"
          auspraegung="leise"
          disabled={!wahl}
          onClick={() => setWahl(null)}
        >
          Abbrechen
        </Knopf>
      </div>

      <div className={stil.reihen} role="group" aria-label="Reihen">
        {sicht.reihen.map((reihe, r) => (
          <div key={r} className={stil.reihe} role="list" aria-label={`Reihe ${r + 1}`}>
            {reihe.length === 0 ? (
              <Druckflaeche
                className={stil.leer}
                disabled={!wahl || arbeitet}
                aria-label={`Reihe ${r + 1}: leer - nur für einen König`}
                onClick={() => nach(`reihe-${r}`)}
              />
            ) : (
              reihe.map((karte, i) => (
                <span key={karte ?? `zu-${r}-${i}`} role="listitem">
                  {karte === null ? (
                    <Karte karte={null} groesse="sm" />
                  ) : (
                    <KartenKnopf
                      karte={karte}
                      groesse="sm"
                      gewaehlt={wahl?.karte === karte}
                      frei={!arbeitet && !vorbei}
                      onClick={() =>
                        wahl && wahl.von !== `reihe-${r}`
                          ? nach(`reihe-${r}`)
                          : waehle(`reihe-${r}`, karte)
                      }
                    />
                  )}
                </span>
              ))
            )}
          </div>
        ))}
      </div>
      <p className={brett.fehler} role="alert">
        {fehler}
      </p>
    </div>
  );
}

export function PatienceTafel({ sicht }: { sicht: PatienceSicht }) {
  const oben = sicht.abfall.at(-1);
  return (
    <div className={brett.tafel}>
      <p className={stil.zahl}>
        Auf dem Ziel: {sicht.abgelegt} von 52 · {sicht.zuege} Züge
      </p>
      <div className={stil.oben}>
        <div className={stil.gruppe}>
          {sicht.stapel > 0 ? (
            <Karte karte={null} groesse="md" />
          ) : (
            <span className={stil.leer} role="img" aria-label="Stapel leer" />
          )}
          {oben && <Karte karte={oben} groesse="md" />}
        </div>
        <div className={stil.gruppe}>
          {ZIELE.map((f) => {
            const karte = sicht.ziele[f]?.at(-1);
            return karte ? (
              <Karte key={f} karte={karte} groesse="md" />
            ) : (
              <span
                key={f}
                className={stil.ziel}
                role="img"
                aria-label={`Ziel ${FARBNAME[f]}: leer`}
              >
                {SYMBOL[f]}
              </span>
            );
          })}
        </div>
      </div>
      <div className={stil.reihen}>
        {sicht.reihen.map((reihe, r) => (
          <div key={r} className={stil.reihe} aria-label={`Reihe ${r + 1}`} role="list">
            {reihe.map((karte, i) => (
              <span key={karte ?? `zu-${r}-${i}`} role="listitem">
                <Karte karte={karte} groesse="sm" />
              </span>
            ))}
          </div>
        ))}
      </div>
    </div>
  );
}
