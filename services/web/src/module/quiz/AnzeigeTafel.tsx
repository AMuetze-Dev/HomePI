import { useEffect, useLayoutEffect, useRef, useState, type FormEvent } from "react";
import { useSearchParams } from "react-router-dom";

import { QrKarte } from "../../seiten/QrKarte";
import { Feld, Hinweis, Karte, Knopf, Platzhalter, Tafel } from "../../ui";
import { codeAusEingabe, codeGrund, restSekunden, useRundenstand } from "./abruf";
import { beitrittsAdresse, useBasisAdresse } from "./adresse";
import { liveOhneQr, qrSichtbar } from "./tafelsicht";
import {
  rundenbildAdresse,
  rundenmediumAdresse,
  type Platz,
  type Rundenstand,
  type Tafelansicht,
  type TeamPlatz,
} from "./api";
import { Reaktionsflaeche } from "./AbschlussTeile";
import { useSchwebende } from "./reaktionen";
import { JokerEinsaetze } from "./JokerTeile";
import { tonMoeglich, useTafelKlang, useTonSchalter } from "./klang";
import { Symbol, SymbolKnopf } from "./Symbol";
import { BlockEnde, Bloeckeansicht, Statistikansicht, TafelReiter } from "./TafelTeile";
import { Stufenbild } from "./Stufenbild";
import { Verbindung } from "./Verbindung";
import { useWachhalten } from "../gemeinsam/wachhalten";
import { useEntsperrt, useVorrat, useVorratKontext, VorratKontext } from "./vorrat";
import stil from "./Quiz.module.css";

const BUCHSTABEN = "ABCDEFGH";

/**
 * Die Anzeigetafel für den Beamer - aus fünf Metern lesbar.
 *
 * Kein Bedienelement, keine Kästen: Die Frage ist das Größte im Raum, die
 * Rangliste das Zweitgrößte, und alles andere tritt zurück. Ohne Konto
 * erreichbar, wie das Dashboard beim Tischtennis - sie zeigt nur, was jeder
 * Mitspieler ohnehin sieht.
 */
export function AnzeigeTafel() {
  const [suche, setSuche] = useSearchParams();
  const code = suche.get("code") ? codeAusEingabe(suche.get("code") ?? "") : null;
  const [eingabe, setEingabe] = useState("");
  // Der Laptop am Beamer schläft sonst zwischen zwei Fragen ein.
  useWachhalten(code !== null);

  if (code === null) {
    const absenden = (ereignis: FormEvent) => {
      ereignis.preventDefault();
      setSuche({ code: codeAusEingabe(eingabe) });
    };
    return (
      <Tafel titel="Anzeigetafel">
        {/* Die Tafel selbst ist bildschirmbreit, der Einstieg nicht: Ein
            sechsstelliges Codefeld über 1.800 px war eine Zeile, die man
            suchen musste. */}
        <Karte className={stil.einstieg}>
          <form className={stil.formular} onSubmit={absenden}>
            <p>
              Frage, Countdown und Rangliste für Fernseher oder Beamer. Den Code zeigt die
              Spielleitung.
            </p>
            <Feld
              beschriftung="Rundencode"
              value={eingabe}
              onChange={(e) => setEingabe(e.target.value)}
              autoComplete="off"
              className={stil.codefeld}
            />
            <Knopf
              type="submit"
              auspraegung="primaer"
              disabled={codeAusEingabe(eingabe).length !== 6}
              grund={codeGrund(codeAusEingabe(eingabe))}
            >
              Anzeigen
            </Knopf>
          </form>
        </Karte>
      </Tafel>
    );
  }
  return <Anzeige code={code} />;
}

/**
 * Vollbild für den Beamer: ohne Kopfleiste der Hülle, ohne Browserrahmen.
 * Angeboten nur, wo der Browser es kann; die Taste F schaltet um.
 */
function useVollbild() {
  const flaeche = useRef<HTMLDivElement>(null);
  const [aktiv, setAktiv] = useState(false);
  const moeglich =
    typeof document !== "undefined" &&
    typeof document.documentElement.requestFullscreen === "function";

  useEffect(() => {
    const merken = () => setAktiv(document.fullscreenElement != null);
    document.addEventListener("fullscreenchange", merken);
    return () => document.removeEventListener("fullscreenchange", merken);
  }, []);

  const umschalten = () => {
    if (document.fullscreenElement) void document.exitFullscreen?.();
    else void flaeche.current?.requestFullscreen?.();
  };

  useTaste("f", moeglich ? umschalten : null);

  return { flaeche, aktiv, moeglich, umschalten };
}

/** Eine Taste der Tafel - nicht, solange jemand tippt oder sie gehalten wird. */
function useTaste(taste: string, handlung: (() => void) | null) {
  useEffect(() => {
    if (!handlung) return;
    const druck = (e: KeyboardEvent) => {
      if (e.ctrlKey || e.metaKey || e.altKey || e.defaultPrevented || e.repeat) return;
      const ziel = e.target;
      if (ziel instanceof HTMLElement && ["INPUT", "TEXTAREA"].includes(ziel.tagName))
        return;
      if (e.key.toLowerCase() === taste) handlung();
    };
    window.addEventListener("keydown", druck);
    return () => window.removeEventListener("keydown", druck);
  });
}

function Anzeige({ code }: { code: string }) {
  const { schwebende, dazu } = useSchwebende();
  const { abruf, getrennt } = useRundenstand(code, { beiReaktion: dazu, tafel: true });
  const vorrat = useVorrat(
    code,
    abruf.phase === "fertig" && abruf.stand.phase === "offen",
  );
  // Die Leitung bestimmt, was die Tafel zeigt. Wer sie auf dem eigenen Gerät
  // hat, schaltet dort um - bis die Leitung wieder umschaltet.
  const vorgabe = abruf.phase === "fertig" ? (abruf.stand.tafel ?? "live") : "live";
  const [lokal, setLokal] = useState<Tafelansicht | null>(null);
  useEffect(() => setLokal(null), [vorgabe]);
  const ansicht = lokal ?? vorgabe;
  // Hier eingeblendet und dann kommt die nächste Frage: Der QR-Code geht weg.
  const frage = abruf.phase === "fertig" ? abruf.stand.frage : null;
  const fragestand = frage ? `${frage.nummer}-${frage.text !== null}` : "";
  useEffect(() => setLokal((v) => (v === "qr" ? null : v)), [fragestand]);
  const lage = {
    lobby: frage === null,
    beitrittOffen: abruf.phase === "fertig" && abruf.stand.beitritt_offen,
    beendet: abruf.phase === "fertig" && abruf.stand.status === "beendet",
  };
  const qr = qrSichtbar(ansicht, lage);
  const qrMoeglich = lage.beitrittOffen && !lage.beendet;
  const qrUmschalten = () => setLokal(qr ? liveOhneQr(lage.lobby) : "qr");
  useTaste("q", qrMoeglich ? qrUmschalten : null);
  const basis = useBasisAdresse();
  const vollbild = useVollbild();
  const ton = useTonSchalter();
  useTafelKlang(
    abruf.phase === "fertig" ? abruf.stand : null,
    abruf.phase === "fertig" ? abruf.versatz : 0,
    ton.an,
  );

  if (abruf.phase === "laedt") {
    return (
      <div className={stil.buehnenbild} role="status" aria-label="Runde wird geladen">
        <Platzhalter breite="40%" hoehe="2rem" />
        <Platzhalter hoehe="20rem" />
      </div>
    );
  }
  if (abruf.phase === "fehler") {
    return (
      <Tafel titel="Anzeigetafel">
        <Hinweis ton="fehler" dringend>
          {abruf.nachricht}
        </Hinweis>
      </Tafel>
    );
  }

  const { stand, versatz } = abruf;
  const adresse = basis === null ? null : beitrittsAdresse(basis, stand.code);
  const lobby = !stand.frage && stand.status !== "beendet";

  return (
    <VorratKontext.Provider value={vorrat}>
      <div
        className={stil.buehnenbild}
        ref={vollbild.flaeche}
        data-vollbild={vollbild.aktiv}
      >
        <Verbindung getrennt={getrennt} />
        {stand.reaktionen_an !== false && <Reaktionsflaeche schwebende={schwebende} />}
        <header className={stil.tafelkopf}>
          <h1 className={stil.tafeltitel}>{stand.titel}</h1>
          <span className={stil.tafelcode}>
            <span className={stil.kapitaelchen}>Code</span> {stand.code}
          </span>
          {tonMoeglich() && (
            <SymbolKnopf
              symbol={ton.an ? "ton" : "tonAus"}
              name={ton.an ? "Ton ausschalten" : "Ton einschalten"}
              aria-pressed={ton.an}
              className={stil.vollbildknopf}
              onClick={ton.umschalten}
            />
          )}
          {qrMoeglich && (
            <SymbolKnopf
              symbol="qr"
              name={qr ? "QR-Code ausblenden" : "QR-Code einblenden"}
              aktiv={qr}
              className={stil.vollbildknopf}
              onClick={qrUmschalten}
            />
          )}
          <TafelReiter
            ansicht={qr ? "qr" : ansicht === "ohne_qr" ? "live" : ansicht}
            waehlen={(neu) => setLokal(neu === "live" ? liveOhneQr(lage.lobby) : neu)}
          />
          {vollbild.moeglich && (
            <SymbolKnopf
              symbol={vollbild.aktiv ? "vollbildAus" : "vollbild"}
              name={vollbild.aktiv ? "Vollbild beenden" : "Vollbild"}
              className={stil.vollbildknopf}
              onClick={vollbild.umschalten}
            />
          )}
        </header>

        {qr ? (
          <QrGross stand={stand} adresse={adresse} />
        ) : ansicht === "bloecke" ? (
          <Bloeckeansicht bloecke={stand.bloecke ?? []} />
        ) : ansicht === "statistik" ? (
          stand.statistik ? (
            <Statistikansicht s={stand.statistik} />
          ) : (
            <div className={stil.gleich}>
              <p className={stil.gleichText}>Noch keine Statistik.</p>
            </div>
          )
        ) : stand.status === "beendet" ? (
          <Siegerehrung stand={stand} />
        ) : lobby ? (
          <Lobby stand={stand} />
        ) : (
          <div className={stil.tafelraster}>
            <section className={stil.tafelhaupt} aria-label="Aktuelle Frage">
              <Fragefeld stand={stand} versatz={versatz} />
            </section>
            <aside className={stil.tafelseite}>
              {stand.teams.length > 0 && <TeamRangliste teams={stand.teams} />}
              <Bestenliste plaetze={stand.rangliste} />
            </aside>
          </div>
        )}
      </div>
    </VorratKontext.Provider>
  );
}

// ================================================================ Lobby

/** Alle da, die erste Frage kommt gleich: Der Bildschirm gehört den Namen. */
function Lobby({ stand }: { stand: Rundenstand }) {
  return (
    <div className={stil.lobby}>
      <Dabei stand={stand} />
      {!stand.beitritt_offen && (
        <p className={stil.nebensache}>Der Beitritt ist geschlossen.</p>
      )}
    </div>
  );
}

/** Der Beitritt, so groß es geht - scannen soll man auch vom Sofa aus können. */
function QrGross({ stand, adresse }: { stand: Rundenstand; adresse: string | null }) {
  return (
    <div className={stil.qrRahmen}>
      <section className={stil.qrGross} aria-label="Mitspielen">
        <QrKarte url={adresse} nurCode />
        <div className={stil.lobbyText}>
          <p className={stil.kapitaelchen}>Mitspielen mit dem Code</p>
          <p className={stil.lobbyCode} aria-label={`Code ${stand.code}`}>
            {stand.code.split("").map((zeichen, i) => (
              <span key={i} aria-hidden="true">
                {zeichen}
              </span>
            ))}
          </p>
          {adresse && (
            <p className={stil.lobbyAdresse}>{adresse.replace(/^https?:\/\//, "")}</p>
          )}
          <Dabei stand={stand} />
        </div>
      </section>
    </div>
  );
}

function Dabei({ stand }: { stand: Rundenstand }) {
  const anzahl = stand.rangliste.length;
  return (
    <>
      <p className={stil.lobbyZahl}>
        <strong>{anzahl}</strong> {anzahl === 1 ? "Person ist" : "Personen sind"} dabei
      </p>
      {anzahl > 0 && (
        <ul className={stil.lobbyNamen} aria-label="Mitspieler">
          {stand.rangliste.map((p) => (
            <li key={p.name}>{p.name}</li>
          ))}
        </ul>
      )}
    </>
  );
}

// ================================================================ Frage

function Fragefeld({ stand, versatz }: { stand: Rundenstand; versatz: number }) {
  const frage = stand.frage!;
  const entsperrt = useEntsperrt(
    useVorratKontext(),
    frage.text === null ? null : frage.nummer,
    stand.schluessel,
  );
  /** Klein (aus dem Vorrat oder übers Netz), solange die scharfe lädt. */
  const klein = (teil: string, netz: string) =>
    entsperrt.bereit ? (entsperrt.urls[teil] ?? netz) : null;
  if (frage.text === null) {
    return (
      <div className={stil.gleich}>
        <p className={stil.kapitaelchen}>
          Frage {frage.laufend ?? frage.nummer} von {frage.anzahl}
          {frage.kategorie && ` · ${frage.kategorie}`}
        </p>
        <p className={stil.gleichText}>Gleich geht es los …</p>
      </div>
    );
  }

  const loesung = frage.loesung;
  return (
    <div className={stil.fragebuehne}>
      <div className={stil.fragezeileOben}>
        <p className={stil.kapitaelchen}>
          Frage {frage.laufend ?? frage.nummer} von {frage.anzahl}
          {frage.kategorie && ` · ${frage.kategorie}`}
          {` · ${frage.punkte} ${frage.punkte === 1 ? "Punkt" : "Punkte"}`}
        </p>
        {stand.frist && stand.phase === "offen" && (
          <Zeitring frist={stand.frist} versatz={versatz} />
        )}
      </div>

      <h2 className={stil.tafelfrage}>{frage.text}</h2>
      <JokerEinsaetze einsaetze={stand.joker_einsaetze} />

      {frage.hat_ton && (
        <audio
          controls
          src={rundenmediumAdresse(stand.code, "ton", frage.nummer)}
          className={stil.ton}
          aria-label="Ton zur Frage"
        />
      )}

      {stand.bild_sichtbar && frage.hat_bild && (
        <div className={stil.tafelbildrahmen}>
          <Stufenbild
            klein={klein("bild", rundenbildAdresse(stand.code, frage.nummer, "klein"))}
            gross={rundenbildAdresse(stand.code, frage.nummer)}
            alt="Bild zur Frage"
            className={stil.tafelbild}
          />
          {loesung?.ziele.map((ziel, index) => (
            <span
              key={index}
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
      )}

      {frage.optionen.length > 0 && (
        <ol className={stil.tafeloptionen} aria-label="Antworten">
          {frage.optionen.map((option, index) => (
            <li
              key={index}
              data-richtig={loesung ? loesung.optionen.includes(index) : undefined}
            >
              <span className={stil.optionsbuchstabe} aria-hidden="true">
                {BUCHSTABEN[index]}
              </span>
              <span className={stil.optionstext}>{option}</span>
              {loesung?.optionen.includes(index) && <Symbol name="haken" />}
              {loesung && frage.verteilung.length > 0 && (
                <Stimmen
                  name={option}
                  zahl={frage.verteilung[index] ?? 0}
                  gesamt={frage.verteilung.reduce((a, b) => a + b, 0)}
                />
              )}
            </li>
          ))}
        </ol>
      )}

      {frage.bildoptionen.length > 0 && (
        <ol className={stil.anzeigeBilder}>
          {frage.bildoptionen.map((text, index) => (
            <li
              key={index}
              data-richtig={loesung ? loesung.optionen.includes(index) : undefined}
            >
              <span className={stil.optionsbuchstabe} aria-hidden="true">
                {BUCHSTABEN[index]}
              </span>
              <Stufenbild
                klein={klein(
                  `option-${index}`,
                  rundenmediumAdresse(
                    stand.code,
                    `option-${index}`,
                    frage.nummer,
                    "klein",
                  ),
                )}
                gross={rundenmediumAdresse(stand.code, `option-${index}`, frage.nummer)}
                alt={text || `Bild ${index + 1}`}
                className={stil.optionsbild}
              />
              {loesung && frage.verteilung.length > 0 && (
                <Stimmen
                  name={text || `Bild ${index + 1}`}
                  zahl={frage.verteilung[index] ?? 0}
                  gesamt={frage.verteilung.reduce((a, b) => a + b, 0)}
                />
              )}
            </li>
          ))}
        </ol>
      )}

      {frage.links.length > 0 && !loesung && (
        <div className={stil.anzeigeZuordnen}>
          <ul className={stil.tafeloptionen} aria-label="Links">
            {frage.links.map((text, i) => (
              <li key={text}>
                <span className={stil.optionsbuchstabe} aria-hidden="true">
                  {i + 1}
                </span>
                <span className={stil.optionstext}>{text}</span>
              </li>
            ))}
          </ul>
          <ul className={stil.tafeloptionen} aria-label="Rechts">
            {frage.rechts.map((element, i) => (
              <li key={element.kennung}>
                <span className={stil.optionsbuchstabe} aria-hidden="true">
                  {BUCHSTABEN[i]}
                </span>
                <span className={stil.optionstext}>{element.text}</span>
              </li>
            ))}
          </ul>
        </div>
      )}

      {frage.elemente.length > 0 && !loesung && (
        <ul className={stil.tafeloptionen}>
          {frage.elemente.map((element) => (
            <li key={element.kennung}>
              <span className={stil.optionstext}>{element.text}</span>
            </li>
          ))}
        </ul>
      )}

      <footer className={stil.tafelfuss}>
        {stand.phase === "aufgeloest" && stand.block_ende && (
          <BlockEnde block={stand.block_ende} />
        )}
        {loesung ? (
          <p className={stil.tafelloesung}>
            <span className={stil.kapitaelchen}>Lösung</span>
            <strong>{loesung.anzeige}</strong>
          </p>
        ) : frage.typ === "buzzer" ? (
          <p className={stil.tafelbuzzer} role="status">
            {stand.buzzer
              ? `${stand.buzzer} ist dran!`
              : stand.buzzer_wertet
                ? "Gedrückt! Wer war zuerst …"
                : stand.buzzer_frei_seit
                  ? "Buzzer frei - wer weiß es?"
                  : "Gleich geht’s los - der Buzzer ist noch zu."}
          </p>
        ) : (
          <Fortschritt
            antworten={stand.anzahl_antworten}
            gesamt={stand.rangliste.length}
            gesperrt={stand.phase === "gesperrt"}
          />
        )}
      </footer>
    </div>
  );
}

/** Wie viele eine Option gewählt haben - als Linie unter der Option. */
function Stimmen({ name, zahl, gesamt }: { name: string; zahl: number; gesamt: number }) {
  return (
    <span className={stil.stimmen} aria-label={`${name}: ${zahl} Stimmen`}>
      <span className={stil.stimmenZahl} aria-hidden="true">
        {zahl}
      </span>
      <span className={stil.stimmenBalken} aria-hidden="true">
        <span style={{ width: `${gesamt ? Math.round((zahl / gesamt) * 100) : 0}%` }} />
      </span>
    </span>
  );
}

function Fortschritt({
  antworten,
  gesamt,
  gesperrt,
}: {
  antworten: number;
  gesamt: number;
  gesperrt: boolean;
}) {
  const anteil = gesamt ? Math.min(1, antworten / gesamt) : 0;
  return (
    <div className={stil.tafelfortschritt} role="status">
      <span>
        {antworten} von {gesamt} haben geantwortet
        {gesperrt ? " - Eingabe geschlossen" : ""}
      </span>
      <span className={stil.fortschrittsbalken} aria-hidden="true">
        <span style={{ width: `${Math.round(anteil * 100)}%` }} />
      </span>
    </div>
  );
}

/**
 * Die Restzeit als Ring. Die Gesamtzeit kennt die Tafel nicht - sie nimmt
 * die Restzeit beim ersten Blick auf diese Frist, und das ist beim Zeigen
 * der Frage die ganze.
 */
function Zeitring({ frist, versatz }: { frist: string; versatz: number }) {
  const [rest, setRest] = useState(() => restSekunden(frist, versatz));
  const gesamt = useRef(Math.max(1, rest));

  useEffect(() => {
    gesamt.current = Math.max(1, restSekunden(frist, versatz));
    setRest(restSekunden(frist, versatz));
    const uhr = window.setInterval(() => setRest(restSekunden(frist, versatz)), 250);
    return () => window.clearInterval(uhr);
  }, [frist, versatz]);

  const umfang = 2 * Math.PI * 26;
  const anteil = Math.max(0, Math.min(1, rest / gesamt.current));
  return (
    <div
      className={stil.zeitring}
      data-knapp={rest <= 5}
      role="timer"
      aria-label={`Noch ${rest} Sekunden`}
    >
      <svg viewBox="0 0 60 60" aria-hidden="true">
        <circle cx="30" cy="30" r="26" className={stil.zeitringSpur} />
        <circle
          cx="30"
          cy="30"
          r="26"
          className={stil.zeitringRest}
          strokeDasharray={umfang}
          strokeDashoffset={umfang * (1 - anteil)}
        />
      </svg>
      <span>{rest}</span>
    </div>
  );
}

// ================================================================ Ranglisten

/**
 * Platzwechsel gleiten, statt zu springen - so sieht der Saal, wer
 * überholt hat. FLIP: alte Lage merken, neue messen, mit dem Unterschied
 * starten und zurückgleiten. Ohne Bewegungswunsch des Systems: gar nicht.
 */
function usePlatzwechsel(schluessel: string) {
  const liste = useRef<HTMLOListElement>(null);
  const vorher = useRef(new Map<string, number>());

  useLayoutEffect(() => {
    const element = liste.current;
    if (!element) return;
    const ruhig =
      typeof window.matchMedia === "function" &&
      window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    const jetzt = new Map<string, number>();
    for (const zeile of Array.from(element.children) as HTMLElement[]) {
      const name = zeile.dataset.name ?? "";
      const oben = zeile.getBoundingClientRect().top;
      jetzt.set(name, oben);
      const alt = vorher.current.get(name);
      if (
        ruhig ||
        alt === undefined ||
        alt === oben ||
        typeof zeile.animate !== "function"
      )
        continue;
      zeile.animate(
        [{ transform: `translateY(${alt - oben}px)` }, { transform: "translateY(0)" }],
        { duration: 250, easing: "cubic-bezier(0.2, 0, 0, 1)" },
      );
    }
    vorher.current = jetzt;
  }, [schluessel]);

  return liste;
}

function Bestenliste({ plaetze }: { plaetze: Platz[] }) {
  const liste = usePlatzwechsel(plaetze.map((p) => `${p.name}:${p.punkte}`).join("|"));
  if (plaetze.length === 0) {
    return <p className={stil.nebensache}>Noch spielt niemand mit.</p>;
  }
  const spitze = Math.max(1, ...plaetze.map((p) => p.punkte));
  return (
    <ol className={stil.bestenliste} aria-label="Rangliste" ref={liste}>
      {plaetze.slice(0, 10).map((p) => (
        <li key={p.name} data-name={p.name} data-rang={p.rang <= 3 ? p.rang : undefined}>
          <span className={stil.bestenrang}>{p.rang}</span>
          <span className={stil.bestenname}>
            {p.name}
            <span className={stil.bestenbalken} aria-hidden="true">
              <span
                style={{
                  width: `${Math.round((Math.max(0, p.punkte) / spitze) * 100)}%`,
                }}
              />
            </span>
          </span>
          <span className={stil.bestenpunkte}>{p.punkte}</span>
        </li>
      ))}
    </ol>
  );
}

function TeamRangliste({ teams }: { teams: TeamPlatz[] }) {
  return (
    <ol className={stil.bestenliste} data-teams="true" aria-label="Teams">
      {teams.map((team) => (
        <li key={team.id} data-rang={team.rang === 1 ? 1 : undefined}>
          <span className={stil.bestenrang}>{team.rang}</span>
          <span className={stil.bestenname}>
            {team.name}
            <span className={stil.nebensache}> · {team.mitglieder}</span>
          </span>
          <span className={stil.bestenpunkte}>{team.punkte}</span>
        </li>
      ))}
    </ol>
  );
}

// ================================================================ Ende

/**
 * Das Ende der Runde: drei Stufen, die erste in der Mitte und am höchsten.
 * Geteilte Plätze stehen zusammen auf einer Stufe.
 */
export function Siegerehrung({ stand }: { stand: Rundenstand }) {
  const stufen = [2, 1, 3]
    .map((rang) => ({ rang, namen: stand.rangliste.filter((p) => p.rang === rang) }))
    .filter((stufe) => stufe.namen.length > 0);
  if (stufen.length === 0) {
    return (
      <div className={stil.gleich}>
        <p className={stil.kapitaelchen}>Endstand</p>
        <p className={stil.gleichText}>Diese Runde ist vorbei - ohne Mitspieler.</p>
      </div>
    );
  }
  const sieger = stand.teams[0];
  const weitere = stand.rangliste.filter((p) => p.rang > 3);
  return (
    <div className={stil.siegerehrung}>
      <h2 className={stil.kapitaelchen}>Endstand</h2>
      {sieger && sieger.punkte > 0 && (
        <p className={stil.siegerteam}>
          Bestes Team: <strong>{sieger.name}</strong> mit {sieger.punkte} Punkten
        </p>
      )}
      <ol className={stil.podest} aria-label="Siegerpodest">
        {stufen.map((stufe) => (
          <li key={stufe.rang} className={stil.stufe} data-rang={stufe.rang}>
            {stufe.rang === 1 && (
              <span className={stil.krone}>
                <Symbol name="pokal" />
              </span>
            )}
            <span className={stil.stufenname}>
              {stufe.namen.map((p) => p.name).join(" & ")}
            </span>
            <span className={stil.stufenpunkte}>{stufe.namen[0]!.punkte} Punkte</span>
            <span className={stil.stufenblock} aria-label={`Platz ${stufe.rang}`}>
              {stufe.rang}
            </span>
          </li>
        ))}
      </ol>
      {weitere.length > 0 && (
        <div className={stil.weitere}>
          <Bestenliste plaetze={weitere} />
        </div>
      )}
    </div>
  );
}
