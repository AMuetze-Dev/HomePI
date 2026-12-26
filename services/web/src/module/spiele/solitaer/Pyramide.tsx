import { useState } from "react";

import { Druckflaeche } from "../../../ui";
import type { PyramidenSicht, Zug } from "../api";
import brett from "../Brettspiel.module.css";
import allein from "../allein/Allein.module.css";
import { Karte, KartenKnopf } from "../karten/Karte";
import { kartenname } from "../karten/karten";
import type { SpielerProps, TafelProps } from "../katalog";
import { useZug } from "../useZug";
import stil from "./Solitaer.module.css";

/** Die Plätze der Pyramide, Stufe für Stufe: [0], [1, 2], [3, 4, 5] … */
function stufen(): number[][] {
  const alle: number[][] = [];
  let platz = 0;
  for (let reihe = 1; reihe <= 7; reihe++) {
    alle.push(Array.from({ length: reihe }, () => platz++));
  }
  return alle;
}

const STUFEN = stufen();

function istKoenig(karte: string): boolean {
  return karte.endsWith("-K");
}

function Zaehler({ sicht }: { sicht: PyramidenSicht }) {
  return (
    <p className={allein.zahl} role="status">
      In der Pyramide: {sicht.uebrig} von 28 · Durchgang {sicht.durchgang} von{" "}
      {sicht.durchgaenge} · {sicht.zuege} Züge
    </p>
  );
}

/**
 * Pyramide: eine freie Karte antippen, dann eine zweite - ergeben sie 13,
 * gehen beide weg. Ein König geht schon beim Antippen.
 */
export function PyramideSpieler({ sicht, ziehe }: SpielerProps<PyramidenSicht>) {
  const { sende, fehler, arbeitet } = useZug(ziehe);
  const [wahl, setWahl] = useState<string | null>(null);
  const frei = new Set(sicht.frei);
  const vorbei = sicht.uebrig === 0;

  async function los(zug: Zug) {
    await sende(zug);
    setWahl(null);
  }

  function tippe(karte: string) {
    if (istKoenig(karte)) void los({ art: "paar", karten: [karte] });
    else if (wahl === karte) setWahl(null);
    else if (wahl) void los({ art: "paar", karten: [wahl, karte] });
    else setWahl(karte);
  }

  const durch = sicht.stapel === 0 && sicht.durchgang >= sicht.durchgaenge;

  return (
    <div className={brett.spiel}>
      <Zaehler sicht={sicht} />
      <div className={stil.pyramide} role="group" aria-label="Pyramide">
        {STUFEN.map((stufe, s) => (
          <div key={s} className={stil.stufe}>
            {stufe.map((platz) => {
              const karte = sicht.pyramide[platz];
              if (!karte) return <span key={platz} className={stil.luecke} />;
              return frei.has(platz) ? (
                <KartenKnopf
                  key={platz}
                  karte={karte}
                  groesse="sm"
                  gewaehlt={wahl === karte}
                  frei={!arbeitet && !vorbei}
                  onClick={() => tippe(karte)}
                />
              ) : (
                <Karte key={platz} karte={karte} groesse="sm" />
              );
            })}
          </div>
        ))}
      </div>
      <div className={`${brett.auftrag} ${allein.wahl}`}>
        <span>
          {wahl
            ? `${kartenname(wahl)} - welche Karte dazu?`
            : "Zwei Karten, die 13 ergeben"}
        </span>
      </div>
      <div className={allein.gruppe}>
        <Druckflaeche
          className={allein.leer}
          disabled={arbeitet || vorbei || durch}
          aria-label={
            sicht.stapel > 0
              ? `Stapel: ${sicht.stapel} Karten - eine ziehen`
              : durch
                ? "Stapel durch"
                : "Stapel leer - noch einmal durch"
          }
          onClick={() => void los({ art: "ziehen" })}
        >
          {sicht.stapel > 0 ? sicht.stapel : durch ? "" : "↻"}
        </Druckflaeche>
        {sicht.abfall ? (
          <KartenKnopf
            karte={sicht.abfall}
            groesse="sm"
            gewaehlt={wahl === sicht.abfall}
            frei={!arbeitet && !vorbei}
            onClick={() => sicht.abfall && tippe(sicht.abfall)}
          />
        ) : (
          <span className={allein.leer} role="img" aria-label="Abfall leer" />
        )}
      </div>
      <p className={brett.fehler} role="alert">
        {fehler}
      </p>
    </div>
  );
}

export function PyramideTafel({ sicht }: TafelProps<PyramidenSicht>) {
  return (
    <div className={brett.tafel}>
      <Zaehler sicht={sicht} />
      <div className={stil.pyramide}>
        {STUFEN.map((stufe, s) => (
          <div key={s} className={stil.stufe}>
            {stufe.map((platz) => {
              const karte = sicht.pyramide[platz];
              return karte ? (
                <Karte key={platz} karte={karte} groesse="md" />
              ) : (
                <span key={platz} className={stil.luecke} />
              );
            })}
          </div>
        ))}
      </div>
      <div className={allein.gruppe}>
        {sicht.stapel > 0 && <Karte karte={null} groesse="md" />}
        {sicht.abfall && <Karte karte={sicht.abfall} groesse="md" />}
      </div>
    </div>
  );
}
