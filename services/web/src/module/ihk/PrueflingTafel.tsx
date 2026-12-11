import { useCallback, useEffect, useRef, useState } from "react";
import { Link } from "react-router-dom";

import {
  Etikett,
  Feld,
  Hinweis,
  Karte,
  KnopfVerweis,
  Knopf,
  Schalter,
  Segmentwahl,
  Tafel,
} from "../../ui";
import * as api from "./api";
import { DokuFormular, PraesiFormular } from "./Bewertung";
import { Dokumente } from "./Dokumente";
import { GesamtFormular } from "./Gesamt";
import { ZitatBereich } from "./Zitat";
import { Lade } from "./IhkSeite";
import stil from "./IhkSeite.module.css";
import { datum, meldung, note, punkte } from "./zeit";

type Reiter = "doku" | "praesi" | "gesamt";

const REITER = [
  // Kurz, weil alle drei bei 375 px nebeneinander passen müssen.
  { wert: "doku", wort: "Dokumentation" },
  { wert: "praesi", wort: "Präsentation" },
  { wert: "gesamt", wort: "Gesamt" },
] as const;

/**
 * Neben dem Raster ist Platz für das Dokument erst ab Tabletbreite. Auf dem
 * Telefon stünde es davor und schöbe das Raster um eine Bildschirmhöhe nach
 * unten - dort beginnt es ausgeblendet und lässt sich zuschalten.
 */
function dokumentAnfangsSichtbar(): boolean {
  return (
    typeof window.matchMedia !== "function" ||
    window.matchMedia("(width >= 48rem)").matches
  );
}

const STATUS: { schluessel: keyof api.Status; wort: string }[] = [
  { schluessel: "kontrolliert", wort: "Kontrolliert" },
  { schluessel: "abgestimmt", wort: "Abgestimmt" },
];

/** Was eine Ansicht braucht, um etwas am Prüfling zu ändern. */
export type Aendern = (aktion: () => Promise<api.Pruefling>) => Promise<boolean>;

export function PrueflingTafel({ prueflingId }: { prueflingId: string }) {
  const [katalog, setKatalog] = useState<api.Katalog | null>(null);
  const [pruefling, setPruefling] = useState<api.Pruefling | null>(null);
  const [ladefehler, setLadefehler] = useState("");
  // Getrennt vom Ladefehler: eine abgelehnte Punktzahl darf das Raster nicht
  // gegen eine Fehlerseite austauschen.
  const [fehler, setFehler] = useState("");
  // Sichtbar, dass gespeichert wurde: Ohne Speichern-Knopf ist das sonst
  // nur ein Versprechen.
  const [gespeichert, setGespeichert] = useState<"laeuft" | Date | null>(null);
  const [reiter, setReiter] = useState<Reiter>("doku");
  const [mitDokument, setMitDokument] = useState(dokumentAnfangsSichtbar);
  const [abgleich, setzeAbgleich] = useState({ spalten: true, nurAbweichungen: false });
  const sicht = { ...abgleich, setze: setzeAbgleich };
  const kette = useRef<Promise<unknown>>(Promise.resolve());

  const laden = useCallback(
    async (signal?: AbortSignal) => {
      try {
        const [k, p] = await Promise.all([
          api.ladeKatalog(signal),
          api.ladePruefling(prueflingId, signal),
        ]);
        setKatalog(k);
        setPruefling(p);
      } catch (e) {
        if (signal?.aborted) return;
        setLadefehler(meldung(e));
      }
    },
    [prueflingId],
  );

  useEffect(() => {
    const steuerung = new AbortController();
    void laden(steuerung.signal);
    return () => steuerung.abort();
  }, [laden]);

  // Eine Änderung nach der anderen: Das Backend liest die Bewertung, ändert
  // sie und schreibt sie zurück. Zwei zugleich - beim Abtippen der fremden
  // Punkte leicht passiert - überschrieben einander.
  const aendern: Aendern = useCallback((aktion) => {
    setFehler("");
    setGespeichert("laeuft");
    const lauf = kette.current.then(async () => {
      try {
        setPruefling(await aktion());
        setGespeichert(new Date());
        return true;
      } catch (e) {
        setFehler(meldung(e));
        setGespeichert(null);
        return false;
      }
    });
    kette.current = lauf;
    return lauf;
  }, []);

  if (ladefehler) {
    return (
      <Tafel titel="Prüfling">
        <Link to="?" className={stil.zurueck}>
          ← Alle Prüfungstage
        </Link>
        <Hinweis ton="fehler" dringend>
          {ladefehler}
        </Hinweis>
      </Tafel>
    );
  }
  if (!katalog || !pruefling) return <Lade titel="Prüfling" />;

  const p = pruefling;
  const { doku, praesentation } = p.auswertung;

  return (
    <Tafel
      titel={p.name}
      beiwort={
        <>
          Doku {punkte(doku.gesamt)} P · Note {note(doku.note)} · Präsentation{" "}
          {punkte(praesentation.gesamt)} P · Note {note(praesentation.note)}
        </>
      }
      aktionen={
        <>
          <Knopf
            groesse="sm"
            auspraegung="leise"
            onClick={() => setMitDokument((an) => !an)}
          >
            {mitDokument ? "Dokument ausblenden" : "Dokument zeigen"}
          </Knopf>
          <KnopfVerweis groesse="sm" href={api.korrekturbogenAdresse(p.id)} download>
            Korrekturbogen (PDF)
          </KnopfVerweis>
        </>
      }
    >
      <Link to={`?offen=${encodeURIComponent(p.tag.id)}`} className={stil.zurueck}>
        ← Prüfungstage · {datum(p.tag.datum)}
      </Link>

      <ZitatBereich>
        <div className={mitDokument ? stil.arbeitsflaeche : undefined}>
          {mitDokument && (
            <div className={stil.dokumentspalte}>
              <Dokumente pruefling={p} onGeaendert={() => laden()} onFehler={setFehler} />
            </div>
          )}

          <div className={stil.stapel}>
            {/* In der Spalte des Rasters, nicht darüber: Klebend über die
              ganze Breite deckte sie sonst das Dokument zu. */}
            {fehler && (
              <div className={stil.klebend}>
                <Hinweis ton="fehler" dringend>
                  {fehler}
                </Hinweis>
              </div>
            )}
            <Stammdaten pruefling={p} aendern={aendern} katalog={katalog} />

            <div className={stil.reiterzeile}>
              <Segmentwahl
                beschriftung="Bewertungsteil"
                optionen={REITER}
                wert={reiter}
                beiWahl={setReiter}
              />
              <span role="status" className={stil.gespeichert}>
                {gespeichert === "laeuft"
                  ? "Speichert …"
                  : gespeichert
                    ? `Gespeichert ✓ ${gespeichert.toLocaleTimeString("de-DE")}`
                    : ""}
              </span>
            </div>

            {reiter === "doku" && (
              <DokuFormular
                katalog={katalog}
                pruefling={p}
                aendern={aendern}
                sicht={sicht}
              />
            )}
            {reiter === "praesi" && (
              <PraesiFormular
                katalog={katalog}
                pruefling={p}
                aendern={aendern}
                sicht={sicht}
              />
            )}
            {reiter === "gesamt" && (
              <GesamtFormular katalog={katalog} pruefling={p} aendern={aendern} />
            )}
          </div>
        </div>
      </ZitatBereich>
    </Tafel>
  );
}

function Stammdaten({
  pruefling: p,
  aendern,
  katalog,
}: {
  pruefling: api.Pruefling;
  aendern: Aendern;
  katalog: api.Katalog;
}) {
  const [name, setName] = useState(p.name);
  const [ident, setIdent] = useState(p.ident);

  useEffect(() => setName(p.name), [p.name]);
  useEffect(() => setIdent(p.ident), [p.ident]);

  return (
    <Karte>
      <div className={stil.stammdaten}>
        <Feld
          beschriftung="Name"
          value={name}
          onChange={(e) => setName(e.target.value)}
          onBlur={() => {
            if (name.trim() && name.trim() !== p.name) {
              void aendern(() => api.aenderePruefling(p.id, { name: name.trim() }));
            }
          }}
        />
        <Feld
          beschriftung="Prüflingsident"
          value={ident}
          onChange={(e) => setIdent(e.target.value)}
          onBlur={() => {
            if (ident.trim() !== p.ident) {
              void aendern(() => api.aenderePruefling(p.id, { ident: ident.trim() }));
            }
          }}
        />
        <label className={stil.auswahlgruppe}>
          <span className={stil.beschriftung}>Korrekturart</span>
          <select
            className={stil.auswahl}
            value={p.korrekturart}
            onChange={(e) =>
              void aendern(() =>
                api.aenderePruefling(p.id, {
                  korrekturart: e.target.value as api.Korrekturart,
                }),
              )
            }
          >
            {katalog.korrekturarten.map((art) => (
              <option key={art}>{art}</option>
            ))}
          </select>
        </label>
      </div>
      <ul className={stil.schalterliste}>
        {/* Ob die Doku vorliegt, steht am hinterlegten PDF - von Hand abhaken
            hiesse, dieselbe Frage zweimal zu beantworten. "Hochgeladen" gibt
            es nicht mehr: Der Bogen geht zurzeit wieder auf Papier. */}
        <li className={stil.schalterzeile}>
          <span>Dokumentation</span>
          <Etikett ton={p.dokumente.length > 0 ? "gut" : "neutral"}>
            {p.dokumente.length > 0 ? "Doku hinterlegt" : "Keine Doku hinterlegt"}
          </Etikett>
        </li>
        {STATUS.map(({ schluessel, wort }) => (
          <li key={schluessel} className={stil.schalterzeile}>
            <span>{wort}</span>
            <Schalter
              beschriftung={wort}
              an={p.status[schluessel]}
              beiWechsel={(an) =>
                void aendern(() =>
                  api.aenderePruefling(p.id, { status: { [schluessel]: an } }),
                )
              }
            />
          </li>
        ))}
      </ul>
      {p.auswertung.doku.grenzfall && (
        <Etikett ton="warnung">Dokumentation: Grenzfall</Etikett>
      )}
    </Karte>
  );
}
