import { type ReactNode, useCallback, useEffect, useRef, useState } from "react";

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
import {
  type Regeldatei,
  aendereRegeldatei,
  entferneRegeldatei,
  ladeRegeldatei,
  ladeRegeldateien,
  speichereRegeldatei,
} from "./api";
import { Quelltexteditor } from "./Quelltexteditor";
import stil from "./StaffelpilotSeite.module.css";
import { meldung } from "../../api/client";
import { useDarf } from "../../anmeldung/kontext";

/** Was das Gateway als Dateinamen annimmt. Dieselbe Prüfung dort, nicht hier. */
const NAME_MUSTER = /^[0-9A-Za-z_]+\.py$/;

/**
 * Der Quelltext der Prüfungen — hochladen, ändern, entfernen.
 *
 * Bisher lagen die dreißig Prüfungen der Spielordnung nur in einem Band am
 * Prüfdienst. Wer eine ändern wollte, brauchte eine Konsole auf dem Pi.
 *
 * **Das ist ausführbarer Code.** Er läuft im Prüfdienst, in dessen Container,
 * mit dessen Rechten. Schreiben darf nur ein Verwalter; das Gateway weist
 * alles andere ab.
 *
 * Getrennt von der Regelübersicht, und das ist Absicht: dort steht, *was*
 * geprüft wird und ob es gemeldet werden soll — hier steht, *wie* geprüft
 * wird. Das eine ist eine Entscheidung, das andere ein Programm.
 */
export function RegeldateienTafel({
  eingebettet = false,
  anspringen = false,
}: {
  eingebettet?: boolean;
  anspringen?: boolean;
} = {}) {
  const [dateien, setDateien] = useState<Regeldatei[] | null>(null);
  // Regeldateien sind Programmcode, der im Prüfdienst mit dessen Konto läuft:
  // wer sie schreibt, käme an die DFBnet-Zugänge aller Staffelleiter
  // (Sicherheitsprüfung am 03.12.2026). Schreiben darf deshalb nur, wer auch
  // die Verwaltung bedient - geprüft im Backend, hier nur nicht angeboten.
  const darfVerwalten = useDarf("staffelpilot", "verwalter");
  const darfBetreiben = useDarf("verwaltung", "verwalter");
  const schreiben = darfVerwalten && darfBetreiben;
  const [fehler, setFehler] = useState("");
  const [offen, setOffen] = useState<string | null>(null);

  const laden = useCallback(async (signal?: AbortSignal) => {
    try {
      setDateien(await ladeRegeldateien(signal));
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

  async function handeln(tun: () => Promise<unknown>) {
    setFehler("");
    try {
      await tun();
      await laden();
    } catch (f) {
      setFehler(meldung(f));
    }
  }

  if (fehler && dateien === null) {
    return (
      <Huelle eingebettet={eingebettet} anspringen={anspringen}>
        <Hinweis ton="fehler" dringend>
          {fehler}
        </Hinweis>
      </Huelle>
    );
  }

  if (dateien === null) {
    return (
      <Huelle eingebettet={eingebettet} anspringen={anspringen}>
        <div role="status" aria-label="Regeldateien werden geladen">
          <Platzhalter breite="100%" hoehe="10rem" />
        </div>
      </Huelle>
    );
  }

  return (
    <Huelle eingebettet={eingebettet} anspringen={anspringen}>
      <Karte className={stil.stapel}>
        <p className={stil.vorgangHinweis}>
          Der Quelltext der Prüfungen. Er wird im Prüfdienst ausgeführt — vor jedem Lauf
          schreibt er sich die Dateien von hier in seinen Ordner. Was hier steht, ist die
          Wahrheit; der Ordner ist die Kopie.
        </p>
        <Hinweis ton="warnung">
          Das ist ausführbarer Code und kein Formular. Eine Datei mit einem Fehler darin
          lässt der Prüfdienst stehen und meldet sie als fehlerhafte Regel — sie reißt
          keinen Lauf um, aber sie prüft auch nichts.
        </Hinweis>
        {schreiben ? (
          <Hochladen
            onFertig={(name, inhalt) => handeln(() => speichereRegeldatei(name, inhalt))}
          />
        ) : (
          <Hinweis beschriftung="Nur ansehen">
            Ändern, hochladen und entfernen darf nur, wer auch die Verwaltung bedient -
            denn dieser Code läuft im Prüfdienst und kommt dort an die Zugänge aller
            Staffelleiter.
          </Hinweis>
        )}
      </Karte>

      {fehler && (
        <Hinweis ton="fehler" dringend>
          {fehler}
        </Hinweis>
      )}

      {dateien.length === 0 ? (
        <Leerzustand titel="Noch keine Regeldateien">
          Beim ersten Prüflauf übergibt der Prüfdienst seine mitgelieferten Prüfungen
          hierher — danach stehen sie hier und lassen sich bearbeiten. Einmalig: was hier
          gelöscht wird, bietet er nicht wieder an.
        </Leerzustand>
      ) : (
        <ul className={stil.liste} aria-label="Regeldateien">
          {dateien.map((d) => (
            <li key={d.id}>
              <DateiKarte
                datei={d}
                schreiben={schreiben}
                offen={offen === d.id}
                onOeffnen={() => setOffen(offen === d.id ? null : d.id)}
                onSpeichern={(inhalt) =>
                  handeln(() => aendereRegeldatei(d.id, { inhalt }))
                }
                onSchalten={() =>
                  handeln(() => aendereRegeldatei(d.id, { aktiv: !d.aktiv }))
                }
                onEntfernen={() => handeln(() => entferneRegeldatei(d.id))}
              />
            </li>
          ))}
        </ul>
      )}
    </Huelle>
  );
}

/**
 * Eine Datei vom Rechner holen.
 *
 * Hochladen statt tippen: so kommt eine Regel aus der alten Anwendung ohne
 * Umweg herüber, und niemand muss zweihundert Zeilen in ein Textfeld
 * einfügen.
 */
function Hochladen({
  onFertig,
}: {
  onFertig: (name: string, inhalt: string) => Promise<void>;
}) {
  const feld = useRef<HTMLInputElement>(null);
  const [laeuft, setLaeuft] = useState(false);
  const [abgelehnt, setAbgelehnt] = useState("");

  async function gewaehlt(dateien: FileList | null) {
    const datei = dateien?.[0];
    if (!datei) return;
    setAbgelehnt("");

    if (!NAME_MUSTER.test(datei.name)) {
      // Vor dem Hochladen und nicht erst danach: der Name wird zu einem Pfad
      // im Ordner des Prüfdienstes, und ein Leerzeichen darin wäre eine
      // Datei, die der Lader übersieht.
      setAbgelehnt(
        `„${datei.name}" geht nicht. Erlaubt sind Ziffern, Buchstaben und Unterstrich, ` +
          "dazu die Endung .py — zum Beispiel 90_eigene.py.",
      );
      if (feld.current) feld.current.value = "";
      return;
    }

    setLaeuft(true);
    try {
      await onFertig(datei.name, await datei.text());
    } finally {
      setLaeuft(false);
      if (feld.current) feld.current.value = "";
    }
  }

  return (
    <>
      <label className={stil.textfeldEtikett}>
        Datei hochladen
        <input
          ref={feld}
          type="file"
          accept=".py,text/x-python"
          onChange={(e) => void gewaehlt(e.target.files)}
          disabled={laeuft}
        />
      </label>
      {abgelehnt && <Hinweis ton="warnung">{abgelehnt}</Hinweis>}
    </>
  );
}

function DateiKarte({
  datei,
  schreiben,
  offen,
  onOeffnen,
  onSpeichern,
  onSchalten,
  onEntfernen,
}: {
  datei: Regeldatei;
  schreiben: boolean;
  offen: boolean;
  onOeffnen: () => void;
  onSpeichern: (inhalt: string) => Promise<void>;
  onSchalten: () => Promise<void>;
  onEntfernen: () => Promise<void>;
}) {
  const [inhalt, setInhalt] = useState<string | null>(null);
  const [fragtNach, setFragtNach] = useState(false);

  useEffect(() => {
    if (!offen) return;
    const controller = new AbortController();
    ladeRegeldatei(datei.id, controller.signal)
      .then((d) => setInhalt(d.inhalt))
      .catch(() => {
        // Der Fehler steht schon über der Liste; hier bliebe er zweimal.
      });
    return () => controller.abort();
  }, [offen, datei.id]);

  return (
    <Karte className={stil.stapel}>
      <button
        type="button"
        className={stil.kopf}
        onClick={onOeffnen}
        aria-expanded={offen}
      >
        <span className={stil.paarung}>{datei.name}</span>
        <span className={stil.zeile}>
          <Etikett mono>{datei.zeilen} Zeilen</Etikett>
          <Etikett ton={datei.aktiv ? "gut" : "neutral"}>
            {datei.aktiv ? "läuft" : "stillgelegt"}
          </Etikett>
        </span>
      </button>

      {offen && (
        <div className={stil.detail}>
          {inhalt === null ? (
            <Platzhalter breite="100%" hoehe="12rem" />
          ) : !schreiben ? (
            <>
              <span className={stil.textfeldEtikett}>Quelltext</span>
              <pre className={stil.quelltextLesen}>{inhalt}</pre>
            </>
          ) : (
            <>
              <span className={stil.textfeldEtikett}>Quelltext</span>
              <Quelltexteditor wert={inhalt} onAendern={setInhalt} />

              <div className={stil.knoepfe}>
                <Knopf groesse="sm" onClick={() => void onSpeichern(inhalt)}>
                  Speichern
                </Knopf>
                <Knopf
                  groesse="sm"
                  auspraegung="sekundaer"
                  onClick={() => void onSchalten()}
                >
                  {datei.aktiv ? "Stilllegen" : "Wieder einschalten"}
                </Knopf>
                {fragtNach ? (
                  <>
                    <Knopf
                      groesse="sm"
                      auspraegung="leise"
                      onClick={() => void onEntfernen()}
                    >
                      Wirklich entfernen
                    </Knopf>
                    <Knopf
                      groesse="sm"
                      auspraegung="leise"
                      onClick={() => setFragtNach(false)}
                    >
                      Abbrechen
                    </Knopf>
                  </>
                ) : (
                  <Knopf
                    groesse="sm"
                    auspraegung="leise"
                    onClick={() => setFragtNach(true)}
                  >
                    Entfernen
                  </Knopf>
                )}
              </div>

              <p className={stil.vorgangHinweis}>
                Gilt ab dem nächsten Prüflauf — der Prüfdienst holt sich die Dateien,
                bevor er anfängt. Befunde aus früheren Läufen bleiben stehen: entfernt
                heißt „wird nicht mehr geprüft" und nicht „ist nie passiert".
              </p>
            </>
          )}
        </div>
      )}
    </Karte>
  );
}

/**
 * Eigene Seite oder Abschnitt einer anderen. Seit dem 30.11.2026 steht
 * Regeldateien unter „Regeln“ -- die alte Adresse springt dorthin (`anspringen`).
 */
function Huelle({
  eingebettet,
  anspringen,
  children,
}: {
  eingebettet: boolean;
  anspringen: boolean;
  children: ReactNode;
}) {
  const ort = useRef<HTMLDivElement>(null);
  useEffect(() => {
    if (!anspringen) return;
    // Nachfassen: was darueber steht, laedt eigenstaendig und schiebt den
    // Abschnitt nach unten, nachdem er schon angesprungen war.
    const springen = () => ort.current?.scrollIntoView?.({ block: "start" });
    const zeiten = [0, 400, 1200, 2500].map((ms) => window.setTimeout(springen, ms));
    return () => zeiten.forEach((z) => window.clearTimeout(z));
  }, [anspringen]);
  if (!eingebettet) return <Tafel titel="Regeldateien">{children}</Tafel>;
  return (
    <div ref={ort} id="regeldateien">
      <Abschnitt titel="Regeldateien" regel>
        {children}
      </Abschnitt>
    </div>
  );
}
