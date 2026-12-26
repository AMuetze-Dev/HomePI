import { useEffect, useState } from "react";

import { meldung } from "../../../api/client";
import { Druckflaeche, Knopf, Knopfzeile, Spielknopf } from "../../../ui";
import type { FlottenEintrag, SchiffeSicht, Zug } from "../api";
import { Raster } from "../Raster";
import { belegt, zellen } from "./felder";
import stil from "./Schiffe.module.css";

interface Props {
  sicht: SchiffeSicht;
  /** Der eigene Platz, 1 oder 2. */
  sitz: number;
  /** Namen der beiden Plätze, in Platzreihenfolge. */
  namen: string[];
  ziehe: (zug: Zug) => Promise<void>;
  /**
   * Im Team: Wer gerade schießt, kann der Partner sein - dann ist das Team
   * dran, aber nicht dieses Handy. `schuetze` ersetzt Zeile und Freigabe.
   */
  schuetze?: { darf: boolean; satz: string } | undefined;
}

function Laenge({ n }: { n: number }) {
  return (
    <span className={stil.laenge} aria-hidden="true">
      {Array.from({ length: n }, (_, i) => (
        <span key={i} />
      ))}
    </span>
  );
}

/** Die gegnerische Flotte: was schon versenkt ist. */
export function Flottenstand({
  flotte,
  name,
}: {
  flotte: FlottenEintrag[];
  name: string;
}) {
  const versenkt = flotte.filter((s) => s.versenkt).length;
  return (
    <ul
      className={stil.flotte}
      aria-label={`Flotte von ${name}: ${versenkt} von ${flotte.length} versenkt`}
    >
      {flotte.map((s, i) => (
        <li key={i} className={s.versenkt ? stil.versenkt : undefined}>
          {s.name}
        </li>
      ))}
    </ul>
  );
}

/**
 * Schiffe versenken am Handy: die eigene Flotte aufstellen, dann aufs Feld
 * des anderen schießen.
 *
 * Was hier steht, kommt vollständig vom Server - auch das eigene Feld. Ein
 * Tipp schickt nur den Wunsch; ob er gilt, sagt die Antwort. Lehnt der
 * Server ab, steht sein Satz wörtlich unter dem Brett.
 */
export function SchiffeSpieler({ sicht, sitz, namen, ziehe, schuetze }: Props) {
  const ich = sitz - 1;
  const du = 1 - ich;
  const gegner = namen[du] ?? "Gegner";
  const flotte = sicht.flotten[ich] ?? [];
  const [gewaehlt, setGewaehlt] = useState(0);
  const [waagrecht, setWaagrecht] = useState(true);
  const [fehler, setFehler] = useState("");
  const [arbeitet, setArbeitet] = useState(false);

  // Steht das gewählte Schiff, geht es mit dem nächsten offenen weiter.
  useEffect(() => {
    if (flotte[gewaehlt]?.gesetzt) {
      const naechstes = flotte.findIndex((s) => !s.gesetzt);
      if (naechstes >= 0) setGewaehlt(naechstes);
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [sicht]);

  async function los(zug: Zug) {
    setFehler("");
    setArbeitet(true);
    try {
      await ziehe(zug);
    } catch (f) {
      setFehler(meldung(f));
    } finally {
      setArbeitet(false);
    }
  }

  const eigenesFeld = sicht.felder[ich] ?? { schiffe: [], schuesse: [] };
  const fremdesFeld = sicht.felder[du] ?? { schiffe: [], schuesse: [] };
  const eigeneZellen = zellen(eigenesFeld, sicht.letzter_schuss, sitz);
  const fremdeZellen = zellen(fremdesFeld, sicht.letzter_schuss, 3 - sitz);
  const fehlerzeile = (
    <p className={stil.fehler} role="alert">
      {fehler}
    </p>
  );

  if (sicht.phase === "aufstellen") {
    const bereit = sicht.bereit[ich] ?? false;
    const alleGesetzt = flotte.every((s) => s.gesetzt);
    const gewaehltesSchiff = eigenesFeld.schiffe.find(
      (s) => s.name === flotte[gewaehlt]?.name,
    );
    const gewaehlteFelder = new Set(gewaehltesSchiff ? belegt(gewaehltesSchiff) : []);

    function tippe(x: number, y: number) {
      // Ein Tipp auf ein anderes eigenes Schiff wählt es aus, statt das
      // gewählte darüber zu legen.
      const getroffen = eigenesFeld.schiffe.find((s) => belegt(s).includes(`${x},${y}`));
      const index = getroffen ? flotte.findIndex((s) => s.name === getroffen.name) : -1;
      if (index >= 0 && index !== gewaehlt) {
        setGewaehlt(index);
        return;
      }
      void los({ art: "setzen", schiff: gewaehlt, x, y, waagrecht });
    }

    return (
      <div className={stil.spalten}>
        <div>
          <Raster
            name="Dein Feld"
            breite={sicht.groesse}
            hoehe={sicht.groesse}
            feldKlasse={stil.feld}
            zelle={(x, y) => {
              const z = eigeneZellen(x, y);
              return {
                ...z,
                frei: !bereit && !arbeitet,
                inhalt: undefined,
                ...(gewaehlteFelder.has(`${x},${y}`) ? { art: "schiff" } : {}),
              };
            }}
            onTipp={tippe}
          />
          {fehlerzeile}
        </div>
        <div>
          {bereit ? (
            <>
              <p className={stil.status}>Warte auf {gegner} …</p>
              <Knopfzeile>
                <Knopf auspraegung="leise" onClick={() => void los({ art: "zurueck" })}>
                  Doch noch ändern
                </Knopf>
              </Knopfzeile>
            </>
          ) : (
            <>
              <p className={stil.leise}>
                Schiff wählen, dann auf dein Feld tippen. Schiffe dürfen sich nicht
                berühren.{" "}
                {sicht.bereit[du]
                  ? `${gegner} ist schon bereit.`
                  : `${gegner} stellt noch auf.`}
              </p>
              <ul className={stil.flotte} aria-label="Deine Flotte">
                {flotte.map((s, i) => (
                  <li key={s.name}>
                    <Druckflaeche
                      className={stil.schiffwahl}
                      aria-pressed={i === gewaehlt}
                      aria-label={`${s.name}, ${s.laenge} Felder${s.gesetzt ? ", steht" : ""}`}
                      onClick={() => setGewaehlt(i)}
                    >
                      {s.name} <Laenge n={s.laenge} />
                      {s.gesetzt ? " ✓" : ""}
                    </Druckflaeche>
                  </li>
                ))}
              </ul>
              <Knopfzeile>
                <Knopf
                  groesse="sm"
                  auspraegung={waagrecht ? "primaer" : "sekundaer"}
                  aria-pressed={waagrecht}
                  onClick={() => setWaagrecht(true)}
                >
                  Waagrecht
                </Knopf>
                <Knopf
                  groesse="sm"
                  auspraegung={waagrecht ? "sekundaer" : "primaer"}
                  aria-pressed={!waagrecht}
                  onClick={() => setWaagrecht(false)}
                >
                  Senkrecht
                </Knopf>
              </Knopfzeile>
              <Knopfzeile>
                <Knopf onClick={() => void los({ art: "zufall" })} disabled={arbeitet}>
                  Zufällig aufstellen
                </Knopf>
                <Spielknopf
                  ton="gut"
                  groesse="md"
                  disabled={!alleGesetzt || arbeitet}
                  onClick={() => void los({ art: "bereit" })}
                >
                  Bereit
                </Spielknopf>
              </Knopfzeile>
            </>
          )}
        </div>
      </div>
    );
  }

  const dran = schuetze
    ? sicht.phase === "gefecht" && schuetze.darf
    : sicht.phase === "gefecht" && sicht.dran === sitz;
  return (
    <div className={stil.spalten}>
      <div>
        {sicht.phase === "gefecht" && (
          <p className={stil.status} data-dran={dran || undefined} aria-live="polite">
            {schuetze ? schuetze.satz : dran ? "Du bist dran" : `${gegner} ist dran`}
          </p>
        )}
        <Raster
          name={`Feld von ${gegner}`}
          breite={sicht.groesse}
          hoehe={sicht.groesse}
          feldKlasse={stil.feld}
          zelle={(x, y) => {
            const z = fremdeZellen(x, y);
            return { ...z, frei: dran && !arbeitet && z.frei };
          }}
          onTipp={
            sicht.phase === "gefecht"
              ? (x, y) => void los({ art: "schuss", x, y })
              : undefined
          }
        />
        {fehlerzeile}
        <Flottenstand flotte={sicht.flotten[du] ?? []} name={gegner} />
      </div>
      <div className={stil.klein}>
        <p className={stil.kopf}>Dein Feld</p>
        <Raster
          name="Dein Feld"
          breite={sicht.groesse}
          hoehe={sicht.groesse}
          feldKlasse={stil.feld}
          achsen={false}
          zelle={eigeneZellen}
        />
      </div>
    </div>
  );
}
