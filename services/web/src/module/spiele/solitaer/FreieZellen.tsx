import { useState } from "react";

import { Druckflaeche, Knopf } from "../../../ui";
import type { ZellenSicht, Zug } from "../api";
import brett from "../Brettspiel.module.css";
import allein from "../allein/Allein.module.css";
import { Karte, KartenKnopf } from "../karten/Karte";
import { FARBNAME, SYMBOL, kartenname } from "../karten/karten";
import type { SpielerProps, TafelProps } from "../katalog";
import { useZug } from "../useZug";
import stil from "./Solitaer.module.css";

const ZIELE = ["herz", "karo", "pik", "kreuz"];

interface Wahl {
  von: string;
  karte: string;
}

/**
 * Freie Zellen: eine Karte antippen (in einer Spalte samt allem darauf),
 * dann eine Spalte - oder „In eine Zelle" / „Aufs Ziel".
 */
export function FreieZellenSpieler({ sicht, ziehe }: SpielerProps<ZellenSicht>) {
  const { sende, fehler, arbeitet } = useZug(ziehe);
  const [wahl, setWahl] = useState<Wahl | null>(null);
  const vorbei = sicht.abgelegt === 52;
  const zelleFrei = sicht.zellen.includes(null);

  async function los(zug: Zug) {
    if (await sende(zug)) setWahl(null);
  }

  function waehle(von: string, karte: string) {
    setWahl(wahl?.karte === karte ? null : { von, karte });
  }

  function nach(ziel: string) {
    if (wahl) void los({ art: "bewegen", von: wahl.von, karte: wahl.karte, nach: ziel });
  }

  return (
    <div className={`${brett.spiel} ${stil.zellen}`}>
      <p className={allein.zahl} role="status">
        Auf dem Ziel: {sicht.abgelegt} von 52 · {sicht.zuege} Züge
      </p>
      <div className={allein.oben}>
        <div className={allein.gruppe} role="group" aria-label="Zellen">
          {sicht.zellen.map((karte, i) =>
            karte ? (
              <KartenKnopf
                key={i}
                karte={karte}
                groesse="sm"
                gewaehlt={wahl?.karte === karte}
                frei={!arbeitet && !vorbei}
                onClick={() => waehle(`zelle-${i}`, karte)}
              />
            ) : (
              <Druckflaeche
                key={i}
                className={allein.leer}
                disabled={!wahl || arbeitet}
                aria-label={`Zelle ${i + 1}: frei`}
                onClick={() => nach("zelle")}
              />
            ),
          )}
        </div>
        <div className={allein.gruppe} role="group" aria-label="Ziele">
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
                className={allein.ziel}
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

      <div
        className={`${brett.auftrag} ${allein.wahl}`}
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
          disabled={!wahl || !zelleFrei || arbeitet || wahl.von.startsWith("zelle")}
          onClick={() => nach("zelle")}
        >
          In eine Zelle
        </Knopf>
      </div>

      <div className={stil.spalten} role="group" aria-label="Spalten">
        {sicht.spalten.map((spalte, s) => (
          <div
            key={s}
            className={allein.reihe}
            role="list"
            aria-label={`Spalte ${s + 1}`}
          >
            {spalte.length === 0 ? (
              <Druckflaeche
                className={allein.leer}
                disabled={!wahl || arbeitet}
                aria-label={`Spalte ${s + 1}: leer`}
                onClick={() => nach(`spalte-${s}`)}
              />
            ) : (
              spalte.map((karte) => (
                <span key={karte} role="listitem">
                  <KartenKnopf
                    karte={karte}
                    groesse="sm"
                    gewaehlt={wahl?.karte === karte}
                    frei={!arbeitet && !vorbei}
                    onClick={() =>
                      wahl && wahl.von !== `spalte-${s}`
                        ? nach(`spalte-${s}`)
                        : waehle(`spalte-${s}`, karte)
                    }
                  />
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

export function FreieZellenTafel({ sicht }: TafelProps<ZellenSicht>) {
  return (
    <div className={`${brett.tafel} ${stil.zellen}`}>
      <p className={allein.zahl}>
        Auf dem Ziel: {sicht.abgelegt} von 52 · {sicht.zuege} Züge
      </p>
      <div className={allein.oben}>
        <div className={allein.gruppe}>
          {sicht.zellen.map((karte, i) =>
            karte ? (
              <Karte key={i} karte={karte} groesse="sm" />
            ) : (
              <span key={i} className={allein.leer} role="img" aria-label="Zelle frei" />
            ),
          )}
        </div>
        <div className={allein.gruppe}>
          {ZIELE.map((f) => {
            const karte = sicht.ziele[f]?.at(-1);
            return karte ? (
              <Karte key={f} karte={karte} groesse="sm" />
            ) : (
              <span
                key={f}
                className={allein.ziel}
                role="img"
                aria-label={`Ziel ${FARBNAME[f]}: leer`}
              >
                {SYMBOL[f]}
              </span>
            );
          })}
        </div>
      </div>
      <div className={stil.spalten}>
        {sicht.spalten.map((spalte, s) => (
          <div
            key={s}
            className={allein.reihe}
            role="list"
            aria-label={`Spalte ${s + 1}`}
          >
            {spalte.map((karte) => (
              <span key={karte} role="listitem">
                <Karte karte={karte} groesse="sm" />
              </span>
            ))}
          </div>
        ))}
      </div>
    </div>
  );
}
