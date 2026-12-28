import { useEffect, useRef, useState } from "react";

import { Beschriftet, Druckflaeche, Eingabe, Knopf, Knopfzeile } from "../../../ui";
import type { StadtSicht } from "../api";
import brett from "../Brettspiel.module.css";
import karten from "../karten/Karten.module.css";
import type { SpielerProps, TafelProps } from "../katalog";
import { useZug } from "../useZug";
import { Stand } from "../zocken/Teile";
import { wer } from "../zocken/zocken";
import stil from "./StadtLand.module.css";

/** Sekunden bis `bis`, jede Sekunde neu; `null`, solange keiner abgegeben hat. */
function useRest(bis: string | null): number | null {
  const [jetzt, setJetzt] = useState(() => Date.now());
  useEffect(() => {
    if (bis === null) return;
    const takt = setInterval(() => setJetzt(Date.now()), 500);
    return () => clearInterval(takt);
  }, [bis]);
  if (bis === null) return null;
  return Math.max(0, Math.ceil((new Date(bis).getTime() - jetzt) / 1000));
}

function Punkte({
  sicht,
  sitz,
  namen,
}: {
  sicht: StadtSicht;
  sitz: number | null;
  namen: string[];
}) {
  return (
    <Stand
      name="Punkte"
      sitz={sitz}
      namen={namen}
      plaetze={sicht.plaetze}
      zahl={(p) => `${sicht.punkte[p - 1]} Punkte`}
      unter={(p) =>
        sicht.phase === "schreiben"
          ? sicht.abgegeben[p - 1]
            ? "abgegeben"
            : "schreibt"
          : ""
      }
    />
  );
}

function Kopf({ sicht }: { sicht: StadtSicht }) {
  return (
    <div className={stil.kopf}>
      <span className={stil.buchstabe} aria-label={`Buchstabe ${sicht.buchstabe}`}>
        {sicht.buchstabe}
      </span>
      <span>
        Runde {sicht.runde} von {sicht.runden}
      </span>
    </div>
  );
}

function Tabelle({
  sicht,
  sitz,
  namen,
  onStreichen,
  gesperrt,
}: {
  sicht: StadtSicht;
  sitz: number | null;
  namen: string[];
  onStreichen?: ((platz: number, spalte: number) => void) | undefined;
  gesperrt?: boolean;
}) {
  const plaetze = Array.from({ length: sicht.plaetze }, (_, i) => i + 1);
  return (
    <div className={stil.rollen}>
      <table className={stil.tabelle}>
        <thead>
          <tr>
            <th scope="col">Spalte</th>
            {plaetze.map((p) => (
              <th key={p} scope="col" data-platz={p}>
                {wer(p, sitz, namen)}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {sicht.kategorien.map((k, spalte) => (
            <tr key={k}>
              <th scope="row">{k}</th>
              {plaetze.map((p) => {
                const z = sicht.tabelle[p - 1]?.[spalte];
                if (!z) return <td key={p} />;
                return (
                  <td key={p} data-null={z.punkte === 0 || undefined}>
                    <span
                      className={stil.wort}
                      data-gestrichen={z.gestrichen || undefined}
                    >
                      {z.wort || "–"}
                    </span>
                    <span className={stil.punkte}>
                      {z.punkte}
                      {z.falsch ? " · falscher Buchstabe" : ""}
                    </span>
                    {onStreichen && z.wort && !z.falsch && (
                      <Druckflaeche
                        className={stil.streichen}
                        disabled={gesperrt}
                        onClick={() => onStreichen(p, spalte)}
                      >
                        {z.gestrichen ? "gilt doch" : "streichen"}
                      </Druckflaeche>
                    )}
                  </td>
                );
              })}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

/** Stadt, Land, Fluss am Handy: sechs Felder, abgeben, dann gemeinsam werten. */
export function StadtSpieler({ sicht, sitz, namen, ziehe }: SpielerProps<StadtSicht>) {
  const { sende, fehler, arbeitet } = useZug(ziehe);
  const [woerter, setWoerter] = useState<string[]>(() => sicht.kategorien.map(() => ""));
  const [runde, setRunde] = useState(sicht.runde);
  if (runde !== sicht.runde) {
    setRunde(sicht.runde);
    setWoerter(sicht.kategorien.map(() => ""));
  }
  const rest = useRest(sicht.stopp_um);
  // Werten ohne die anderen geht erst ein paar Sekunden nach der Frist.
  const gnade = useRest(
    sicht.stopp_um
      ? new Date(new Date(sicht.stopp_um).getTime() + 9000).toISOString()
      : null,
  );
  const abgegeben = sicht.abgegeben[sitz - 1] ?? false;
  const automatisch = useRef(-1);

  const abgeben = () => void sende({ art: "abgeben", antworten: woerter });
  // Ist die Zeit um, gibt das Handy ab, was dasteht - einmal je Runde.
  useEffect(() => {
    if (
      rest === 0 &&
      !abgegeben &&
      sicht.phase === "schreiben" &&
      automatisch.current !== sicht.runde
    ) {
      automatisch.current = sicht.runde;
      void sende({ art: "abgeben", antworten: woerter });
    }
  }, [rest, abgegeben, sicht.phase, sicht.runde, sende, woerter]);

  if (sicht.phase === "werten") {
    return (
      <div className={brett.spiel}>
        <Kopf sicht={sicht} />
        <Punkte sicht={sicht} sitz={sitz} namen={namen} />
        <p className={brett.auftrag}>Gilt ein Wort nicht? Streicht es. Dann weiter.</p>
        <Tabelle
          sicht={sicht}
          sitz={sitz}
          namen={namen}
          gesperrt={arbeitet}
          onStreichen={(platz, spalte) => void sende({ art: "streichen", platz, spalte })}
        />
        <Knopfzeile>
          <Knopf
            auspraegung="primaer"
            arbeitet={arbeitet}
            onClick={() => void sende({ art: "weiter", runde: sicht.runde })}
          >
            {sicht.runde >= sicht.runden ? "Zum Ergebnis" : "Nächste Runde"}
          </Knopf>
        </Knopfzeile>
        <p className={brett.fehler} role="alert">
          {fehler}
        </p>
      </div>
    );
  }

  return (
    <div className={brett.spiel}>
      <Kopf sicht={sicht} />
      <Punkte sicht={sicht} sitz={sitz} namen={namen} />
      {rest !== null && (
        <p className={stil.uhr} role="timer" aria-live="off">
          {rest > 0 ? `Noch ${rest} Sekunden!` : "Die Zeit ist um."}
        </p>
      )}
      {abgegeben ? (
        <>
          <p className={brett.auftrag} role="status">
            Abgegeben. Die anderen schreiben noch …
          </p>
          {gnade === 0 && (
            <Knopfzeile>
              <Knopf arbeitet={arbeitet} onClick={() => void sende({ art: "werten" })}>
                Nicht mehr warten - werten
              </Knopf>
            </Knopfzeile>
          )}
        </>
      ) : (
        <form
          className={stil.formular}
          onSubmit={(e) => {
            e.preventDefault();
            abgeben();
          }}
        >
          {sicht.kategorien.map((k, i) => (
            <Beschriftet key={k} text={k} className={stil.zeile}>
              <Eingabe
                value={woerter[i] ?? ""}
                maxLength={40}
                autoComplete="off"
                autoCapitalize="words"
                placeholder={`${sicht.buchstabe} …`}
                onChange={(e) =>
                  setWoerter((w) => w.map((alt, j) => (j === i ? e.target.value : alt)))
                }
              />
            </Beschriftet>
          ))}
          <Knopfzeile>
            <Knopf auspraegung="primaer" type="submit" arbeitet={arbeitet}>
              {sicht.stopp_um === null ? "Fertig - Stopp!" : "Abgeben"}
            </Knopf>
          </Knopfzeile>
        </form>
      )}
      <p className={brett.fehler} role="alert">
        {fehler}
      </p>
    </div>
  );
}

export function StadtTafel({ sicht, namen }: TafelProps<StadtSicht>) {
  const rest = useRest(sicht.stopp_um);
  return (
    <div className={karten.fernseher}>
      <Kopf sicht={sicht} />
      <Punkte sicht={sicht} sitz={null} namen={namen} />
      {sicht.phase === "werten" ? (
        <Tabelle sicht={sicht} sitz={null} namen={namen} />
      ) : (
        <>
          <p className={brett.auftrag}>{sicht.kategorien.join(" · ")}</p>
          {rest !== null && (
            <p className={stil.uhr} role="timer" aria-live="off">
              {rest > 0 ? `Noch ${rest} Sekunden!` : "Die Zeit ist um."}
            </p>
          )}
        </>
      )}
    </div>
  );
}
