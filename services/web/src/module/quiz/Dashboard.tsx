import {
  useCallback,
  useEffect,
  useRef,
  useState,
  type FormEvent,
  type ReactNode,
} from "react";

import { meldung } from "../../api/client";
import { QrKarte } from "../../seiten/QrKarte";
import {
  Beschriftet,
  Chip,
  Dialog,
  Druckflaeche,
  Eingabe,
  Etikett,
  Feld,
  Hinweis,
  Kaestchen,
  Knopf,
  Platzhalter,
  Spielknopf,
  Wahl,
  Zeichenknopf,
} from "../../ui";
import {
  beitrittsAdresse,
  leitungsAdresse,
  tafelAdresse,
  useBasisAdresse,
} from "./adresse";
import { liveOhneQr, qrSichtbar } from "./tafelsicht";
import {
  bewerteAntwort,
  entferneSpieler,
  ergebnisAdresse,
  urkundenAdresse,
  korrigiere,
  ladeAuswertung,
  ladeSteuerung,
  leitungsEreignisAdresse,
  legeTeamAn,
  leitungsmediumAdresse,
  loescheRunde,
  loescheTeam,
  neuerModeratorcode,
  steuere,
  stelleWiederkehrAus,
  weiseTeamZu,
  waehleJoker,
  schenkeJoker,
  schalteTafel,
  nimmJokerZurueck,
  schalteOhneLeitung,
  schalteReaktionen,
  type Aktion,
  type AntwortSicht,
  type Frage,
  type FrageAuswertung,
  type Handwertung,
  type SpielerSicht,
  type Steuerung,
  type Tafelansicht,
  type TeamPlatz,
  type Wiederkehrcode,
} from "./api";
import { CodeTeilen } from "./CodeTeilen";
import { Countdown } from "./Countdown";
import {
  bildProblem,
  buzzerZu,
  naechsteHandlung,
  offlineSeit,
  sortierteAntworten,
  verteilungAus,
  zeitFuer,
  type Handlung,
} from "./leitung";
import { useAbgelaufen } from "./abruf";
import { JokerEinsaetze, JokerSchenken, JokerWahl } from "./JokerTeile";
import { useLive } from "../gemeinsam/live";
import { OhneLeitungBuehne } from "./OhneLeitung";
import { BlockEndeLeitung, TafelWahl } from "./TafelTeile";
import { Symbol, SymbolKnopf } from "./Symbol";
import { Verbindung } from "./Verbindung";
import { kurzdatum, loesungstext, TYPWORT, zahl } from "./texte";
import stil from "./Quiz.module.css";

type Stand =
  | { phase: "laedt" }
  | { phase: "fertig"; steuerung: Steuerung; versatz: number }
  | { phase: "fehler"; nachricht: string };

type Fenster =
  | null
  | "qr"
  | "teams"
  | "auswertung"
  | "code"
  | "ende"
  | "tasten"
  | "joker"
  | "tafelansicht"
  | { spieler: SpielerSicht };

const TAFELWORT: Record<Tafelansicht, string> = {
  live: "Live",
  ohne_qr: "Live",
  qr: "Live",
  bloecke: "Blöcke",
  statistik: "Statistik",
};

const PHASEWORT: Record<Steuerung["phase"], string> = {
  keine: "Keine Frage gewählt",
  bereit: "Verdeckt",
  offen: "Offen",
  gesperrt: "Gesperrt",
  aufgeloest: "Aufgelöst",
};

const BUCHSTABEN = "ABCDEFGH";

/** Die Tastenkürzel - im Dialog „?“ und hier an einer Stelle. */
const TASTEN: [string, string][] = [
  ["Leertaste", "die nächste Handlung: zeigen, sperren, auflösen, weiter"],
  ["→ / ←", "nächste / vorige Frage wählen"],
  ["A", "auflösen"],
  ["Q", "QR-Code zum Mitspielen"],
  ["T", "Anzeigetafel öffnen"],
  ["?", "diese Übersicht"],
];

function rundenzeitLesen(id: string): number | null {
  try {
    const wert = Number(window.localStorage.getItem(`homepi-quiz-zeit-${id}`));
    return wert >= 5 && wert <= 600 ? wert : null;
  } catch {
    return null;
  }
}

function rundenzeitMerken(id: string, sekunden: number) {
  try {
    window.localStorage.setItem(`homepi-quiz-zeit-${id}`, String(sekunden));
  } catch {
    // Ohne Speicher gilt die Zeit eben nur bis zum Neuladen.
  }
}

/** Ob ein Tastendruck einem Eingabefeld gilt - dann gehört er nicht uns. */
function tipptGerade(ziel: EventTarget | null): boolean {
  return (
    ziel instanceof HTMLElement &&
    (ziel.isContentEditable ||
      ["INPUT", "TEXTAREA", "SELECT", "BUTTON", "A", "AUDIO"].includes(ziel.tagName))
  );
}

/**
 * Die Leitung einer Runde - ein Dashboard, kein Formular.
 *
 * Drei Spalten in Bildschirmhöhe: links die Spieler, in der Mitte die Bühne
 * mit der einen nächsten Handlung, rechts die Fragen. Nichts davon zwingt
 * die Seite zum Scrollen; was länger wird, scrollt in seiner Spalte. Alles,
 * was gebraucht wird, aber nicht dauernd zu sehen sein muss, liegt hinter
 * einem Symbol in der Kopfleiste und öffnet sich als Dialog. Die Leertaste
 * tut, was als Nächstes dran ist.
 */
export function Dashboard({ id, zurueck }: { id: string; zurueck: () => void }) {
  const [stand, setStand] = useState<Stand>({ phase: "laedt" });
  const [fehler, setFehler] = useState("");
  const [fenster, setFenster] = useState<Fenster>(null);
  const [timer, setTimer] = useState(true);
  const [rundenzeit, setRundenzeit] = useState<number | null>(() => rundenzeitLesen(id));
  // Je Frage, was gerade im Sekundenfeld steht - als Text, damit sich das
  // Feld leeren und neu tippen lässt.
  const [zeitEingabe, setZeitEingabe] = useState<Record<string, string>>({});
  const [code, setCode] = useState<string | null>(null);
  const [loeschenFragen, setLoeschenFragen] = useState(false);
  const [wiederkehr, setWiederkehr] = useState<{
    name: string;
    code: Wiederkehrcode;
  } | null>(null);
  const basis = useBasisAdresse();
  const tasten = useRef<(e: KeyboardEvent) => void>(() => undefined);

  const holen = useCallback(async (): Promise<boolean> => {
    try {
      const steuerung = await ladeSteuerung(id);
      setStand({
        phase: "fertig",
        steuerung,
        versatz: Date.parse(steuerung.jetzt) - Date.now(),
      });
      return true;
    } catch (grund) {
      setStand((vorher) =>
        vorher.phase === "fertig"
          ? vorher
          : { phase: "fehler", nachricht: meldung(grund) },
      );
      return false;
    }
  }, [id]);

  // Live: Antworten, Buzzer und Beitritte erscheinen, sobald sie da sind.
  const { getrennt } = useLive(leitungsEreignisAdresse(id), holen);

  useEffect(() => {
    const hoeren = (e: KeyboardEvent) => tasten.current(e);
    window.addEventListener("keydown", hoeren);
    return () => window.removeEventListener("keydown", hoeren);
  }, []);

  async function handeln(aktion: () => Promise<Steuerung | void>): Promise<boolean> {
    setFehler("");
    try {
      const neu = await aktion();
      if (neu)
        setStand({
          phase: "fertig",
          steuerung: neu,
          versatz: Date.parse(neu.jetzt) - Date.now(),
        });
      else await holen();
      return true;
    } catch (grund) {
      setFehler(meldung(grund));
      return false;
    }
  }

  const tu = (aktion: Aktion) => void handeln(() => steuere(id, aktion));

  const zeitUm = useAbgelaufen(
    stand.phase === "fertig" && stand.steuerung.phase === "offen"
      ? stand.steuerung.frist
      : null,
    stand.phase === "fertig" ? stand.versatz : 0,
  );

  if (stand.phase === "laedt") {
    return (
      <div className={stil.dashboard} role="status" aria-label="Runde wird geladen">
        <Platzhalter hoehe="3rem" />
        <div className={stil.rasterflaeche}>
          <div className={stil.dashboardRaster}>
            <Platzhalter hoehe="100%" />
            <Platzhalter hoehe="100%" />
            <Platzhalter hoehe="100%" />
          </div>
        </div>
      </div>
    );
  }
  if (stand.phase === "fehler") {
    return (
      <div className={stil.formular}>
        <Hinweis ton="fehler" dringend>
          {stand.nachricht}
        </Hinweis>
        <div>
          <Knopf auspraegung="sekundaer" onClick={zurueck}>
            Zurück
          </Knopf>
        </div>
      </div>
    );
  }

  const s = stand.steuerung;
  const { runde, frage } = s;
  const beendet = runde.status === "beendet";
  const index = frage ? s.fragen.findIndex((f) => f.id === frage.id) : -1;
  const naechste =
    s.fragen.find((f, i) => i > index && !s.beantwortet.includes(f.id)) ??
    s.fragen[index + 1];
  const tafel = tafelAdresse(runde.code);
  const tafelansicht = s.tafel ?? "live";
  /** Bis zum Ende: Danach darf auch hier alles stehen. */
  const ohne = s.ohne_leitung === true && !beendet;
  const lobby = ohne ? runde.status === "lobby" : s.frage === null;
  const qrAufTafel = qrSichtbar(tafelansicht, {
    lobby,
    beitrittOffen: runde.beitritt_offen,
    beendet,
  });

  const eingabe = frage ? zeitEingabe[frage.id] : undefined;
  const vorschlag = frage ? zeitFuer(frage, rundenzeit) : 0;
  const getippt = Number(eingabe);
  const sekunden =
    eingabe !== undefined && getippt >= 5 && getippt <= 600 ? getippt : vorschlag;
  const haupt = naechsteHandlung(s, naechste, { timer, sekunden }, zeitUm);

  function zeitAendern(wert: string) {
    if (!frage) return;
    setZeitEingabe((vorher) => ({ ...vorher, [frage.id]: wert }));
    const zahl = Number(wert);
    // Gilt auch für alle weiteren Fragen ohne eigene Zeit - so gestaltet die
    // Leitung ihre Runde, ohne jede Frage einzeln anzufassen.
    if (frage.zeitlimit === null && zahl >= 5 && zahl <= 600) {
      setRundenzeit(zahl);
      rundenzeitMerken(id, zahl);
    }
  }

  function waehle(versatz: number) {
    const ziel = s.fragen[index + versatz];
    if (ziel && !beendet) tu({ art: "frage", frage_id: ziel.id });
  }

  tasten.current = (e: KeyboardEvent) => {
    if (e.defaultPrevented || e.ctrlKey || e.metaKey || e.altKey) return;
    // Eine gehaltene Taste liefe sonst durch zeigen, sperren und auflösen.
    if (e.repeat) {
      if (e.key === " " && !tipptGerade(e.target)) e.preventDefault();
      return;
    }
    if (tipptGerade(e.target) || document.querySelector("dialog[open]")) return;
    const taste = e.key.length === 1 ? e.key.toLowerCase() : e.key;
    if (ohne && [" ", "ArrowRight", "ArrowLeft", "a"].includes(taste)) return;
    if (taste === " ") {
      e.preventDefault();
      if (haupt) tu(haupt.aktion);
    } else if (taste === "ArrowRight") waehle(1);
    else if (taste === "ArrowLeft") waehle(-1);
    else if (taste === "a" && (s.phase === "offen" || s.phase === "gesperrt"))
      tu({ art: "aufloesen" });
    else if (taste === "q") setFenster("qr");
    else if (taste === "t") window.open(tafel, "_blank", "noopener");
    else if (taste === "?") setFenster("tasten");
  };

  return (
    <div className={stil.dashboard}>
      <Verbindung getrennt={getrennt} />
      {/* ---------------------------------------------------------- Kopfleiste */}
      <header className={stil.leiste}>
        <div className={stil.leisteTitel}>
          <h1 className={stil.leisteName}>{runde.katalog_titel}</h1>
          <span className={stil.codeChip} aria-label={`Rundencode ${runde.code}`}>
            {runde.code}
          </span>
          <span className={stil.leisteZahl}>
            <Symbol name="spieler" /> {s.spieler.length}
          </span>
          <span className={stil.phasePunkt} data-phase={s.phase}>
            {beendet
              ? "Beendet"
              : ohne && lobby
                ? "Wartet auf den Start"
                : zeitUm
                  ? "Zeit um"
                  : PHASEWORT[s.phase]}
          </span>
        </div>
        <nav className={stil.leisteKnoepfe} aria-label="Werkzeuge der Leitung">
          <SymbolKnopf
            symbol="qr"
            name="QR-Code zum Mitspielen"
            text="QR-Code"
            onClick={() => setFenster("qr")}
          />
          <a
            className={stil.symbolknopf}
            data-text="true"
            href={tafel}
            target="_blank"
            rel="noopener"
            aria-label="Anzeigetafel öffnen"
            title="Anzeigetafel öffnen"
          >
            <Symbol name="tafel" />
            <span className={stil.symbolText} aria-hidden="true">
              Tafel
            </span>
          </a>
          <SymbolKnopf
            symbol="auge"
            name="Tafelansicht wählen"
            text={`Tafel: ${qrAufTafel ? "QR-Code" : TAFELWORT[tafelansicht]}`}
            aktiv={qrAufTafel || TAFELWORT[tafelansicht] !== TAFELWORT.live}
            onClick={() => setFenster("tafelansicht")}
          />
          <SymbolKnopf
            symbol="teams"
            name="Teams einteilen"
            text="Teams"
            aktiv={s.teams.length > 0}
            onClick={() => setFenster("teams")}
          />
          {!beendet && (
            <SymbolKnopf
              symbol={runde.beitritt_offen ? "offen" : "schloss"}
              name={runde.beitritt_offen ? "Beitritt schließen" : "Beitritt öffnen"}
              text={runde.beitritt_offen ? "Beitritt offen" : "Beitritt zu"}
              aktiv={!runde.beitritt_offen}
              onClick={() => tu({ art: "beitritt", offen: !runde.beitritt_offen })}
            />
          )}
          <SymbolKnopf
            symbol="reaktion"
            name={
              s.reaktionen_an === false ? "Reaktionen zulassen" : "Reaktionen abschalten"
            }
            text={s.reaktionen_an === false ? "Reaktionen aus" : "Reaktionen"}
            aria-pressed={s.reaktionen_an !== false}
            aktiv={s.reaktionen_an !== false}
            onClick={() =>
              void handeln(() => schalteReaktionen(id, s.reaktionen_an === false))
            }
          />
          {!ohne && (
            <SymbolKnopf
              symbol="joker"
              name="Joker der Runde"
              text={s.joker.length > 0 ? `Joker ${s.joker.length}` : "Joker"}
              aktiv={s.joker.length > 0}
              onClick={() => setFenster("joker")}
            />
          )}
          <SymbolKnopf
            symbol="auswertung"
            name="Auswertung"
            text="Auswertung"
            onClick={() => setFenster("auswertung")}
          />
          <SymbolKnopf
            symbol="schluessel"
            name="Moderatorcode"
            text="Moderatorcode"
            onClick={() => setFenster("code")}
          />
          <SymbolKnopf
            symbol="tastatur"
            name="Tastenkürzel"
            text="Tasten"
            onClick={() => setFenster("tasten")}
          />
          <SymbolKnopf
            symbol="mehr"
            name="Runde beenden oder löschen"
            text="Runde"
            onClick={() => {
              setLoeschenFragen(false);
              setFenster("ende");
            }}
          />
        </nav>
      </header>

      {fehler && (
        <Hinweis ton="fehler" dringend>
          {fehler}
        </Hinweis>
      )}

      <div className={stil.rasterflaeche}>
        <div className={stil.dashboardRaster} data-ohne-fragen={ohne || undefined}>
          {/* ---------------------------------------------------- Spieler */}
          <section className={stil.spalte} aria-label="Spieler">
            <h2 className={stil.spaltenKopf}>
              Spieler{" "}
              <span className={stil.nebensache}>
                {s.spieler.filter((x) => x.verbunden).length} verbunden
              </span>
            </h2>
            {s.teams.length > 0 && (
              <ol className={stil.teamstand} aria-label="Teams">
                {s.teams.map((t) => (
                  <li key={t.id}>
                    <span>{t.name}</span>
                    <strong>{t.punkte}</strong>
                  </li>
                ))}
              </ol>
            )}
            {s.spieler.length === 0 ? (
              <p className={stil.nebensache}>
                Noch niemand da. Zeig den QR-Code <Symbol name="qr" /> oder den Code{" "}
                {runde.code}.
              </p>
            ) : (
              <ol className={stil.spielerleiste}>
                {s.spieler.map((wer) => {
                  const weg = wer.verbunden
                    ? ""
                    : offlineSeit(wer.zuletzt_gesehen, s.jetzt);
                  return (
                    <li key={wer.id}>
                      <Druckflaeche
                        className={stil.spielerknopf}
                        onClick={() => setFenster({ spieler: wer })}
                        aria-label={`${wer.name}${weg ? `, offline ${weg}` : ""}, Platz ${wer.rang}, ${wer.punkte} Punkte - Aktionen`}
                      >
                        <span className={stil.rang}>{wer.rang}</span>
                        <span
                          className={stil.verbindung}
                          data-verbunden={wer.verbunden}
                        />
                        <span className={stil.platzname}>
                          {wer.name}
                          {wer.team_id && (
                            <span className={stil.nebensache}>
                              {" "}
                              · {s.teams.find((t) => t.id === wer.team_id)?.name}
                            </span>
                          )}
                          {weg && <span className={stil.offline}>{weg}</span>}
                        </span>
                        <span className={stil.platzpunkte}>{wer.punkte}</span>
                      </Druckflaeche>
                    </li>
                  );
                })}
              </ol>
            )}
          </section>

          {/* ---------------------------------------------------- Bühne */}
          <section className={stil.buehne} aria-label="Aktuelle Frage">
            {s.block_ende && (
              <BlockEndeLeitung
                block={s.block_ende}
                pool={[...s.joker, ...(s.joker_verdienen ?? [])]}
                schenken={(joker, spieler) =>
                  void handeln(() => schenkeJoker(id, joker, spieler))
                }
              />
            )}
            {ohne ? (
              <OhneLeitungBuehne
                s={s}
                umschalten={() => void handeln(() => schalteOhneLeitung(id, false))}
                aufsHandy={() => setFenster("code")}
              />
            ) : frage ? (
              <Buehne
                s={s}
                frage={frage}
                index={index}
                versatz={stand.versatz}
                haupt={haupt}
                siegerehrung={
                  s.phase === "aufgeloest" && !naechste && !beendet
                    ? () => {
                        setLoeschenFragen(false);
                        setFenster("ende");
                      }
                    : null
                }
                timer={timer}
                setTimer={setTimer}
                zeit={eingabe ?? String(vorschlag)}
                setZeit={zeitAendern}
                beendet={beendet}
                tu={tu}
                rundeId={id}
                bewerten={(antwort, wertung) =>
                  void handeln(() => bewerteAntwort(id, antwort.id, wertung))
                }
              />
            ) : (
              <div className={stil.buehneLeer}>
                {!beendet && (
                  <>
                    <p className={stil.kapitaelchen}>Mitspielen mit dem Code</p>
                    <p className={stil.buehnenCode}>{runde.code}</p>
                  </>
                )}
                <p className={stil.buehneHinweis}>
                  {beendet
                    ? "Die Runde ist beendet. Die Auswertung steht oben rechts."
                    : "Die Spieler treten gerade bei. Wähle eine Frage - sie bleibt verdeckt, bis du sie zeigst."}
                </p>
                {!beendet && s.fragen[0] && (
                  <Spielknopf
                    onClick={() => tu({ art: "frage", frage_id: s.fragen[0]!.id })}
                  >
                    <Symbol name="start" gefuellt /> Mit Frage 1 beginnen
                  </Spielknopf>
                )}
                {runde.status === "lobby" && (s.ohne_leitung_fragen ?? 0) > 0 && (
                  <Knopf
                    auspraegung="sekundaer"
                    onClick={() => void handeln(() => schalteOhneLeitung(id, true))}
                  >
                    Ohne Moderator spielen
                  </Knopf>
                )}
              </div>
            )}
          </section>

          {/* ---------------------------------------------------- Fragen */}
          {!ohne && (
            <section className={stil.spalte} aria-label="Fragen">
              <h2 className={stil.spaltenKopf}>
                Fragen{" "}
                <span className={stil.nebensache}>
                  {s.beantwortet.length}/{s.fragen.length}
                </span>
              </h2>
              <ol className={stil.fragenleiste}>
                {s.fragen.map((f, i) => {
                  const aktuell = f.id === frage?.id;
                  const gespielt = s.beantwortet.includes(f.id);
                  const problem = bildProblem(f);
                  return (
                    <li key={f.id}>
                      <Druckflaeche
                        className={stil.fragenknopf}
                        aria-current={aktuell ? "true" : undefined}
                        data-gespielt={gespielt || undefined}
                        data-problem={problem ? true : undefined}
                        disabled={beendet || aktuell}
                        onClick={() => tu({ art: "frage", frage_id: f.id })}
                        aria-label={`Frage ${i + 1} wählen: ${f.text}${problem ? " - Bild fehlt" : ""}`}
                        title={problem ?? undefined}
                      >
                        <span className={stil.fragennummer}>
                          {gespielt ? <Symbol name="haken" /> : i + 1}
                        </span>
                        <span className={stil.fragenzeile}>
                          <span className={stil.fragenkurz}>{f.text}</span>
                          <span className={stil.nebensache}>
                            {TYPWORT[f.daten.typ]}
                            {f.gespielt && !gespielt && (
                              <span className={stil.gespielt}>
                                {" "}
                                · gespielt am {kurzdatum(f.gespielt)}
                              </span>
                            )}
                            {problem && (
                              <span className={stil.fragenwarnung}>
                                {" "}
                                <Symbol name="warnung" /> Bild fehlt
                              </span>
                            )}
                          </span>
                        </span>
                      </Druckflaeche>
                    </li>
                  );
                })}
              </ol>
            </section>
          )}
        </div>
      </div>

      {/* ---------------------------------------------------- Dialoge */}
      <Dialog
        titel="Mitspielen"
        offen={fenster === "qr"}
        onSchliessen={() => setFenster(null)}
      >
        <div className={stil.dialogMitte}>
          <QrKarte url={basis === null ? null : beitrittsAdresse(basis, runde.code)} />
          <p className={stil.grosserCode}>{runde.code}</p>
          {runde.beitritt_offen && !beendet ? (
            <Knopf
              auspraegung="sekundaer"
              onClick={() =>
                void handeln(() =>
                  schalteTafel(id, qrAufTafel ? liveOhneQr(lobby) : "qr"),
                )
              }
            >
              {qrAufTafel ? "Auf der Tafel ausblenden" : "Auf der Tafel einblenden"}
            </Knopf>
          ) : (
            <Hinweis>
              Der Beitritt ist geschlossen - nur Rückkehrer kommen hinein.
            </Hinweis>
          )}
        </div>
      </Dialog>

      <Dialog
        titel="Teams"
        offen={fenster === "teams"}
        onSchliessen={() => setFenster(null)}
        breit
      >
        <TeamDialog
          teams={s.teams}
          spieler={s.spieler}
          darf={!beendet}
          anlegen={(name) => handeln(() => legeTeamAn(id, name))}
          aufloesen={(team) => void handeln(() => loescheTeam(id, team.id))}
          zuordnen={(wer, team) => void handeln(() => weiseTeamZu(id, wer.id, team))}
        />
      </Dialog>

      <Dialog
        titel="Auswertung"
        offen={fenster === "auswertung"}
        onSchliessen={() => setFenster(null)}
        breit
      >
        <Auswertung rundeId={id} beendet={beendet} />
      </Dialog>

      <Dialog
        titel="Moderatorcode"
        offen={fenster === "code"}
        onSchliessen={() => {
          setFenster(null);
          setCode(null);
        }}
      >
        <div className={stil.dialogMitte}>
          {code ? (
            <>
              <QrKarte url={basis === null ? null : leitungsAdresse(basis, code)} />
              <p className={stil.grosserCode}>{code}</p>
              <CodeTeilen
                code={code}
                adresse={basis === null ? null : leitungsAdresse(basis, code)}
              />
              <p className={stil.nebensache}>
                Damit übernimmt ein anderes Gerät die Leitung. Der vorige Code gilt nicht
                mehr.
              </p>
            </>
          ) : (
            <>
              <p>
                Der Moderatorcode wird nur einmal angezeigt und nirgends im Klartext
                gespeichert. Brauchst du ihn für ein anderes Gerät, stell einen neuen aus.
              </p>
              <Knopf
                onClick={() =>
                  void handeln(async () => {
                    setCode((await neuerModeratorcode(id)).moderatorcode);
                  })
                }
              >
                Neuen Moderatorcode ausstellen
              </Knopf>
            </>
          )}
        </div>
      </Dialog>

      <Dialog
        titel="Was zeigt die Tafel?"
        offen={fenster === "tafelansicht"}
        onSchliessen={() => setFenster(null)}
      >
        <TafelWahl
          ansicht={qrAufTafel ? "qr" : tafelansicht === "ohne_qr" ? "live" : tafelansicht}
          waehlen={(neu) =>
            void handeln(() => schalteTafel(id, neu === "live" ? liveOhneQr(lobby) : neu))
          }
          mitQr={runde.beitritt_offen && !beendet}
        />
      </Dialog>

      <Dialog
        titel="Joker der Runde"
        offen={fenster === "joker"}
        onSchliessen={() => setFenster(null)}
        breit
      >
        <JokerWahl
          aktiv={s.joker}
          verdienen={s.joker_verdienen}
          uebernehmen={(joker, verdienen) =>
            void handeln(async () => {
              const neu = await waehleJoker(id, joker, verdienen);
              setFenster(null);
              return neu;
            })
          }
        />
      </Dialog>

      <Dialog
        titel="Tastenkürzel"
        offen={fenster === "tasten"}
        onSchliessen={() => setFenster(null)}
      >
        <dl className={stil.tastenliste}>
          {TASTEN.map(([taste, wirkung]) => (
            <div key={taste}>
              <dt>
                <kbd>{taste}</kbd>
              </dt>
              <dd>{wirkung}</dd>
            </div>
          ))}
        </dl>
        <p className={stil.nebensache}>
          Die Kürzel gelten, solange kein Dialog offen ist und kein Eingabefeld den Fokus
          hat.
        </p>
      </Dialog>

      <Dialog
        titel="Runde"
        offen={fenster === "ende"}
        onSchliessen={() => setFenster(null)}
      >
        <div className={stil.formular}>
          {!beendet && (
            <Knopf
              auspraegung="sekundaer"
              onClick={() => {
                setFenster(null);
                tu({ art: "beenden" });
              }}
            >
              Runde beenden und Sieger zeigen
            </Knopf>
          )}
          {loeschenFragen ? (
            <div className={stil.rueckfrage} role="group" aria-label="Löschen bestätigen">
              <Hinweis ton="warnung">
                Die Runde verschwindet mit allen Spielern, Antworten und Punkten. Das
                lässt sich nicht rückgängig machen.
              </Hinweis>
              <div className={stil.steuerzeile}>
                <Knopf
                  auspraegung="primaer"
                  onClick={() =>
                    void handeln(async () => {
                      await loescheRunde(id);
                      zurueck();
                    })
                  }
                >
                  Ja, endgültig löschen
                </Knopf>
                <Knopf auspraegung="leise" onClick={() => setLoeschenFragen(false)}>
                  Abbrechen
                </Knopf>
              </div>
            </div>
          ) : (
            <Knopf auspraegung="leise" onClick={() => setLoeschenFragen(true)}>
              Runde mit allen Punkten löschen
            </Knopf>
          )}
        </div>
      </Dialog>

      <Dialog
        titel={typeof fenster === "object" && fenster ? fenster.spieler.name : ""}
        offen={typeof fenster === "object" && fenster !== null}
        onSchliessen={() => {
          setFenster(null);
          setWiederkehr(null);
        }}
      >
        {typeof fenster === "object" && fenster && (
          <SpielerDialog
            wer={s.spieler.find((x) => x.id === fenster.spieler.id) ?? fenster.spieler}
            jetzt={s.jetzt}
            wiederkehr={
              wiederkehr?.name === fenster.spieler.name ? wiederkehr.code : null
            }
            korrigieren={(punkte) =>
              void handeln(() => korrigiere(id, fenster.spieler.id, punkte))
            }
            codeAusstellen={() =>
              void handeln(async () => {
                setWiederkehr({
                  name: fenster.spieler.name,
                  code: await stelleWiederkehrAus(id, fenster.spieler.id),
                });
              })
            }
            entfernen={() => {
              setFenster(null);
              void handeln(() => entferneSpieler(id, fenster.spieler.id));
            }}
            joker={
              <JokerSchenken
                pool={[...s.joker, ...(s.joker_verdienen ?? [])]}
                gaben={(s.joker_gaben ?? []).filter(
                  (g) =>
                    g.an === fenster.spieler.name ||
                    g.an === s.teams.find((t) => t.id === fenster.spieler.team_id)?.name,
                )}
                schenken={(joker) =>
                  void handeln(() => schenkeJoker(id, joker, fenster.spieler.id))
                }
                zuruecknehmen={(gabe) =>
                  void handeln(() => nimmJokerZurueck(id, gabe.id))
                }
              />
            }
          />
        )}
      </Dialog>

      <p className="nur-vorlesen" aria-live="polite">
        {s.spieler.length} Spieler, {beendet ? "Beendet" : PHASEWORT[s.phase]}
      </p>
    </div>
  );
}

// ================================================================ Bühne

function Buehne({
  s,
  frage,
  index,
  versatz,
  haupt,
  siegerehrung,
  timer,
  setTimer,
  zeit,
  setZeit,
  beendet,
  tu,
  rundeId,
  bewerten,
}: {
  s: Steuerung;
  frage: Frage;
  index: number;
  versatz: number;
  haupt: Handlung | null;
  /** Nach der letzten Frage: der Weg zum Beenden. */
  siegerehrung: (() => void) | null;
  timer: boolean;
  setTimer: (an: boolean) => void;
  zeit: string;
  setZeit: (wert: string) => void;
  beendet: boolean;
  tu: (aktion: Aktion) => void;
  rundeId: string;
  bewerten: (antwort: AntwortSicht, wertung: Handwertung) => void;
}) {
  const buzzer = frage.daten.typ === "buzzer";
  const zu = buzzerZu(s);
  // Die Uhr stellt man dort, wo sie losläuft: beim Buzzer mit der Freigabe.
  const zeitwahl = buzzer ? zu : s.phase === "bereit";
  const offenOderZu = s.phase === "offen" || s.phase === "gesperrt";
  const problem = bildProblem(frage);

  return (
    <>
      <div className={stil.buehnenKopf}>
        <span className={stil.fragemeta}>
          <span>
            Frage {index + 1} von {s.fragen.length}
          </span>
          <Etikett>{TYPWORT[frage.daten.typ]}</Etikett>
          <Etikett ton="akzent">{frage.punkte} P.</Etikett>
        </span>
        {s.frist && s.phase === "offen" && (
          <Countdown frist={s.frist} versatz={versatz} />
        )}
      </div>
      <h2 className={stil.buehnenFrage}>{frage.text}</h2>
      <Moeglichkeiten s={s} />
      <JokerEinsaetze einsaetze={s.joker_einsaetze} />
      <p className={stil.loesungszeile}>
        <Symbol name="haken" /> {loesungstext(frage)}
      </p>

      {problem && !beendet && s.phase === "bereit" && (
        <Hinweis ton="warnung">{problem}</Hinweis>
      )}

      <div className={stil.steuerzeile}>
        {haupt && (
          <Spielknopf
            // Der zweite Klick eines Doppelklicks gälte schon der nächsten
            // Handlung: Frage gezeigt und sofort wieder gesperrt.
            onClick={(e) => {
              if (e.detail < 2) tu(haupt.aktion);
            }}
            title={`${haupt.wort} (Leertaste)`}
          >
            <Symbol name={haupt.symbol} gefuellt={haupt.symbol === "start"} />
            {haupt.wort}
          </Spielknopf>
        )}
        {siegerehrung && (
          <Spielknopf onClick={siegerehrung}>
            <Symbol name="weiter" /> Zur Siegerehrung
          </Spielknopf>
        )}
        {!beendet && zeitwahl && !problem && (
          <div className={stil.zeitwahl}>
            <Kaestchen
              className={stil.zeitschalter}
              checked={timer}
              onChange={(e) => setTimer(e.target.checked)}
            >
              Mit Timer
            </Kaestchen>
            <span className={stil.zeitfeld}>
              <Eingabe
                type="number"
                breite="zahl"
                groesse="sm"
                min={5}
                max={600}
                step={5}
                inputMode="numeric"
                value={zeit}
                disabled={!timer}
                aria-label="Sekunden"
                onChange={(e) => setZeit(e.target.value)}
              />
              <span aria-hidden="true">s</span>
            </span>
          </div>
        )}
        {(haupt?.aktion.art === "sperren" || (haupt && zu)) && (
          <SymbolKnopf
            symbol="auge"
            name="Sofort auflösen"
            onClick={() => tu({ art: "aufloesen" })}
          />
        )}
        {!beendet && s.phase === "gesperrt" && (
          <SymbolKnopf
            symbol="start"
            name="Eingabe wieder öffnen"
            onClick={() => tu({ art: "oeffnen" })}
          />
        )}
        {!beendet && s.phase !== "bereit" && (
          <SymbolKnopf
            symbol={s.bild_sichtbar ? "verborgen" : "bild"}
            name={
              !frage.hat_bild
                ? "Diese Frage hat kein Bild"
                : s.bild_sichtbar
                  ? "Bild verbergen"
                  : "Bild zeigen"
            }
            disabled={!frage.hat_bild}
            onClick={() => tu({ art: "bild", sichtbar: !s.bild_sichtbar })}
          />
        )}
        {frage.medien.includes("ton") && (
          <audio
            controls
            src={leitungsmediumAdresse(rundeId, "ton", frage.id)}
            className={stil.ton}
            aria-label="Ton zur Frage"
          />
        )}
      </div>

      <div className={stil.buehnenInhalt}>
        {buzzer ? (
          <BuzzerReihe s={s} darf={!beendet && offenOderZu} tu={tu} />
        ) : (
          <Antworten
            rundeId={rundeId}
            frage={frage}
            antworten={s.antworten}
            anzahlSpieler={s.spieler.length}
            aufgeloest={s.phase === "aufgeloest"}
            bewerten={bewerten}
          />
        )}
      </div>
    </>
  );
}

function BuzzerReihe({
  s,
  darf,
  tu,
}: {
  s: Steuerung;
  darf: boolean;
  tu: (aktion: Aktion) => void;
}) {
  // Solange ein späterer Druck noch vorbeiziehen kann, ist niemand dran.
  const wertet = s.buzzer_wertet ?? false;
  const zu = buzzerZu(s);
  const dran = wertet ? undefined : s.buzzer.find((b) => b.urteil === "wartet");
  return (
    <div className={stil.buzzerpult}>
      <p className={stil.buzzerDran} role="status">
        {s.phase === "aufgeloest" ? (
          "Aufgelöst."
        ) : wertet ? (
          "Gedrückt - wird ausgewertet …"
        ) : dran ? (
          <>
            <strong>{dran.spieler}</strong> ist dran - war die Antwort richtig?
          </>
        ) : zu ? (
          "Der Buzzer ist noch zu. Gib ihn frei, wenn alle die Frage sehen."
        ) : s.phase === "offen" ? (
          "Warte auf den ersten Druck …"
        ) : (
          "Zeig erst die Frage. Den Buzzer gibst du danach frei."
        )}
      </p>
      {darf && !zu && (
        <div className={stil.steuerzeile}>
          <Spielknopf
            ton="gut"
            disabled={!dran}
            onClick={() => tu({ art: "buzzer", richtig: true })}
          >
            <Symbol name="haken" /> Richtig
          </Spielknopf>
          <Spielknopf
            ton="fehler"
            disabled={!dran}
            onClick={() => tu({ art: "buzzer", richtig: false })}
          >
            <Symbol name="kreuz" /> Falsch - nächster
          </Spielknopf>
          <SymbolKnopf
            symbol="zurueck"
            name="Buzzer sperren und neu ansetzen"
            onClick={() => tu({ art: "buzzer/zuruecksetzen" })}
          />
        </div>
      )}
      {darf && !zu && s.phase !== "aufgeloest" && (
        <p className={stil.nebensache}>
          Bei „Falsch“ bekommen alle anderen automatisch 1 Punkt.
        </p>
      )}
      {s.buzzer.length > 0 && (
        <ol className={stil.buzzerliste} aria-label="Buzzer-Reihenfolge">
          {s.buzzer.map((b) => (
            <li key={b.spieler_id} data-urteil={b.urteil}>
              <span className={stil.rang}>{b.position}</span>
              <span className={stil.platzname}>{b.spieler}</span>
              {b.reaktion_ms != null && (
                <span className={stil.nebensache}>
                  {sekunden(b.reaktion_ms)}
                  {(b.ausgleich_ms ?? 0) >= SPUERBARER_AUSGLEICH &&
                    ` · Netz +${sekunden(b.ausgleich_ms ?? 0)}`}
                </span>
              )}
              <span className={stil.nebensache}>{b.urteil}</span>
            </li>
          ))}
        </ol>
      )}
    </div>
  );
}

/** Ab so viel Ausgleich lohnt der Hinweis: Hier hat das Netz mitgespielt. */
const SPUERBARER_AUSGLEICH = 200;

function sekunden(ms: number): string {
  return `${(ms / 1000).toLocaleString("de-DE", {
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  })} s`;
}

function Antworten({
  rundeId,
  frage,
  antworten,
  anzahlSpieler,
  aufgeloest,
  bewerten,
}: {
  rundeId: string;
  frage: Frage;
  antworten: AntwortSicht[];
  anzahlSpieler: number;
  aufgeloest: boolean;
  bewerten: (antwort: AntwortSicht, wertung: Handwertung) => void;
}) {
  // Was noch getippt wird, steht mit „tippt“ in der Liste, zählt aber nicht.
  const abgegeben = aufgeloest
    ? antworten.length
    : antworten.filter((a) => a.eingeloggt).length;
  const anteil = anzahlSpieler ? abgegeben / anzahlSpieler : 0;
  const verteilung = verteilungAus(frage, antworten);
  const sortiert = sortierteAntworten(antworten, aufgeloest);
  const klickbild = frage.daten.typ === "hotspot" && frage.hat_bild;
  return (
    <div className={stil.antwortbereich}>
      <div
        className={stil.fortschritt}
        aria-label={`${abgegeben} von ${anzahlSpieler} haben geantwortet`}
      >
        <span>
          {abgegeben} / {anzahlSpieler} Antworten
        </span>
        <span className={stil.fortschrittsbalken}>
          <span style={{ width: `${Math.round(anteil * 100)}%` }} />
        </span>
      </div>
      {verteilung && antworten.length > 0 && (
        <Verteilung frage={frage} zaehler={verteilung} gesamt={antworten.length} />
      )}
      <div className={stil.antwortteile}>
        {klickbild && <Klickbild rundeId={rundeId} frage={frage} antworten={sortiert} />}
        {antworten.length === 0 ? (
          <p className={stil.nebensache}>Noch keine Antwort.</p>
        ) : (
          <ul className={stil.antwortgitter}>
            {sortiert.map((antwort, i) => (
              <AntwortKarte
                key={antwort.id}
                nummer={klickbild && klickpunkt(antwort) ? i + 1 : undefined}
                antwort={antwort}
                aufgeloest={aufgeloest}
                bewerten={bewerten}
              />
            ))}
          </ul>
        )}
      </div>
    </div>
  );
}

/** Wohin jemand ins Bild getippt hat - `null` etwa bei einem Freilos. */
function klickpunkt(antwort: AntwortSicht): { x: number; y: number } | null {
  const { x, y } = antwort.wert;
  return typeof x === "number" && typeof y === "number" ? { x, y } : null;
}

/**
 * Das Bild mit der Lösung und allen Klicks. Die Punkte tragen Nummern statt
 * Namen: Liegen vier dicht beieinander, bleibt das lesbar - der Name steht
 * mit derselben Nummer in der Liste. Die Nummer sitzt neben dem Punkt, reihum
 * in einer anderen Ecke, und der Lösungskreis liegt obenauf.
 */
function Klickbild({
  rundeId,
  frage,
  antworten,
}: {
  rundeId: string;
  frage: Frage;
  antworten: AntwortSicht[];
}) {
  const ziele = frage.daten.typ === "hotspot" ? frage.daten.ziele : [];
  return (
    <figure className={stil.klickbild} aria-label="Klicks im Bild">
      <div className={stil.tafelbildrahmen}>
        <img
          src={leitungsmediumAdresse(rundeId, "bild", frage.id)}
          alt="Bild zur Frage"
          className={stil.bild}
        />
        {antworten.map((antwort, i) => {
          const punkt = klickpunkt(antwort);
          return (
            punkt && (
              <span
                key={antwort.id}
                role="img"
                aria-label={`Klick von ${antwort.spieler}`}
                title={antwort.spieler}
                className={stil.klickpunkt}
                style={{ left: `${punkt.x}%`, top: `${punkt.y}%` }}
                data-ecke={i % 4}
              >
                <span className={stil.klicknummer}>{i + 1}</span>
              </span>
            )
          );
        })}
        {ziele.map((ziel, i) => (
          <span
            key={i}
            className={stil.zielkreis}
            data-testid="zielkreis"
            style={{
              left: `${ziel.x}%`,
              top: `${ziel.y}%`,
              width: `${ziel.radius * 2}%`,
            }}
            aria-hidden="true"
          />
        ))}
      </div>
      <figcaption className={stil.nebensache}>
        Grüner Kreis: die Lösung. Abweichung: Pixel im Originalbild bis zur Kreismitte.
      </figcaption>
    </figure>
  );
}

/**
 * Was die Spieler zur Wahl haben, in ihrer Reihenfolge - zum Vorlesen, schon
 * bevor die Frage auf den Handys steht.
 */
function Moeglichkeiten({ s }: { s: Steuerung }) {
  const sicht = s.vorlesen;
  if (!sicht || s.phase === "aufgeloest") return null;
  const rechts = sicht.rechts.map((element) => element.text);
  const einfach = [
    ...sicht.optionen,
    ...sicht.bildoptionen.map((text, i) => text || `Bild ${i + 1}`),
  ];
  return (
    <>
      <Vorleseliste name="Zum Vorlesen" texte={einfach} zeichen={BUCHSTABEN} />
      <Vorleseliste
        name="Zum Vorlesen"
        texte={sicht.elemente.map((element) => element.text)}
      />
      <Vorleseliste name="Zum Vorlesen, links" texte={sicht.links} zeichen="12345678" />
      <Vorleseliste name="Zum Vorlesen, rechts" texte={rechts} zeichen={BUCHSTABEN} />
      {sicht.minimum !== null && sicht.maximum !== null && (
        <p className={stil.nebensache}>
          Zwischen {zahl(sicht.minimum)} und {zahl(sicht.maximum, sicht.einheit)}
        </p>
      )}
    </>
  );
}

function Vorleseliste({
  name,
  texte,
  zeichen,
}: {
  name: string;
  texte: string[];
  /** Je Eintrag ein Zeichen, dasselbe wie an der Tafel. */
  zeichen?: string;
}) {
  if (texte.length === 0) return null;
  return (
    <ol className={stil.vorlesen} aria-label={name}>
      {texte.map((text, i) => (
        <li key={i}>
          {zeichen && (
            <span className={stil.optionsbuchstabe} aria-hidden="true">
              {zeichen[i]}
            </span>
          )}
          {text}
        </li>
      ))}
    </ol>
  );
}

function Verteilung({
  frage,
  zaehler,
  gesamt,
}: {
  frage: Frage;
  zaehler: number[];
  gesamt: number;
}) {
  const d = frage.daten;
  const optionen = d.typ === "auswahl" || d.typ === "bildauswahl" ? d.optionen : [];
  return (
    <ol className={stil.verteilung} aria-label="Verteilung">
      {optionen.map((option, i) => (
        <li key={i} data-richtig={option.richtig || undefined}>
          <span className={stil.optionsbuchstabe} aria-hidden="true">
            {BUCHSTABEN[i]}
          </span>
          <span className={stil.verteilungText}>{option.text || `Bild ${i + 1}`}</span>
          <span className={stil.verteilungBalken} aria-hidden="true">
            <span
              style={{
                width: `${Math.round(((zaehler[i] ?? 0) / gesamt) * 100)}%`,
              }}
            />
          </span>
          <span className={stil.verteilungZahl}>{zaehler[i] ?? 0}</span>
        </li>
      ))}
    </ol>
  );
}

function AntwortKarte({
  nummer,
  antwort,
  aufgeloest,
  bewerten,
}: {
  /** Die Nummer des Klicks im Bild darüber. */
  nummer: number | undefined;
  antwort: AntwortSicht;
  aufgeloest: boolean;
  bewerten: (antwort: AntwortSicht, wertung: Handwertung) => void;
}) {
  // Automatisch bewertet: die Punkte als Etikett, das Feld nur auf Wunsch.
  // Von Hand zu bewerten: das Feld sofort - dort wartet die Leitung.
  const [aendern, setAendern] = useState(false);
  const vonHand = antwort.richtig === null;
  return (
    <li
      className={stil.antwortkarte}
      aria-label={`Antwort von ${antwort.spieler}`}
      data-richtig={antwort.richtig === null ? undefined : antwort.richtig}
    >
      <span className={stil.antwortname}>
        {nummer !== undefined && <span className={stil.klicknummer}>{nummer}</span>}
        {antwort.spieler}
        {!antwort.eingeloggt && !aufgeloest && (
          <span className={stil.nebensache}> · tippt</span>
        )}
      </span>
      <span className={stil.antworttext}>{antwort.anzeige}</span>
      {aufgeloest && (
        <span className={stil.wertungszeile}>
          {vonHand || aendern ? (
            <PunkteFeld
              antwort={antwort}
              bewerten={(wen, wertung) => {
                setAendern(false);
                bewerten(wen, wertung);
              }}
            />
          ) : (
            <Chip
              className={stil.punkteChip}
              aria-label={`Punkte für ${antwort.spieler} ändern`}
              title="Punkte ändern"
              onClick={() => setAendern(true)}
            >
              {antwort.punkte ?? 0} P.
            </Chip>
          )}
          {/* Das letzte Wort hat die Leitung: Wo schon ein Urteil steht, dreht
              ein Knopf es um; wo keines steht, liegen beide bereit. */}
          {[true, false]
            .filter((richtig) => antwort.richtig !== richtig)
            .map((richtig) => {
              const wort = vonHand
                ? richtig
                  ? "Richtig"
                  : "Falsch"
                : richtig
                  ? "Doch richtig"
                  : "Doch falsch";
              return (
                <Chip
                  key={wort}
                  aria-label={`${wort} - Antwort von ${antwort.spieler}`}
                  onClick={() => bewerten(antwort, { richtig })}
                >
                  <Symbol name={richtig ? "haken" : "kreuz"} /> {wort}
                </Chip>
              );
            })}
        </span>
      )}
    </li>
  );
}

function PunkteFeld({
  antwort,
  bewerten,
}: {
  antwort: AntwortSicht;
  bewerten: (antwort: AntwortSicht, wertung: Handwertung) => void;
}) {
  const [wert, setWert] = useState(String(antwort.punkte ?? ""));
  useEffect(() => setWert(String(antwort.punkte ?? "")), [antwort.punkte]);
  return (
    <form
      className={stil.punkteform}
      onSubmit={(e) => {
        e.preventDefault();
        if (wert.trim() !== "") bewerten(antwort, { punkte: Number(wert) });
      }}
    >
      <Beschriftet
        text={<>Punkte für {antwort.spieler}</>}
        verborgen
        className={stil.punkteLabel}
      >
        <Eingabe
          breite="zahl"
          groesse="sm"
          className={stil.punkteEingabe}
          type="number"
          inputMode="numeric"
          value={wert}
          onChange={(e) => setWert(e.target.value)}
          data-offen={antwort.richtig === null}
        />
      </Beschriftet>
      <Zeichenknopf
        type="submit"
        zeichen="haken"
        beschriftung={`Punkte für ${antwort.spieler} speichern`}
      />
    </form>
  );
}

// ================================================================ Dialoge

function SpielerDialog({
  wer,
  jetzt,
  wiederkehr,
  korrigieren,
  codeAusstellen,
  entfernen,
  joker,
}: {
  wer: SpielerSicht;
  jetzt: string;
  wiederkehr: Wiederkehrcode | null;
  korrigieren: (punkte: number) => void;
  codeAusstellen: () => void;
  entfernen: () => void;
  /** Joker schenken - nur, wenn die Runde Joker hat. */
  joker?: ReactNode;
}) {
  return (
    <div className={stil.formular}>
      <p className={stil.dialogZahl}>
        {wer.punkte} <span className={stil.nebensache}>Punkte · Platz {wer.rang}</span>
      </p>
      {!wer.verbunden && (
        <p className={stil.nebensache}>
          Offline - zuletzt gesehen {offlineSeit(wer.zuletzt_gesehen, jetzt)}.
        </p>
      )}
      <div className={stil.steuerzeile}>
        <Knopf
          auspraegung="sekundaer"
          onClick={() => korrigieren(1)}
          aria-label={`${wer.name} einen Punkt geben`}
        >
          <Symbol name="plus" /> 1 Punkt
        </Knopf>
        <Knopf
          auspraegung="sekundaer"
          onClick={() => korrigieren(-1)}
          aria-label={`${wer.name} einen Punkt abziehen`}
        >
          <Symbol name="minus" /> 1 Punkt
        </Knopf>
        <Gutschrift wer={wer} korrigieren={korrigieren} />
      </div>
      {joker}
      {wiederkehr ? (
        <Hinweis ton="gut">
          Wiederkehrcode: <strong className={stil.code}>{wiederkehr.code}</strong> - gilt
          15 Minuten und einmal. Unter „Ich war schon dabei“ mit dem Namen eingeben.
        </Hinweis>
      ) : (
        <Knopf auspraegung="leise" onClick={codeAusstellen}>
          <Symbol name="schluessel" /> Wiederkehrcode für ein neues Gerät
        </Knopf>
      )}
      <Knopf auspraegung="leise" onClick={entfernen}>
        <Symbol name="kreuz" /> {wer.name} aus der Runde entfernen
      </Knopf>
    </div>
  );
}

/** Eine freie Punktzahl - für die Zusatzaufgabe, die in keinem Quiz steht. */
function Gutschrift({
  wer,
  korrigieren,
}: {
  wer: SpielerSicht;
  korrigieren: (punkte: number) => void;
}) {
  const [wert, setWert] = useState("");
  const punkte = Number(wert);
  const gueltig = Number.isInteger(punkte) && punkte !== 0 && Math.abs(punkte) <= 100;
  return (
    <form
      className={stil.punkteform}
      onSubmit={(e) => {
        e.preventDefault();
        if (!gueltig) return;
        korrigieren(punkte);
        setWert("");
      }}
    >
      <Beschriftet
        text={<>Punkte für {wer.name}</>}
        verborgen
        className={stil.punkteLabel}
      >
        <Eingabe
          breite="zahl"
          className={stil.punkteEingabe}
          type="number"
          min={-100}
          max={100}
          step={1}
          placeholder="± P."
          value={wert}
          onChange={(e) => setWert(e.target.value)}
        />
      </Beschriftet>
      <Zeichenknopf
        type="submit"
        zeichen="haken"
        beschriftung={`Punkte für ${wer.name} gutschreiben`}
        disabled={!gueltig}
      />
    </form>
  );
}

function TeamDialog({
  teams,
  spieler,
  darf,
  anlegen,
  aufloesen,
  zuordnen,
}: {
  teams: TeamPlatz[];
  spieler: SpielerSicht[];
  darf: boolean;
  anlegen: (name: string) => Promise<boolean>;
  aufloesen: (team: TeamPlatz) => void;
  zuordnen: (wer: SpielerSicht, team: string | null) => void;
}) {
  const [name, setName] = useState("");

  async function absenden(e: FormEvent) {
    e.preventDefault();
    if (await anlegen(name)) setName("");
  }

  return (
    <div className={stil.teamdialog}>
      <div className={stil.formular}>
        <p className={stil.nebensache}>
          Ohne Teams spielt jeder für sich. Mit Teams zählen die Punkte zusammen, je Team
          gilt ein Buzzer.
        </p>
        {darf && (
          <form className={stil.eroeffnen} onSubmit={(e) => void absenden(e)}>
            <Feld
              beschriftung="Neues Team"
              value={name}
              maxLength={30}
              onChange={(e) => setName(e.target.value)}
            />
            <Knopf type="submit" auspraegung="sekundaer" disabled={name.trim() === ""}>
              Team anlegen
            </Knopf>
          </form>
        )}
        <ul className={stil.liste}>
          {teams.map((team) => (
            <li key={team.id} className={stil.listenzeile}>
              <span className={stil.zeilentext}>
                {team.name}{" "}
                <span className={stil.nebensache}>
                  · {team.mitglieder} · {team.punkte} P.
                </span>
              </span>
              {darf && (
                <SymbolKnopf
                  symbol="kreuz"
                  name={`Team ${team.name} auflösen`}
                  onClick={() => aufloesen(team)}
                />
              )}
            </li>
          ))}
        </ul>
      </div>
      {teams.length > 0 && (
        <ul className={stil.liste} aria-label="Einteilung">
          {spieler.map((wer) => (
            <li key={wer.id} className={stil.listenzeile}>
              <span className={stil.zeilentext}>{wer.name}</span>
              <Beschriftet
                text={<>Team von {wer.name}</>}
                verborgen
                className={stil.auswahl}
              >
                <Wahl
                  value={wer.team_id ?? ""}
                  onChange={(e) => zuordnen(wer, e.target.value || null)}
                >
                  <option value="">ohne Team</option>
                  {teams.map((t) => (
                    <option key={t.id} value={t.id}>
                      {t.name}
                    </option>
                  ))}
                </Wahl>
              </Beschriftet>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}

type Rueckblick =
  | { phase: "laedt" }
  | { phase: "fertig"; fragen: FrageAuswertung[] }
  | { phase: "fehler"; nachricht: string };

function Auswertung({ rundeId, beendet }: { rundeId: string; beendet: boolean }) {
  const [rueckblick, setRueckblick] = useState<Rueckblick>({ phase: "laedt" });

  useEffect(() => {
    const controller = new AbortController();
    ladeAuswertung(rundeId, controller.signal)
      .then((fragen) => setRueckblick({ phase: "fertig", fragen }))
      .catch((grund: unknown) => {
        if (!controller.signal.aborted)
          setRueckblick({ phase: "fehler", nachricht: meldung(grund) });
      });
    return () => controller.abort();
  }, [rundeId]);

  return (
    <div className={stil.auswertung}>
      <div className={stil.steuerzeile}>
        <a className={stil.verweis} href={ergebnisAdresse(rundeId)} download>
          Ergebnis als CSV herunterladen
        </a>
        {beendet ? (
          <a className={stil.verweis} href={urkundenAdresse(rundeId)} download>
            Alle Urkunden als PDF (eine Seite je Spieler)
          </a>
        ) : (
          <span className={stil.nebensache}>Urkunden gibt es am Ende der Runde.</span>
        )}
      </div>
      {rueckblick.phase === "laedt" && (
        <div role="status" aria-label="Auswertung wird geladen">
          <Platzhalter hoehe="6rem" />
        </div>
      )}
      {rueckblick.phase === "fehler" && (
        <Hinweis ton="fehler" dringend>
          {rueckblick.nachricht}
        </Hinweis>
      )}
      {rueckblick.phase === "fertig" &&
        (rueckblick.fragen.length === 0 ? (
          <p className={stil.nebensache}>Noch keine Frage aufgelöst.</p>
        ) : (
          rueckblick.fragen.map((f) => (
            <section key={f.frage_id} className={stil.auswertungsfrage}>
              <div className={stil.fragemeta}>
                <span>
                  Frage {f.nummer} · {TYPWORT[f.typ]}
                </span>
                <Etikett ton={f.richtig > 0 ? "gut" : "neutral"}>
                  {f.richtig} von {f.gesamt} richtig
                </Etikett>
              </div>
              <h3 className={stil.zeilentext}>{f.text}</h3>
              <p className={stil.nebensache}>Lösung: {f.loesung}</p>
              <ul className={stil.liste}>
                {f.antworten.map((a, i) => (
                  <li key={i} className={stil.listenzeile}>
                    <span className={stil.zeilentext}>
                      <strong>{a.spieler}</strong> {a.anzeige}
                    </span>
                    <Etikett
                      ton={a.richtig === null ? "warnung" : a.richtig ? "gut" : "neutral"}
                    >
                      {a.punkte ?? "?"} P.
                    </Etikett>
                  </li>
                ))}
              </ul>
            </section>
          ))
        ))}
    </div>
  );
}
