import {
  useCallback,
  useEffect,
  useState,
  type ClipboardEvent as ReactClipboardEvent,
  type FormEvent,
} from "react";
import { Link, useSearchParams } from "react-router-dom";

import { meldung } from "../../api/client";
import {
  Aufklappung,
  Dateiwahl,
  Etikett,
  Feld,
  Hinweis,
  Karte,
  Knopf,
  Leerzustand,
  Platzhalter,
  Tafel,
  useAufklappung,
  useBestaetigung,
} from "../../ui";
import {
  aendereFrage,
  bildAdresse,
  entferneBild,
  ladeBildHoch,
  ladeKatalog,
  ladeKataloge,
  legeFrageAn,
  legeKatalogAn,
  loescheFrage,
  loescheKatalog,
  sortiereFragen,
  type Frage,
  type FrageEingabe,
  type Katalog,
  type KatalogDetail,
  exportAdresse,
  importiereKatalog,
  ladeMediumHoch,
  entferneMedium,
  mediumAdresse,
  gibFrei,
  dupliziereFrage,
  csvVorlageAdresse,
  verlinkeFragen,
  entferneVerweis,
} from "./api";
import { Dialog } from "./Dialog";
import { FrageFormular } from "./FrageFormular";
import { kategorienVon, OHNE_KATEGORIE, passt } from "./katalogsuche";
import { Symbol } from "./Symbol";
import { LEERE_FRAGE } from "./vorlage";
import { kurzdatum, loesungstext, TYPWORT } from "./texte";
import stil from "./Quiz.module.css";

/** Fragenkataloge - Liste oder ein Katalog, je nach `?katalog=`. */
export function KatalogTafel({
  darfLeiten,
  darfVerwalten,
}: {
  darfLeiten: boolean;
  darfVerwalten: boolean;
}) {
  const [suche, setSuche] = useSearchParams();
  // Was beim Uebernehmen nicht ging - im neuen Katalog angezeigt, wo man es
  // nachbessert, und beim Verlassen vergessen.
  const [hinweise, setHinweise] = useState<string[]>([]);
  const id = suche.get("katalog");
  if (id) {
    return (
      <KatalogBearbeiten
        key={id}
        id={id}
        darfLeiten={darfLeiten}
        darfVerwalten={darfVerwalten}
        hinweise={hinweise}
        zurueck={() => {
          setHinweise([]);
          setSuche({});
        }}
      />
    );
  }
  return (
    <KatalogListe
      darfLeiten={darfLeiten}
      oeffnen={(neu, gemeldet = []) => {
        setHinweise(gemeldet);
        setSuche({ katalog: neu });
      }}
    />
  );
}

type Liste =
  | { phase: "laedt" }
  | { phase: "fertig"; kataloge: Katalog[] }
  | { phase: "fehler"; nachricht: string };

function KatalogListe({
  darfLeiten,
  oeffnen,
}: {
  darfLeiten: boolean;
  oeffnen: (id: string, hinweise?: string[]) => void;
}) {
  const [liste, setListe] = useState<Liste>({ phase: "laedt" });
  const [titel, setTitel] = useState("");
  const [fehler, setFehler] = useState("");
  const neu = useAufklappung();

  useEffect(() => {
    const controller = new AbortController();
    ladeKataloge(controller.signal)
      .then((kataloge) => setListe({ phase: "fertig", kataloge }))
      .catch((grund: unknown) => {
        if (!controller.signal.aborted)
          setListe({ phase: "fehler", nachricht: meldung(grund) });
      });
    return () => controller.abort();
  }, []);

  async function anlegen(ereignis: FormEvent) {
    ereignis.preventDefault();
    setFehler("");
    try {
      oeffnen((await legeKatalogAn(titel)).id);
    } catch (grund) {
      setFehler(meldung(grund));
    }
  }

  if (liste.phase === "laedt") {
    return (
      <Tafel titel="Fragenkataloge">
        <div className={stil.laden} role="status" aria-label="Kataloge werden geladen">
          <Platzhalter hoehe="3rem" />
          <Platzhalter hoehe="8rem" />
        </div>
      </Tafel>
    );
  }
  if (liste.phase === "fehler") {
    return (
      <Tafel titel="Fragenkataloge">
        <Hinweis ton="fehler" dringend>
          {liste.nachricht}
        </Hinweis>
      </Tafel>
    );
  }

  return (
    <Tafel
      titel="Fragenkataloge"
      beiwort={`${liste.kataloge.length} Kataloge`}
      aktionen={
        darfLeiten && (
          <Knopf auspraegung="primaer" {...neu.knopf}>
            Katalog anlegen
          </Knopf>
        )
      }
    >
      {/* Auf Knopfdruck und direkt unter dem Kopf: Ein Katalog entsteht
          selten, und die Liste darunter ist das, was man hier sucht. */}
      {darfLeiten && (
        <Aufklappung {...neu.bereich} titel="Katalog anlegen">
          <form className={stil.eroeffnen} onSubmit={(e) => void anlegen(e)}>
            <Feld
              beschriftung="Titel"
              value={titel}
              maxLength={120}
              onChange={(e) => setTitel(e.target.value)}
            />
            <Knopf type="submit" auspraegung="primaer" disabled={titel.trim() === ""}>
              Anlegen
            </Knopf>
            <Knopf auspraegung="leise" onClick={neu.schliessen}>
              Abbrechen
            </Knopf>
          </form>
          {fehler && (
            <Hinweis ton="fehler" dringend>
              {fehler}
            </Hinweis>
          )}
          <Uebernahme oeffnen={oeffnen} />
        </Aufklappung>
      )}
      {liste.kataloge.length === 0 ? (
        <Leerzustand titel="Noch kein Fragenkatalog">
          Ein Katalog sammelt die Fragen eines Abends. Leg oben mit „Katalog anlegen“
          einen an - danach schreibst du die Fragen und eröffnest unter „Runden“ ein Spiel
          damit.
        </Leerzustand>
      ) : (
        <ul className={stil.liste}>
          {liste.kataloge.map((k) => (
            <li key={k.id} className={stil.listenzeile}>
              <button
                type="button"
                className={stil.zeilenknopf}
                onClick={() => oeffnen(k.id)}
              >
                <span className={stil.zeilentext}>{k.titel}</span>
                <span className={stil.nebensache}>{k.anzahl_fragen} Fragen</span>
                {k.freigegeben && <Etikett ton="gut">für alle</Etikett>}
              </button>
            </li>
          ))}
        </ul>
      )}
    </Tafel>
  );
}

type Detail =
  | { phase: "laedt" }
  | { phase: "fertig"; katalog: KatalogDetail }
  | { phase: "fehler"; nachricht: string };

function KatalogBearbeiten({
  id,
  darfLeiten,
  darfVerwalten,
  hinweise,
  zurueck,
}: {
  id: string;
  darfLeiten: boolean;
  darfVerwalten: boolean;
  hinweise: string[];
  zurueck: () => void;
}) {
  const [detail, setDetail] = useState<Detail>({ phase: "laedt" });
  const [fehler, setFehler] = useState("");
  // "neu" oder die Kennung der Frage, die gerade offen ist.
  const [offen, setOffen] = useState<string | null>(null);
  // Haengt an jeder Bildadresse: Ein ersetztes Bild hat dieselbe Adresse,
  // und ohne neuen Zusatz zeigte der Browser das alte weiter.
  const [version, setVersion] = useState(0);
  const [suche, setSuche] = useState("");
  const [kategorie, setKategorie] = useState("");
  const [verlinken, setVerlinken] = useState(false);
  const [bestaetige, bestaetigung] = useBestaetigung();

  const laden = useCallback(
    async (signal?: AbortSignal) => {
      try {
        setDetail({ phase: "fertig", katalog: await ladeKatalog(id, signal) });
        setVersion((v) => v + 1);
      } catch (grund) {
        if (!signal?.aborted) setDetail({ phase: "fehler", nachricht: meldung(grund) });
      }
    },
    [id],
  );

  useEffect(() => {
    const controller = new AbortController();
    void laden(controller.signal);
    return () => controller.abort();
  }, [laden]);

  useEffect(() => {
    if (!offen || offen === "neu") return;
    const einfuegen = (e: ClipboardEvent) => {
      if (e.defaultPrevented || istEingabe(e.target)) return;
      const bild = bildAus(e.clipboardData);
      if (!bild) return;
      e.preventDefault();
      void handeln(() => ladeBildHoch(offen, bild));
    };
    document.addEventListener("paste", einfuegen);
    return () => document.removeEventListener("paste", einfuegen);
    // handeln ist je Darstellung neu, haengt aber nur an laden.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [offen]);

  async function handeln(aktion: () => Promise<unknown>): Promise<boolean> {
    setFehler("");
    try {
      await aktion();
      await laden();
      return true;
    } catch (grund) {
      setFehler(meldung(grund));
      return false;
    }
  }

  if (detail.phase === "laedt") {
    return (
      <Tafel titel="Fragenkatalog">
        <div className={stil.laden} role="status" aria-label="Katalog wird geladen">
          <Platzhalter hoehe="10rem" />
        </div>
      </Tafel>
    );
  }
  if (detail.phase === "fehler") {
    return (
      <Tafel titel="Fragenkatalog">
        <Hinweis ton="fehler" dringend>
          {detail.nachricht}
        </Hinweis>
        <div>
          <Knopf auspraegung="sekundaer" onClick={zurueck}>
            Alle Kataloge
          </Knopf>
        </div>
      </Tafel>
    );
  }

  const { katalog } = detail;
  const reihen = katalog.fragen.map((f) => f.id);
  const gefiltert = suche.trim() !== "" || kategorie !== "";
  const sichtbar = katalog.fragen
    .map((frage, index) => ({ frage, index }))
    .filter(({ frage }) => passt(frage, suche, kategorie));
  const { kategorien, ohne } = kategorienVon(katalog.fragen);

  function verschieben(index: number, richtung: -1 | 1) {
    const neu = [...reihen];
    const ziel = index + richtung;
    [neu[index], neu[ziel]] = [neu[ziel]!, neu[index]!];
    void handeln(() => sortiereFragen(id, neu));
  }

  return (
    <Tafel
      titel={katalog.titel}
      beiwort={`${katalog.fragen.length} Fragen`}
      aktionen={
        <>
          {darfLeiten && (
            <Knopf
              auspraegung={katalog.freigegeben ? "sekundaer" : "leise"}
              groesse="sm"
              aria-pressed={katalog.freigegeben}
              onClick={() => void handeln(() => gibFrei(id, !katalog.freigegeben))}
            >
              <Symbol name={katalog.freigegeben ? "offen" : "schloss"} />
              {katalog.freigegeben ? "Für alle freigegeben" : "Für alle freigeben"}
            </Knopf>
          )}
          <a className={stil.verweis} href={exportAdresse(id)} download>
            Als ZIP sichern
          </a>
          <Knopf auspraegung="leise" groesse="sm" onClick={zurueck}>
            Alle Kataloge
          </Knopf>
        </>
      }
    >
      {fehler && (
        <Hinweis ton="fehler" dringend>
          {fehler}
        </Hinweis>
      )}

      {hinweise.length > 0 && (
        <Hinweis ton="warnung">
          Übernommen - bis auf{" "}
          {hinweise.length === 1 ? "eine Stelle" : `${hinweise.length} Stellen`}:
          <ul className={stil.hinweisliste}>
            {hinweise.map((h) => (
              <li key={h}>{h}</li>
            ))}
          </ul>
        </Hinweis>
      )}

      {katalog.fragen.length === 0 && offen !== "neu" && (
        <Leerzustand titel="Noch keine Fragen">
          Zehn Fragetypen stehen bereit: von Freitext über Schätzfrage und Buzzer bis zum
          Bild, auf das man tippt. Ein Quiz aus Battle.Net übernimmst du auf der Seite
          aller Kataloge.
        </Leerzustand>
      )}

      {katalog.fragen.length > 0 && (
        <div className={stil.suchleiste} role="search">
          <label className={stil.suchfeld}>
            <span className="nur-vorlesen">Fragen durchsuchen</span>
            <Symbol name="suche" />
            <input
              type="search"
              value={suche}
              placeholder="Suchen in Frage, Lösung, Antworten"
              onChange={(e) => setSuche(e.target.value)}
            />
          </label>
          {(kategorien.length > 1 || (kategorien.length > 0 && ohne)) && (
            <label className={stil.auswahl}>
              <span className="nur-vorlesen">Kategorie</span>
              <select value={kategorie} onChange={(e) => setKategorie(e.target.value)}>
                <option value="">Alle Kategorien</option>
                {kategorien.map((k) => (
                  <option key={k} value={k}>
                    {k}
                  </option>
                ))}
                {ohne && <option value={OHNE_KATEGORIE}>Ohne Kategorie</option>}
              </select>
            </label>
          )}
          {gefiltert && (
            <span className={stil.nebensache} role="status">
              {sichtbar.length} von {katalog.fragen.length} Fragen
            </span>
          )}
        </div>
      )}

      {gefiltert && sichtbar.length === 0 && (
        <Leerzustand titel="Keine Frage passt">
          <Knopf
            auspraegung="sekundaer"
            groesse="sm"
            onClick={() => {
              setSuche("");
              setKategorie("");
            }}
          >
            Filter zurücksetzen
          </Knopf>
        </Leerzustand>
      )}

      <ol className={stil.liste} aria-label="Fragen">
        {sichtbar.map(({ frage, index }) => (
          <li key={frage.id} className={stil.fragezeile}>
            {offen === frage.id ? (
              <Karte>
                <FrageFormular
                  anfang={frage}
                  bildAdresse={
                    frage.hat_bild ? bildAdresse(frage.id, String(version)) : null
                  }
                  knopf="Speichern"
                  abbrechen={() => setOffen(null)}
                  speichern={async (eingabe: FrageEingabe) => {
                    const ok = await handeln(() => aendereFrage(frage.id, eingabe));
                    if (ok) setOffen(null);
                    return ok;
                  }}
                />
                <BildVerwaltung frage={frage} stand={String(version)} handeln={handeln} />
              </Karte>
            ) : (
              <div className={stil.listenzeile}>
                <span className={stil.sortiernummer}>{index + 1}</span>
                <span className={stil.zeilentext}>
                  {frage.text}
                  <span className={stil.nebensache}>
                    {" "}
                    · {TYPWORT[frage.daten.typ]} · {loesungstext(frage)}
                    {frage.herkunft &&
                      ` · Kopie - Quelle „${frage.herkunft.quelle}“ gelöscht am ${kurzdatum(frage.herkunft.seit)}`}
                  </span>
                  {frage.gespielt && (
                    <span className={stil.gespielt}>
                      {" "}
                      · gespielt am {kurzdatum(frage.gespielt)}
                    </span>
                  )}
                </span>
                {frage.verlinkt_aus && (
                  <span className={stil.verlinkt}>
                    <Etikett>verlinkt</Etikett>
                    <Link
                      className={stil.verweis}
                      to={`/modul/quiz/kataloge?katalog=${frage.verlinkt_aus.katalog_id}`}
                    >
                      aus „{frage.verlinkt_aus.titel}“
                    </Link>
                  </span>
                )}
                {frage.hat_bild && <Etikett>Bild</Etikett>}
                {frage.medien.includes("ton") && <Etikett>Ton</Etikett>}
                {darfLeiten && (
                  <span className={stil.sortierknoepfe}>
                    <Knopf
                      auspraegung="leise"
                      groesse="sm"
                      disabled={gefiltert || index === 0}
                      title={
                        gefiltert ? "Zum Sortieren den Filter zurücksetzen" : undefined
                      }
                      onClick={() => verschieben(index, -1)}
                      aria-label={`Frage ${index + 1} nach oben`}
                    >
                      ↑
                    </Knopf>
                    <Knopf
                      auspraegung="leise"
                      groesse="sm"
                      disabled={gefiltert || index === reihen.length - 1}
                      onClick={() => verschieben(index, 1)}
                      aria-label={`Frage ${index + 1} nach unten`}
                    >
                      ↓
                    </Knopf>
                    {frage.verlinkt_aus ? (
                      <Knopf
                        auspraegung="leise"
                        groesse="sm"
                        onClick={() => void handeln(() => entferneVerweis(id, frage.id))}
                        aria-label={`Verweis auf Frage ${index + 1} entfernen`}
                        title="Verweis entfernen - die Frage bleibt in ihrem Katalog"
                      >
                        ×
                      </Knopf>
                    ) : (
                      <>
                        <Knopf
                          auspraegung="leise"
                          groesse="sm"
                          onClick={() => void handeln(() => dupliziereFrage(frage.id))}
                          aria-label={`Frage ${index + 1} duplizieren`}
                          title="Duplizieren - die Kopie steht direkt dahinter"
                        >
                          <Symbol name="kopieren" />
                        </Knopf>
                        <Knopf
                          auspraegung="leise"
                          groesse="sm"
                          onClick={() => setOffen(frage.id)}
                          aria-label={`Frage ${index + 1} bearbeiten`}
                        >
                          Bearbeiten
                        </Knopf>
                        <Knopf
                          auspraegung="leise"
                          groesse="sm"
                          onClick={() =>
                            void bestaetige({
                              titel: `Frage ${index + 1} löschen?`,
                              text: frage.text,
                              ja: "Löschen",
                              gefaehrlich: true,
                            }).then((ja) => ja && handeln(() => loescheFrage(frage.id)))
                          }
                          aria-label={`Frage ${index + 1} löschen`}
                        >
                          Löschen
                        </Knopf>
                      </>
                    )}
                  </span>
                )}
              </div>
            )}
          </li>
        ))}
      </ol>

      {bestaetigung}
      {verlinken && (
        <VerlinkenDialog
          katalogId={id}
          vorhanden={new Set(reihen)}
          schliessen={() => setVerlinken(false)}
          verlinkt={() => void laden()}
        />
      )}

      {darfLeiten &&
        (offen === "neu" ? (
          <Karte>
            <FrageFormular
              anfang={LEERE_FRAGE}
              knopf="Frage anlegen"
              abbrechen={() => setOffen(null)}
              speichern={async (eingabe) => {
                const ok = await handeln(() => legeFrageAn(id, eingabe));
                if (ok) setOffen(null);
                return ok;
              }}
            />
          </Karte>
        ) : (
          <div className={stil.knopfzeile}>
            <Knopf onClick={() => setOffen("neu")}>Frage hinzufügen</Knopf>
            <Knopf auspraegung="sekundaer" onClick={() => setVerlinken(true)}>
              <Symbol name="verlinken" /> Fragen verlinken
            </Knopf>
            {darfVerwalten && (
              <Knopf
                auspraegung="leise"
                onClick={() =>
                  void bestaetige({
                    titel: `„${katalog.titel}“ löschen?`,
                    text: "Mit allen Fragen und den beendeten Runden. Das lässt sich nicht rückgängig machen.",
                    ja: "Katalog löschen",
                    gefaehrlich: true,
                  }).then(
                    (ja) =>
                      ja &&
                      handeln(async () => {
                        await loescheKatalog(id);
                        zurueck();
                      }),
                  )
                }
              >
                Katalog löschen
              </Knopf>
            )}
          </div>
        ))}
    </Tafel>
  );
}

function BildVerwaltung({
  frage,
  stand,
  handeln,
}: {
  frage: Frage;
  stand: string;
  handeln: (aktion: () => Promise<unknown>) => Promise<boolean>;
}) {
  return (
    <div className={stil.bildverwaltung}>
      <div
        className={stil.einfuegeziel}
        role="group"
        aria-label="Bild der Frage - auch mit Strg+V"
        tabIndex={0}
        onPaste={(e) => einfuegen(e, (bild) => ladeBildHoch(frage.id, bild), handeln)}
      >
        {frage.hat_bild && (
          <img
            src={bildAdresse(frage.id, stand)}
            alt="Bild der Frage"
            className={stil.vorschau}
          />
        )}
        <Dateiwahl
          beschriftung={frage.hat_bild ? "Bild ersetzen" : "Bild hochladen"}
          hinweis="PNG, JPEG, WebP oder GIF, höchstens 3 MB."
          accept="image/png,image/jpeg,image/webp,image/gif"
          onDateien={(dateien) => {
            const datei = dateien[0];
            if (datei) void handeln(() => ladeBildHoch(frage.id, datei));
          }}
        />
        <span className={stil.nebensache}>
          oder ein kopiertes Bild mit <kbd>Strg</kbd>+<kbd>V</kbd> einfügen
        </span>
      </div>
      {frage.hat_bild && (
        <div>
          <Knopf
            auspraegung="leise"
            groesse="sm"
            onClick={() => void handeln(() => entferneBild(frage.id))}
          >
            Bild entfernen
          </Knopf>
        </div>
      )}
      {frage.daten.typ === "bildauswahl" &&
        frage.daten.optionen.map((option, index) => (
          <Medium
            key={index}
            frage={frage}
            schluessel={`option-${index}`}
            wort={`Bild zu Antwort ${index + 1}${option.text ? ` (${option.text})` : ""}`}
            annehmen="image/png,image/jpeg,image/webp,image/gif"
            stand={stand}
            handeln={handeln}
          />
        ))}
      <Medium
        frage={frage}
        schluessel="ton"
        wort="Ton zur Frage (MP3, OGG, WAV, M4A, höchstens 8 MB) - spielt die Leitung ab"
        annehmen="audio/mpeg,audio/ogg,audio/wav,audio/mp4,audio/webm"
        stand={stand}
        handeln={handeln}
      />
    </div>
  );
}

function Medium({
  frage,
  schluessel,
  wort,
  annehmen,
  stand,
  handeln,
}: {
  frage: Frage;
  schluessel: string;
  wort: string;
  annehmen: string;
  stand: string;
  handeln: (aktion: () => Promise<unknown>) => Promise<boolean>;
}) {
  const da = frage.medien.includes(schluessel);
  const adresse = mediumAdresse(frage.id, schluessel, stand);
  const istBild = schluessel !== "ton";
  return (
    <div
      className={istBild ? stil.einfuegeziel : stil.formular}
      role={istBild ? "group" : undefined}
      aria-label={istBild ? `${wort} - auch mit Strg+V` : undefined}
      tabIndex={istBild ? 0 : undefined}
      onPaste={
        istBild
          ? (e) =>
              einfuegen(e, (bild) => ladeMediumHoch(frage.id, schluessel, bild), handeln)
          : undefined
      }
    >
      {da &&
        (schluessel === "ton" ? (
          <audio controls src={adresse} className={stil.ton} aria-label={wort} />
        ) : (
          <img src={adresse} alt={wort} className={stil.vorschau} />
        ))}
      <Dateiwahl
        beschriftung={wort}
        accept={annehmen}
        onDateien={(dateien) => {
          const datei = dateien[0];
          if (datei) void handeln(() => ladeMediumHoch(frage.id, schluessel, datei));
        }}
      />
      {da && (
        <div>
          <Knopf
            auspraegung="leise"
            groesse="sm"
            onClick={() => void handeln(() => entferneMedium(frage.id, schluessel))}
            aria-label={`${wort} entfernen`}
          >
            Entfernen
          </Knopf>
        </div>
      )}
    </div>
  );
}

type Uebernahmestand =
  { phase: "bereit" } | { phase: "laedt" } | { phase: "fehler"; nachricht: string };

/**
 * Ein Quiz aus Battle.Net (oder ein eigenes ZIP) übernehmen.
 *
 * Danach geht es direkt in den neuen Katalog - mit den Hinweisen darüber,
 * was nicht übernommen wurde. Die stehen dort, wo man sie nachbessert.
 */
function Uebernahme({ oeffnen }: { oeffnen: (id: string, hinweise: string[]) => void }) {
  const [stand, setStand] = useState<Uebernahmestand>({ phase: "bereit" });

  async function uebernehmen(datei: File) {
    setStand({ phase: "laedt" });
    try {
      const ergebnis = await importiereKatalog(datei);
      oeffnen(ergebnis.katalog.id, ergebnis.hinweise);
    } catch (grund) {
      setStand({ phase: "fehler", nachricht: meldung(grund) });
    }
  }

  return (
    <div className={stil.formular}>
      <Dateiwahl
        beschriftung="Quiz übernehmen"
        hinweis="Ein gespeichertes Battle.Net-Quiz (ZIP mit quiz.json), ein hier gesichertes ZIP oder eine Tabelle (CSV)."
        accept=".zip,.json,.csv,application/zip,application/json,text/csv"
        disabled={stand.phase === "laedt"}
        onDateien={(dateien) => {
          const datei = dateien[0];
          if (datei) void uebernehmen(datei);
        }}
      />
      <a className={stil.verweis} href={csvVorlageAdresse()} download>
        Vorlage für Tabellen (CSV)
      </a>
      {stand.phase === "laedt" && (
        <p role="status" className={stil.nebensache}>
          Wird übernommen …
        </p>
      )}
      {stand.phase === "fehler" && (
        <Hinweis ton="fehler" dringend>
          {stand.nachricht}
        </Hinweis>
      )}
    </div>
  );
}

/** Ob ein Tastendruck oder Einfügen einem Textfeld gilt - dann bleibt er dort. */
function istEingabe(ziel: EventTarget | null): boolean {
  return (
    ziel instanceof HTMLElement &&
    (ziel.isContentEditable || ["INPUT", "TEXTAREA", "SELECT"].includes(ziel.tagName))
  );
}

/** Das erste Bild in der Zwischenablage - Text und andere Dateien zählen nicht. */
function bildAus(daten: DataTransfer | null): File | null {
  const dateien = Array.from(daten?.files ?? []);
  return dateien.find((datei) => datei.type.startsWith("image/")) ?? null;
}

/** Strg+V auf ein Bildfeld: das Bild dort hochladen, nicht in der Frage. */
function einfuegen(
  e: ReactClipboardEvent<HTMLElement>,
  hochladen: (bild: File) => Promise<unknown>,
  handeln: (aktion: () => Promise<unknown>) => Promise<boolean>,
) {
  if (istEingabe(e.target)) return;
  const bild = bildAus(e.clipboardData);
  if (!bild) return;
  e.preventDefault();
  void handeln(() => hochladen(bild));
}

/**
 * Fragen eines anderen Katalogs verlinken. Bearbeitet werden sie weiter an
 * der Quelle - eine Korrektur dort gilt hier mit. Was schon im Katalog
 * steht, lässt sich nicht noch einmal wählen.
 */
function VerlinkenDialog({
  katalogId,
  vorhanden,
  schliessen,
  verlinkt,
}: {
  katalogId: string;
  vorhanden: Set<string>;
  schliessen: () => void;
  verlinkt: () => void;
}) {
  const [kataloge, setKataloge] = useState<Katalog[] | null>(null);
  const [quelle, setQuelle] = useState("");
  const [fragen, setFragen] = useState<Frage[] | null>(null);
  const [gewaehlt, setGewaehlt] = useState<string[]>([]);
  const [suche, setSuche] = useState("");
  const [fehler, setFehler] = useState("");

  useEffect(() => {
    const controller = new AbortController();
    ladeKataloge(controller.signal)
      .then((alle) => {
        const andere = alle.filter((k) => k.id !== katalogId && k.anzahl_fragen > 0);
        setKataloge(andere);
        setQuelle(andere[0]?.id ?? "");
      })
      .catch((grund: unknown) => {
        if (!controller.signal.aborted) setFehler(meldung(grund));
      });
    return () => controller.abort();
  }, [katalogId]);

  useEffect(() => {
    if (!quelle) return;
    const controller = new AbortController();
    setFragen(null);
    setGewaehlt([]);
    ladeKatalog(quelle, controller.signal)
      .then((detail) => setFragen(detail.fragen))
      .catch((grund: unknown) => {
        if (!controller.signal.aborted) setFehler(meldung(grund));
      });
    return () => controller.abort();
  }, [quelle]);

  async function los() {
    setFehler("");
    try {
      await verlinkeFragen(katalogId, gewaehlt);
      verlinkt();
      schliessen();
    } catch (grund) {
      setFehler(meldung(grund));
    }
  }

  const sichtbar = (fragen ?? []).filter((f) => passt(f, suche, ""));
  return (
    <Dialog titel="Fragen verlinken" offen schliessen={schliessen} breit>
      <div className={stil.formular}>
        <p className={stil.nebensache}>
          Verlinkte Fragen bearbeitest du in ihrem Katalog - eine Korrektur dort gilt hier
          mit. Wird die Quelle gelöscht, bleibt hier eine eigene Kopie.
        </p>
        {fehler && (
          <Hinweis ton="fehler" dringend>
            {fehler}
          </Hinweis>
        )}
        {kataloge === null ? (
          <div role="status" aria-label="Kataloge werden geladen">
            <Platzhalter hoehe="6rem" />
          </div>
        ) : kataloge.length === 0 ? (
          <Leerzustand titel="Kein anderer Katalog mit Fragen">
            Lege zuerst einen Katalog mit Fragen an - dann lassen sie sich hier verlinken.
          </Leerzustand>
        ) : (
          <>
            <div className={stil.suchleiste}>
              <label className={stil.auswahl}>
                <span>Aus Katalog</span>
                <select value={quelle} onChange={(e) => setQuelle(e.target.value)}>
                  {kataloge.map((k) => (
                    <option key={k.id} value={k.id}>
                      {k.titel}
                    </option>
                  ))}
                </select>
              </label>
              <label className={stil.suchfeld}>
                <span className="nur-vorlesen">In diesem Katalog suchen</span>
                <Symbol name="suche" />
                <input
                  type="search"
                  value={suche}
                  placeholder="Suchen"
                  onChange={(e) => setSuche(e.target.value)}
                />
              </label>
            </div>
            {fragen === null ? (
              <div role="status" aria-label="Fragen werden geladen">
                <Platzhalter hoehe="6rem" />
              </div>
            ) : (
              <ul className={stil.verlinkliste}>
                {sichtbar.map((frage) => {
                  const drin = vorhanden.has(frage.id);
                  return (
                    <li key={frage.id}>
                      <label className={stil.verlinkzeile} data-drin={drin || undefined}>
                        <input
                          type="checkbox"
                          disabled={drin}
                          checked={drin || gewaehlt.includes(frage.id)}
                          onChange={(e) =>
                            setGewaehlt((vorher) =>
                              e.target.checked
                                ? [...vorher, frage.id]
                                : vorher.filter((x) => x !== frage.id),
                            )
                          }
                        />
                        <span className={stil.zeilentext}>
                          {frage.text}
                          <span className={stil.nebensache}>
                            {" "}
                            · {TYPWORT[frage.daten.typ]}
                            {drin && " · schon in diesem Katalog"}
                          </span>
                        </span>
                      </label>
                    </li>
                  );
                })}
              </ul>
            )}
          </>
        )}
        <div className={stil.steuerzeile}>
          <Knopf disabled={gewaehlt.length === 0} onClick={() => void los()}>
            {gewaehlt.length === 1
              ? "1 Frage verlinken"
              : `${gewaehlt.length} Fragen verlinken`}
          </Knopf>
          <Knopf auspraegung="leise" onClick={schliessen}>
            Abbrechen
          </Knopf>
        </div>
      </div>
    </Dialog>
  );
}
