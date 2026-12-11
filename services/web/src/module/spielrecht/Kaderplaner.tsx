import { useCallback, useEffect, useRef, useState } from "react";
import { useNavigate } from "react-router-dom";

import { meldung } from "../../api/client";
import {
  Abschnitt,
  Etikett,
  Hinweis,
  Karte,
  Knopf,
  Leerzustand,
  Platzhalter,
  Tafel,
} from "../../ui";
import { Ablauf } from "./Ablauf";
import { offen, paarung, tagDeutsch } from "./anzeige";
import {
  holeSpielerlisten,
  ladeAuftrag,
  ladePlaner,
  ladeSimulation,
  starteSimulation,
  verwerfeSimulation,
  type Planer,
  type PlanerSpiel,
  type Simulation,
  type SimulationSpiel,
  type Urteil,
} from "./api";
import { BefundZeile } from "./Ergebnis";
import stil from "./SpielrechtSeite.module.css";
import { wannGeprueft } from "./zeit";

type Zustand =
  | { phase: "laedt" }
  | { phase: "fertig"; planer: Planer }
  | { phase: "fehler"; nachricht: string };

/**
 * Wenn er am Samstag oben spielt - darf er am Sonntag unten ran?
 *
 * Gerechnet wird im Prüfdienst, mit den Regeln der Prüfung. Gespeichert wird
 * nichts: was hier angehakt ist, ist nach dem Neuladen weg.
 */
export function Kaderplaner() {
  const [zustand, setZustand] = useState<Zustand>({ phase: "laedt" });
  const [fehler, setFehler] = useState("");
  const navigieren = useNavigate();

  const laden = useCallback(async (signal?: AbortSignal) => {
    try {
      setZustand({ phase: "fertig", planer: await ladePlaner(signal) });
    } catch (f) {
      if (signal?.aborted) return;
      setZustand({ phase: "fehler", nachricht: meldung(f) });
    }
  }, []);

  useEffect(() => {
    const controller = new AbortController();
    void laden(controller.signal);
    return () => controller.abort();
  }, [laden]);

  const wirdGeholt =
    zustand.phase === "fertig" &&
    zustand.planer.mannschaften.some((m) => offen(m.auftrag));
  useEffect(() => {
    if (!wirdGeholt) return;
    const controller = new AbortController();
    const takt = window.setInterval(() => {
      // Ein Aussetzer beim Nachsehen ist kein Grund, die Seite wegzuwerfen.
      void ladePlaner(controller.signal)
        .then((planer) => setZustand({ phase: "fertig", planer }))
        .catch(() => undefined);
    }, 1000);
    return () => {
      window.clearInterval(takt);
      controller.abort();
    };
  }, [wirdGeholt]);

  async function holen() {
    setFehler("");
    try {
      setZustand({ phase: "fertig", planer: await holeSpielerlisten() });
    } catch (f) {
      setFehler(meldung(f));
    }
  }

  if (zustand.phase === "laedt") {
    return (
      <div role="status" aria-label="Wird geladen" className={stil.stapel}>
        <Platzhalter hoehe="3rem" />
        <Platzhalter hoehe="6rem" />
        <Platzhalter hoehe="6rem" />
      </div>
    );
  }
  if (zustand.phase === "fehler") {
    return (
      <Hinweis ton="fehler" dringend>
        {zustand.nachricht}
      </Hinweis>
    );
  }

  const { planer } = zustand;
  const zurPruefung = (
    <Knopf
      auspraegung="primaer"
      onClick={() => void navigieren("/modul/spielrecht/pruefung")}
    >
      Zur Prüfung
    </Knopf>
  );
  const spielerliste = planer.mannschaften.some((m) => m.kader !== null);

  let inhalt;
  if (!planer.zugang) {
    inhalt = (
      <Leerzustand titel="Zuerst DFBnet verbinden" aktion={zurPruefung}>
        Die Spieler kommen aus DFBnet. Den Zugang hinterlegst du in der Prüfung.
      </Leerzustand>
    );
  } else if (planer.mannschaften.length === 0) {
    inhalt = (
      <Leerzustand titel="Noch keine Mannschaft" aktion={zurPruefung}>
        Leg in der Prüfung deine Mannschaften an. Trainierst du zwei, trag bei der unteren
        die obere als höhere Mannschaft ein.
      </Leerzustand>
    );
  } else {
    inhalt = (
      <>
        {planer.hinweise.map((text) => (
          <Hinweis key={text} ton="warnung">
            {text}
          </Hinweis>
        ))}
        {!spielerliste && !wirdGeholt && (
          <Leerzustand
            titel="Noch keine Spielerliste"
            aktion={
              <Knopf auspraegung="primaer" onClick={() => void holen()}>
                Spielerliste holen
              </Knopf>
            }
          >
            Hol die Spieler deiner Mannschaften aus DFBnet. Danach wählst du einen aus und
            siehst, in welchen Spielen er auflaufen darf.
          </Leerzustand>
        )}
        {spielerliste && planer.spiele.length > 0 && <Planung planer={planer} />}
        {spielerliste && planer.spiele.length === 0 && (
          <Leerzustand titel="Kein kommendes Spiel" aktion={zurPruefung}>
            Hol in der Prüfung die Spiele deiner Mannschaften aus DFBnet.
          </Leerzustand>
        )}
        {(spielerliste || wirdGeholt) && (
          <Spielerlisten planer={planer} onHolen={() => void holen()} />
        )}
      </>
    );
  }

  return (
    <Tafel titel="Kaderplaner">
      <div className={stil.stapel}>
        {fehler && (
          <Hinweis ton="fehler" dringend>
            {fehler}
          </Hinweis>
        )}
        {planer.pruefdienst !== "bereit" && (
          <Hinweis ton="warnung">
            {planer.pruefdienst === "fehlt"
              ? "Auf diesem HomePI ist kein Prüfdienst eingerichtet - hier lässt sich nichts ausrechnen."
              : "Der Prüfdienst hat sich seit über einer Minute nicht gemeldet. Läuft sein Container?"}
          </Hinweis>
        )}
        {inhalt}
      </div>
    </Tafel>
  );
}

// ── Spielerlisten ─────────────────────────────────────────────────────────

function Spielerlisten({ planer, onHolen }: { planer: Planer; onHolen: () => void }) {
  const holt = planer.mannschaften.some((m) => offen(m.auftrag));
  return (
    <Abschnitt id="spielerlisten" titel="Spielerlisten">
      <div className={stil.stapel}>
        <ul className={stil.hoehere} aria-label="Spielerlisten">
          {planer.mannschaften.map((m) => (
            <li key={m.id} className={stil.stapelEng}>
              <span>
                <strong>{m.name}</strong>{" "}
                <span className={stil.leise}>
                  {m.kader
                    ? `${m.kader.anzahl} Spieler, geholt ${wannGeprueft(m.kader.geholt)}`
                    : "noch nicht geholt"}
                </span>
              </span>
              {m.kader?.veraltet && !offen(m.auftrag) && (
                <Hinweis ton="warnung">
                  Seitdem wurde gespielt. Für die neuen Einsätze bitte neu holen.
                </Hinweis>
              )}
              {offen(m.auftrag) && (
                <Karte>
                  <Ablauf auftrag={m.auftrag} pruefdienst={planer.pruefdienst} />
                </Karte>
              )}
              {m.auftrag?.zustand === "gescheitert" && (
                <Hinweis ton="fehler" dringend>
                  {m.name}: {m.auftrag.meldung || "Die Spielerliste kam nicht."}
                </Hinweis>
              )}
            </li>
          ))}
        </ul>
        {!holt && (
          <div className={stil.knoepfe}>
            <Knopf groesse="sm" onClick={onHolen}>
              Spielerliste neu holen
            </Knopf>
          </div>
        )}
      </div>
    </Abschnitt>
  );
}

// ── Planung ───────────────────────────────────────────────────────────────

/** So lange auf weitere Haken warten, bevor gerechnet wird. */
const RUHE_MS = 250;
const TAKT_MS = 400;

const warte = (ms: number) => new Promise((weiter) => window.setTimeout(weiter, ms));

/** Rechnen lassen und das Ergebnis abholen. Bricht `signal` ab, kommt `null`. */
async function rechnen(
  passNr: string,
  spiele: string[],
  signal: AbortSignal,
): Promise<Simulation | null> {
  let auftrag = await starteSimulation(passNr, spiele);
  while (auftrag.zustand === "angefordert" || auftrag.zustand === "laeuft") {
    await warte(TAKT_MS);
    if (signal.aborted) return null;
    auftrag = await ladeAuftrag(auftrag.id, signal);
  }
  if (auftrag.zustand === "gescheitert") {
    throw new Error(auftrag.meldung || "Das ließ sich nicht ausrechnen.");
  }
  const ergebnis = await ladeSimulation(auftrag.id, signal);
  void verwerfeSimulation(auftrag.id).catch(() => undefined);
  return ergebnis;
}

function Planung({ planer }: { planer: Planer }) {
  const [passNr, setPassNr] = useState("");
  const [gewaehlt, setGewaehlt] = useState<string[]>([]);
  const [simulation, setSimulation] = useState<Simulation | null>(null);
  const [rechnet, setRechnet] = useState(false);
  const [fehler, setFehler] = useState("");
  // Eine neue Simulation löscht die vorige. Überholten sich zwei, löschte
  // die ältere die neuere - deshalb beginnt jede erst nach der letzten.
  const schlange = useRef<Promise<unknown>>(Promise.resolve());

  // Neu geholt heißt neu rechnen.
  const stand = planer.mannschaften.map((m) => m.kader?.geholt ?? "").join("|");
  const schluessel = gewaehlt.join("|");
  useEffect(() => {
    if (!passNr) return;
    const controller = new AbortController();
    const { signal } = controller;
    setRechnet(true);
    const lauf = async () => {
      await warte(RUHE_MS);
      if (signal.aborted) return;
      try {
        const ergebnis = await rechnen(
          passNr,
          schluessel ? schluessel.split("|") : [],
          signal,
        );
        if (signal.aborted || !ergebnis) return;
        setSimulation(ergebnis);
        setFehler("");
      } catch (f) {
        if (signal.aborted) return;
        setSimulation(null);
        setFehler(meldung(f));
      }
      setRechnet(false);
    };
    schlange.current = schlange.current.then(lauf);
    return () => controller.abort();
  }, [passNr, schluessel, stand]);

  function spielerWaehlen(neu: string) {
    setPassNr(neu);
    setGewaehlt([]);
    setSimulation(null);
    setFehler("");
  }

  const je = new Map(simulation?.spiele.map((s) => [s.spiel_id, s]));
  const namen = new Map(planer.mannschaften.map((m) => [m.id, m.name]));

  return (
    <>
      <div className={stil.spielerwahl}>
        <label className={stil.wahl}>
          <span className={stil.wahlName}>Spieler</span>
          <select
            className={stil.auswahl}
            value={passNr}
            onChange={(e) => spielerWaehlen(e.target.value)}
          >
            <option value="">Spieler wählen</option>
            {planer.spieler.map((s) => (
              <option key={s.pass_nr} value={s.pass_nr}>
                {s.name}
              </option>
            ))}
          </select>
        </label>
        {simulation?.u23 && <Etikett ton="akzent">U23</Etikett>}
      </div>

      {!passNr && (
        <p className={stil.leise}>
          Wähl einen Spieler. Dann hakst du an, in welchen Spielen er auflaufen soll, und
          siehst sofort, was das für die anderen heißt.
        </p>
      )}

      {fehler && (
        <Hinweis ton="fehler" dringend>
          {fehler}
        </Hinweis>
      )}

      {passNr && (
        <Abschnitt
          id="planspiele"
          titel="Wo spielt er?"
          beiwort={<span role="status">{rechnet ? "Wird ausgerechnet …" : ""}</span>}
        >
          <ul
            className={stil.spieler}
            aria-label="Kommende Spiele"
            aria-busy={rechnet || undefined}
          >
            {planer.spiele.map((s) => (
              <Planspiel
                key={s.id}
                spiel={s}
                mannschaft={
                  planer.mannschaften.length > 1 ? namen.get(s.mannschaft_id) : undefined
                }
                ergebnis={je.get(s.id)}
                gewaehlt={gewaehlt.includes(s.id)}
                onWahl={(ja) =>
                  setGewaehlt((alt) =>
                    ja ? [...alt, s.id] : alt.filter((id) => id !== s.id),
                  )
                }
              />
            ))}
          </ul>
        </Abschnitt>
      )}

      {passNr && simulation && (
        <Abschnitt
          id="frei-ab"
          titel="Frei ab"
          beiwort={
            gewaehlt.length > 0 ? "nach dem letzten angehakten Spiel" : "Stand heute"
          }
        >
          <ul className={stil.hoehere} aria-label="Frei ab">
            {simulation.mannschaften.map((m) => (
              <li key={m.mannschaft_id} className={stil.hoehereEintrag}>
                <span>{namen.get(m.mannschaft_id)}</span>
                <strong>{freiAb(m.frei_ab, simulation.ab)}</strong>
              </li>
            ))}
          </ul>
        </Abschnitt>
      )}
    </>
  );
}

function freiAb(tag: string | null, heute: string): string {
  if (!tag) return "in den nächsten zwei Wochen nicht";
  return tag <= heute ? "keine Sperre" : `ab ${tagDeutsch(tag)}`;
}

const URTEIL: Record<Urteil, { wort: string; ton: "gut" | "warnung" | "fehler" }> = {
  spielberechtigt: { wort: "darf spielen", ton: "gut" },
  pruefen: { wort: "bitte prüfen", ton: "warnung" },
  nicht_spielberechtigt: { wort: "darf nicht", ton: "fehler" },
};

function Planspiel({
  spiel,
  mannschaft,
  ergebnis,
  gewaehlt,
  onWahl,
}: {
  spiel: PlanerSpiel;
  /** Nur bei mehreren Mannschaften: für welche das Spiel zählt. */
  mannschaft: string | undefined;
  ergebnis: SimulationSpiel | undefined;
  gewaehlt: boolean;
  onWahl: (ja: boolean) => void;
}) {
  const urteil = ergebnis && URTEIL[ergebnis.urteil];
  return (
    <li className={stil.spielerZeile}>
      <div className={stil.planKopf}>
        <label className={stil.planWahl}>
          <input
            type="checkbox"
            checked={gewaehlt}
            onChange={(e) => onWahl(e.target.checked)}
          />
          <span className={stil.spielZelle}>
            <span className={stil.leise}>
              {tagDeutsch(spiel.datum)}
              {spiel.uhrzeit ? `, ${spiel.uhrzeit} Uhr` : ""}
              {mannschaft ? ` · ${mannschaft}` : ""}
            </span>
            <span className={stil.paarung}>{paarung(spiel)}</span>
          </span>
        </label>
        {urteil && <Etikett ton={urteil.ton}>{urteil.wort}</Etikett>}
      </div>
      {ergebnis?.befunde.map((b, i) => (
        <BefundZeile key={`${b.regel}-${i}`} befund={b} />
      ))}
      {ergebnis?.hinweise.map((text) => (
        <p key={text} className={stil.leise}>
          {text}
        </p>
      ))}
      {ergebnis?.urteil === "nicht_spielberechtigt" && (
        <p>
          {ergebnis.frei_ab
            ? `Frei ab ${tagDeutsch(ergebnis.frei_ab)}.`
            : "In den nächsten zwei Wochen nicht frei."}
        </p>
      )}
    </li>
  );
}
