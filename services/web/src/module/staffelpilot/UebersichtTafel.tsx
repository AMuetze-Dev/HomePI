import { useCallback, useEffect, useState } from "react";

import { Hinweis, Knopf, Leerzustand, Platzhalter } from "../../ui";
import {
  type Auftrag,
  type UebertragungStand,
  type Zusammenfassung,
  ladeOffenenAuftrag,
  ladeUebertragung,
  ladeZusammenfassung,
} from "./api";
import { wartesatz } from "./ergebnis";
import eigen from "./UebersichtTafel.module.css";
import { meldung } from "../../api/client";

/** Die Wege, in der Reihenfolge eines Spieltags. */
const WEGE = [
  {
    ziel: "spiele",
    wort: "Spielprüfung",
    satz: "Befunde entscheiden, Spiele abhaken, Freigaben vormerken.",
  },
  {
    ziel: "prueflauf",
    wort: "Prüflauf",
    satz: "Spielberichte aus DFBnet holen und prüfen lassen.",
  },
  {
    ziel: "statistik",
    wort: "Statistik",
    satz: "Karten je Mannschaft und Spieler, Befunde der Saison.",
  },
  {
    ziel: "vorgaenge",
    wort: "Vorgänge",
    satz: "Mahnungen und Anträge ans Sportgericht.",
  },
  {
    ziel: "regeln",
    wort: "Regeln",
    satz: "Was geprüft wird, mit Fristen und Quelltext.",
  },
  {
    ziel: "leitfaden",
    wort: "Leitfaden",
    satz: "Wie das alles zusammenhängt.",
  },
] as const;

/**
 * Die Startseite. Seit dem 30.11.2026 kein zweites Armaturenbrett mehr:
 * gearbeitet wird in der Spielprüfung, gezählt in der Statistik. Hier steht,
 * wohin es geht -- und in einer Zeile, ob etwas wartet.
 */
export function UebersichtTafel({ onWechsel }: { onWechsel: (reiter: string) => void }) {
  const [werte, setWerte] = useState<Zusammenfassung | null>(null);
  const [auftrag, setAuftrag] = useState<Auftrag | null>(null);
  const [uebertragung, setUebertragung] = useState<UebertragungStand | null>(null);
  const [fehler, setFehler] = useState("");

  const laden = useCallback(async (signal?: AbortSignal) => {
    try {
      const [zahlen, offen, stand] = await Promise.all([
        ladeZusammenfassung(signal),
        ladeOffenenAuftrag(signal),
        ladeUebertragung(signal),
      ]);
      setWerte(zahlen);
      setAuftrag(offen);
      setUebertragung(stand);
    } catch (f) {
      if (signal?.aborted) return;
      setFehler(meldung(f));
    }
  }, []);

  useEffect(() => {
    const controller = new AbortController();
    void laden(controller.signal);
    return () => controller.abort();
  }, [laden]);

  return (
    <div className={eigen.seite}>
      <header className={eigen.kopf}>
        <p className={eigen.oberzeile}>Spielberichte prüfen nach der Spielordnung</p>
        <h1 className={eigen.titel}>StaffelPilot</h1>
        <p className={eigen.unterzeile}>
          Er liest die Berichte deiner Staffeln aus DFBnet und legt dir vor, was auffällt.
          Was daraus wird, entscheidest du.
        </p>
        <Lage werte={werte} auftrag={auftrag} fehler={fehler} onWechsel={onWechsel} />
      </header>

      {uebertragung !== null && uebertragung.fehler > 0 && (
        <Hinweis ton="fehler" dringend>
          {uebertragung.fehler}{" "}
          {uebertragung.fehler === 1 ? "Übertragung ist" : "Übertragungen sind"}{" "}
          gescheitert. Sie stehen unter Prüflauf.
        </Hinweis>
      )}

      {werte !== null && werte.staffeln_aktiv === 0 && (
        <Leerzustand
          titel="Keine aktive Staffel"
          aktion={
            <span className={eigen.knoepfe}>
              <Knopf onClick={() => onWechsel("staffeln")}>Staffeln verwalten</Knopf>
              <Knopf auspraegung="leise" onClick={() => onWechsel("leitfaden")}>
                Leitfaden lesen
              </Knopf>
            </span>
          }
        >
          Ohne Staffel kommen keine Spielberichte herein. Leg die erste an — Name und
          Spielklasse genau so, wie sie in DFBnet heißen.
        </Leerzustand>
      )}

      <ul className={eigen.wege} aria-label="Wohin">
        {WEGE.map((weg) => (
          <li key={weg.ziel}>
            <button
              type="button"
              className={eigen.weg}
              onClick={() => onWechsel(weg.ziel)}
            >
              <span className={eigen.wegWort}>
                {weg.wort}
                <span className={eigen.pfeil} aria-hidden="true">
                  →
                </span>
              </span>
              <span className={eigen.wegSatz}>{weg.satz}</span>
            </button>
          </li>
        ))}
      </ul>
    </div>
  );
}

/** Die eine Zeile unter der Überschrift: wartet etwas, läuft etwas? */
function Lage({
  werte,
  auftrag,
  fehler,
  onWechsel,
}: {
  werte: Zusammenfassung | null;
  auftrag: Auftrag | null;
  fehler: string;
  onWechsel: (reiter: string) => void;
}) {
  if (fehler) {
    return (
      <Hinweis ton="fehler" dringend>
        {fehler}
      </Hinweis>
    );
  }
  if (werte === null) {
    // Platz halten: die Zeile kommt nach, ohne dass die Wege darunter springen.
    return (
      <div role="status" aria-label="Stand wird geladen">
        <Platzhalter breite="16rem" hoehe="2.75rem" />
      </div>
    );
  }
  return (
    <div className={eigen.lage}>
      {werte.offen > 0 ? (
        <Knopf onClick={() => onWechsel("spiele")}>
          {werte.offen}{" "}
          {werte.offen === 1 ? "Spielbericht wartet" : "Spielberichte warten"} auf dich
        </Knopf>
      ) : (
        <span className={eigen.ruhe}>Nichts zu prüfen.</span>
      )}
      {auftrag !== null && (
        <span className={eigen.auftrag}>
          {auftrag.art === "pruflauf" ? "Prüflauf" : "Auftrag"}{" "}
          {auftrag.zustand === "laeuft" ? "läuft" : "wartet"} · {auftrag.fortschritt} %
          {auftrag.zustand !== "laeuft" && ` · ${wartesatz(auftrag.vor_dir)}`}
        </span>
      )}
    </div>
  );
}
