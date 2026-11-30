import { useCallback, useEffect, useState } from "react";

import { Etikett, Hinweis, Karte, Knopf, Platzhalter } from "../../ui";
import { type Mannschaft, ladeMannschaften, speichereMannschaften } from "./api";
import stil from "./StaffelpilotSeite.module.css";
import { meldung } from "../../api/client";

/**
 * Welche Mannschaft eines Vereins über welcher steht.
 *
 * DFBnet liefert das nicht mit — es wird aus dem Namenszusatz geraten. Ein
 * falscher Schluss fällt nicht laut auf: er ändert still, wessen Einsätze als
 * Stammspieler zählen, und damit prüft eine Regel leise das Falsche. Deshalb
 * steht hier ausdrücklich „geraten“ oder „bestätigt“, und deshalb lässt sich
 * jede Zuordnung von Hand setzen.
 *
 * Sitzt in der Staffelkarte: eine Staffel wird einmal im Jahr eingerichtet,
 * und dazu gehört, wer darin spielt.
 */
export function MannschaftenListe({ staffelId }: { staffelId: string }) {
  const [mannschaften, setMannschaften] = useState<Mannschaft[] | null>(null);
  const [fehler, setFehler] = useState("");

  const laden = useCallback(async (id: string, signal?: AbortSignal) => {
    try {
      setMannschaften(await ladeMannschaften(id, signal));
    } catch (f) {
      if (signal?.aborted) return;
      setFehler(meldung(f));
    }
  }, []);

  useEffect(() => {
    const controller = new AbortController();
    void laden(staffelId, controller.signal);
    return () => controller.abort();
  }, [laden, staffelId]);

  async function setzen(geaendert: Mannschaft[]) {
    setFehler("");
    try {
      setMannschaften(
        await speichereMannschaften(
          staffelId,
          // `bestaetigt` mit: eine leere Liste ohne ihn heisst fuer das
          // Backend "noch nicht gesagt", und es behielt die alte -- die
          // letzte hoehere Mannschaft liess sich nicht abwaehlen (gemeldet am
          // 30.11.2026). Die uebrigen behalten ihren Stand.
          geaendert.map((m) => ({
            name: m.name,
            ist_sg: m.ist_sg,
            hoehere: m.hoehere,
            bestaetigt: m.bestaetigt,
          })),
        ),
      );
    } catch (f) {
      setFehler(meldung(f));
    }
  }

  if (fehler && mannschaften === null) {
    // Sonst steht hier ewig ein Platzhalter und niemand erfaehrt, warum.
    return (
      <Hinweis ton="fehler" dringend>
        {fehler}
      </Hinweis>
    );
  }

  if (mannschaften === null) {
    return (
      <div role="status" aria-label="Mannschaften werden geladen">
        <Platzhalter breite="100%" hoehe="6rem" />
      </div>
    );
  }

  return (
    <>
      {fehler && (
        <Hinweis ton="fehler" dringend>
          {fehler}
        </Hinweis>
      )}

      {mannschaften.length === 0 ? (
        <p className={stil.vorgangHinweis}>
          Noch keine Mannschaften gemeldet. Sie kommen mit „Saisondaten holen“ aus DFBnet
          — oder über <code>PUT /staffelpilot/staffeln/&lt;id&gt;/mannschaften</code>.
        </p>
      ) : (
        <ul className={stil.liste} aria-label="Mannschaften">
          {/* Am Namen, nicht an der Kennung: das Backend legt die
              Mannschaften beim Speichern neu an, und an `id` klappte die
              Karte nach jedem Entfernen zu. */}
          {mannschaften.map((m) => (
            <li key={m.name}>
              <MannschaftKarte
                mannschaft={m}
                alle={mannschaften}
                onSetzen={(hoehere) =>
                  void setzen(
                    mannschaften.map((x) =>
                      x.id === m.id ? { ...x, hoehere, bestaetigt: true } : x,
                    ),
                  )
                }
              />
            </li>
          ))}
        </ul>
      )}
    </>
  );
}

function MannschaftKarte({
  mannschaft,
  alle,
  onSetzen,
}: {
  mannschaft: Mannschaft;
  alle: Mannschaft[];
  onSetzen: (hoehere: string[]) => void;
}) {
  const [offen, setOffen] = useState(false);
  const [eingabe, setEingabe] = useState("");
  const andere = alle.filter((x) => x.name !== mannschaft.name);

  function umschalten(name: string) {
    const drin = mannschaft.hoehere.includes(name);
    onSetzen(
      drin
        ? mannschaft.hoehere.filter((x) => x !== name)
        : [...mannschaft.hoehere, name].sort(),
    );
  }

  function hinzufuegen() {
    const name = eingabe.trim();
    if (!name || mannschaft.hoehere.includes(name)) {
      setEingabe("");
      return;
    }
    onSetzen([...mannschaft.hoehere, name].sort());
    setEingabe("");
  }

  /**
   * Was weder in dieser Staffel spielt noch schon eingetragen ist.
   *
   * „Dresdner SC 1898 2" und „Dresdner SC 1898" stehen höherklassig und
   * tauchen deshalb in dieser Staffel gar nicht auf — ankreuzen ließ sich
   * vorher nur, wer hier mitspielt, und damit war § 68 für genau die Fälle
   * blind, um die es geht.
   */
  const offeneVorschlaege = mannschaft.vorschlaege.filter(
    (v) => !mannschaft.hoehere.includes(v) && !andere.some((x) => x.name === v),
  );

  return (
    <Karte blank>
      <button
        type="button"
        className={stil.kopf}
        onClick={() => setOffen(!offen)}
        aria-expanded={offen}
      >
        <span className={stil.paarung}>{mannschaft.name}</span>
        <span className={stil.zeile}>
          {mannschaft.ist_sg && <Etikett>SG</Etikett>}
          <Etikett ton={mannschaft.bestaetigt ? "gut" : "warnung"}>
            {mannschaft.bestaetigt ? "bestätigt" : "geraten"}
          </Etikett>
          {mannschaft.unsicher && <Etikett ton="fehler">prüfen</Etikett>}
        </span>
      </button>

      <p className={stil.vorgangHinweis}>
        {mannschaft.hoehere.length === 0
          ? "Keine höherklassige Mannschaft dieses Vereins."
          : `Darüber: ${mannschaft.hoehere.join(", ")}`}
      </p>

      {offen && (
        <div className={stil.befunde}>
          <p className={stil.vorgangHinweis}>
            Welche Mannschaften desselben Vereins spielen höherklassig? Die Antwort
            entscheidet, wessen Einsätze als Stammspieler zählen — bei einer
            Spielgemeinschaft rät der Name falsch.
          </p>
          {/* Was schon eingetragen ist -- und wieder weg kann. Ohne diese
              Liste sah man eine von Hand eingetippte Mannschaft nur im Satz
              darueber und wurde sie nie wieder los. */}
          {mannschaft.hoehere.length > 0 && (
            <ul className={stil.chips} aria-label={`Darüber: ${mannschaft.name}`}>
              {mannschaft.hoehere.map((name) => (
                <li key={name}>
                  <button
                    type="button"
                    className={stil.chip}
                    onClick={() => umschalten(name)}
                    aria-label={`${name} entfernen`}
                  >
                    {name}
                    <span aria-hidden="true">×</span>
                  </button>
                </li>
              ))}
            </ul>
          )}

          {/* Keine Mannschaften dieser Staffel zum Ankreuzen: wer in
              derselben Liga spielt, steht nicht darueber. Angeboten, wurden
              sie angekreuzt, und die Stammspielerregel zaehlte Ligaspiele als
              Einsaetze oben (gemeldet am 30.11.2026). */}

          {/* Vorschlaege aus dem Namen: "Dresdner SC 1898 3" -> die 2 und die
              Erste. Sie spielen hoeherklassig und stehen deshalb nicht in
              dieser Staffel. */}
          {offeneVorschlaege.length > 0 && (
            <>
              <p className={stil.vorgangHinweis}>
                Aus dem Namen abgeleitet — nur ein Vorschlag:
              </p>
              <div className={stil.filterZeile}>
                {offeneVorschlaege.map((v) => (
                  <Knopf
                    key={v}
                    groesse="sm"
                    auspraegung="sekundaer"
                    onClick={() => umschalten(v)}
                  >
                    + {v}
                  </Knopf>
                ))}
              </div>
            </>
          )}

          {/* Das Textfeld. Fuer die Spielgemeinschaft gibt es keinen anderen
              Weg: "SpG Kickers 2 / Hafen 2" gehoert zwei Vereinen, und ueber
              ihr stehen "FV Loebtauer Kickers" und "FV Hafen Dresden" --
              keiner der Namen steckt im Namen der SG. */}
          <div className={stil.werkzeugleiste}>
            <input
              type="text"
              className={stil.suchfeld}
              aria-label="Höherklassige Mannschaft eintragen"
              placeholder="Name genau wie in DFBnet"
              value={eingabe}
              onChange={(e) => setEingabe(e.target.value)}
              onKeyDown={(e) => {
                if (e.key === "Enter") {
                  e.preventDefault();
                  hinzufuegen();
                }
              }}
            />
            <Knopf groesse="sm" onClick={hinzufuegen} disabled={!eingabe.trim()}>
              Eintragen
            </Knopf>
          </div>
        </div>
      )}
    </Karte>
  );
}
