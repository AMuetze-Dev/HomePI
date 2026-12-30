import { useCallback, useEffect, useState } from "react";
import { useSearchParams } from "react-router-dom";

import { meldung } from "../../api/client";
import {
  Abschnitt,
  Knopf,
  Knopfzeile,
  KnopfWeg,
  Ladefehler,
  Leerzustand,
  Platzhalter,
  Tafel,
} from "../../ui";
import { ladeTagesrangliste, type Tagesrangliste } from "./api";
import stil from "./Heute.module.css";

/** So weit reicht das Gedächtnis des Servers zurück. */
const TAGE_ZURUECK = 6;
/** Wer die Seite offen hat, sieht die anderen fertig werden. */
const AKTUALISIEREN_MS = 30_000;

function iso(tag: Date): string {
  const zwei = (n: number) => String(n).padStart(2, "0");
  return `${tag.getFullYear()}-${zwei(tag.getMonth() + 1)}-${zwei(tag.getDate())}`;
}

function verschoben(datum: string, tage: number): string {
  const [j, m, t] = datum.split("-").map(Number);
  return iso(new Date(j ?? 0, (m ?? 1) - 1, (t ?? 1) + tage));
}

function tagName(datum: string, heute: string): string {
  if (datum === heute) return "Heute";
  if (datum === verschoben(heute, -1)) return "Gestern";
  const [j, m, t] = datum.split("-").map(Number);
  return new Date(j ?? 0, (m ?? 1) - 1, t ?? 1).toLocaleDateString("de-DE", {
    weekday: "long",
    day: "numeric",
    month: "long",
  });
}

function punkte(n: number) {
  return n === 1 ? "1 Punkt" : `${n} Punkte`;
}

/**
 * Wer heute die Spiele des Tages wie gespielt hat - an jedem Tisch. Wer
 * mittags allein spielt, braucht abends keinen gemeinsamen Tisch: Hier
 * steht der Vergleich mit allen.
 */
export function Heute() {
  const [parameter, setParameter] = useSearchParams();
  const heute = iso(new Date());
  const gewaehlt = parameter.get("datum");
  const datum = gewaehlt ?? heute;
  const [liste, setListe] = useState<Tagesrangliste | null>(null);
  const [fehler, setFehler] = useState("");
  const [versuch, setVersuch] = useState(0);

  const laden = useCallback(
    (signal: AbortSignal) =>
      ladeTagesrangliste(gewaehlt, signal)
        .then((l) => {
          setListe(l);
          setFehler("");
        })
        .catch((f: unknown) => {
          if (!signal.aborted) setFehler(meldung(f));
        }),
    [gewaehlt],
  );

  useEffect(() => {
    const abbruch = new AbortController();
    void laden(abbruch.signal);
    const takt = setInterval(() => void laden(abbruch.signal), AKTUALISIEREN_MS);
    return () => {
      abbruch.abort();
      clearInterval(takt);
    };
  }, [laden, versuch]);

  function gehe(tage: number) {
    const ziel = verschoben(datum, tage);
    setListe(null);
    setParameter(ziel >= heute ? {} : { datum: ziel });
  }

  const passend = liste && liste.datum === datum ? liste : null;
  const leer = passend && passend.spiele.length === 0;
  const name = tagName(datum, heute);

  return (
    <Tafel
      titel="Rangliste des Tages"
      beiwort={name}
      aktionen={
        <div className={stil.blaettern}>
          <Knopf
            groesse="sm"
            auspraegung="leise"
            onClick={() => gehe(-1)}
            disabled={datum <= verschoben(heute, -TAGE_ZURUECK)}
          >
            Vortag
          </Knopf>
          <Knopf
            groesse="sm"
            auspraegung="leise"
            onClick={() => gehe(1)}
            disabled={datum >= heute}
          >
            Nächster Tag
          </Knopf>
        </div>
      }
    >
      <p className={stil.regel}>
        Je Spiel zählen zuerst die Züge, bei gleich vielen die Zeit. Punkte gibt es einen
        für jeden, den du in einem Spiel hinter dir lässt.
      </p>

      {fehler && (
        <Ladefehler
          meldung={fehler}
          onErneut={() => {
            setFehler("");
            setVersuch((v) => v + 1);
          }}
        />
      )}

      {!passend && !fehler && (
        <div className={stil.laden} aria-busy="true" aria-label="Wird geladen">
          <Platzhalter hoehe="1.5rem" breite="40%" />
          <Platzhalter hoehe="3rem" />
          <Platzhalter hoehe="3rem" />
        </div>
      )}

      {leer && (
        <Leerzustand
          titel={
            datum === heute
              ? "Heute hat noch niemand gespielt"
              : `${name} hat niemand gespielt`
          }
          aktion={<KnopfWeg to="/modul/spiele">Zu den Spielen</KnopfWeg>}
        >
          Sobald jemand ein Spiel des Tages spielt, steht es hier - egal an welchem Tisch.
          Die Spiele des Tages stehen in der Übersicht ganz oben.
        </Leerzustand>
      )}

      {passend && !leer && (
        <div className={stil.raster}>
          <Abschnitt titel="Gesamt" id="heute-gesamt">
            <ol className={stil.liste} aria-label="Gesamt">
              {passend.gesamt.map((g) => (
                <li
                  key={g.name}
                  className={stil.zeile}
                  data-erster={(g.platz === 1 && g.punkte > 0) || undefined}
                >
                  <span className={stil.platz}>{g.platz}.</span>
                  <span className={stil.name}>{g.name}</span>
                  <span className={stil.wert}>{punkte(g.punkte)}</span>
                </li>
              ))}
            </ol>
          </Abschnitt>

          {passend.spiele.map((s) => (
            <Abschnitt key={s.kennung} titel={s.titel} id={`heute-${s.kennung}`}>
              <ol className={stil.liste} aria-label={s.titel}>
                {s.eintraege.map((e) => (
                  <li
                    key={e.name}
                    className={stil.zeile}
                    data-erster={(e.platz === 1 && e.geschafft) || undefined}
                    data-offen={e.platz === null || undefined}
                  >
                    <span className={stil.platz}>
                      {e.platz === null ? "–" : `${e.platz}.`}
                    </span>
                    <span className={stil.name}>{e.name}</span>
                    <span className={stil.wert}>
                      {e.geschafft ? "✓ " : ""}
                      {e.text}
                    </span>
                  </li>
                ))}
              </ol>
            </Abschnitt>
          ))}
        </div>
      )}

      {passend && !leer && (
        <Knopfzeile>
          <KnopfWeg to="/modul/spiele" auspraegung="leise">
            Zu den Spielen
          </KnopfWeg>
        </Knopfzeile>
      )}
    </Tafel>
  );
}
