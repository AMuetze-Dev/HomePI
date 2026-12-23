import { useEffect, useState } from "react";
import { Link } from "react-router-dom";

import { Abschnitt, Eingabe, Hinweis, Knopf, Schalter } from "../../ui";
import type { Aufnahme, Einstellungen, Spiel, Symbol } from "./api";
import { Auswahl, Hoerprobe, Regler } from "./bausteine";
import stil from "./KinderzimmerSeite.module.css";
import { einstellungenGleich } from "./texte";

interface Props {
  /** Was auf dem Pi steht - der Vergleichspunkt für „nicht gespeichert". */
  gespeichert: Einstellungen;
  /** Was im Formular steht: der Entwurf, oder `gespeichert`, wenn keiner da ist. */
  werte: Einstellungen;
  spiele: readonly Spiel[];
  aufnahmen: readonly Aufnahme[];
  symbole: readonly Symbol[];
  darfAendern: boolean;
  beiAenderung: (werte: Einstellungen) => void;
  beiVerwerfen: () => void;
  onSpeichern: (werte: Einstellungen) => Promise<boolean>;
  /** Symbole zufällig neu verteilen. Wird sofort gespeichert. */
  onMischen: () => Promise<boolean>;
}

const OHNE = "";
/** Läuft in jedem Spiel mit; am Pult und als Startspiel steht es nicht zur Wahl. */
const RITUALE = "rituale";

/** Eine Farbe, die auf dem Gerät gut leuchtet und nicht blendet. */
const FARBVORSCHLAEGE = [
  "#FFB000",
  "#2F80ED",
  "#27AE60",
  "#EB5757",
  "#9B51E0",
  "#F2994A",
];

/**
 * Was das Gerät beim nächsten Abgleich übernimmt.
 *
 * Die Grenzen stehen oben, weil sie die wichtigsten sind: Lautstärke und
 * Helligkeit sind Obergrenzen, über die das Gerät nie hinausgeht - auch
 * nicht, wenn jemand am Gerät selbst dreht.
 *
 * **Die Fläche hält ihre Werte nicht selbst.** Sie bekommt sie von der
 * Modulseite und meldet jede Änderung dorthin zurück. Der Grund ist ein
 * stiller Datenverlust: Diese Fläche wird bei jedem Bereichswechsel
 * abgehängt, und wer bei „Knopf 1" nachhören wollte, welcher Klang „Ton 2"
 * ist, kam zurück und fand drei Regler, acht Schalter und vier Farben auf
 * Anfang - ohne jede Meldung. Jetzt überlebt der Entwurf den Wechsel, und
 * der Riegel am Fuß sagt, dass er noch nicht beim Gerät ist.
 */
export function EinstellungenTafel({
  gespeichert,
  werte,
  spiele,
  aufnahmen,
  symbole,
  darfAendern,
  beiAenderung,
  beiVerwerfen,
  onSpeichern,
  onMischen,
}: Props) {
  const [laeuft, setLaeuft] = useState(false);
  const [bestaetigt, setBestaetigt] = useState(false);
  const [gemischt, setGemischt] = useState(false);
  const symbolVon = new Map(symbole.map((s) => [s.id, s]));

  const geaendert = !einstellungenGleich(werte, gespeichert);

  const bereit = spiele.filter((s) => s.bereit);
  const titel = new Map(spiele.map((s) => [s.id, s.titel]));

  // Das Neuladen der Seite ist der einzige Weg, auf dem ein Entwurf doch
  // noch verloren geht - dagegen hilft nur der Browser selbst.
  useEffect(() => {
    if (!geaendert) return;
    const warne = (ereignis: BeforeUnloadEvent) => ereignis.preventDefault();
    window.addEventListener("beforeunload", warne);
    return () => window.removeEventListener("beforeunload", warne);
  }, [geaendert]);

  function setze<F extends keyof Einstellungen>(feld: F, wert: Einstellungen[F]) {
    setBestaetigt(false);
    setGemischt(false);
    beiAenderung({ ...werte, [feld]: wert });
  }

  function schalte(spielId: string, an: boolean) {
    const aktiv = an
      ? [...werte.spiele_aktiv, spielId]
      : werte.spiele_aktiv.filter((id) => id !== spielId);
    // Das Startspiel muss eingeschaltet sein. Wird es ausgeschaltet, rückt
    // das erste übrige nach, statt das Speichern scheitern zu lassen.
    // Rituale laufen in jedem Spiel mit - mit ihnen startet die Box nie.
    const startspiel = aktiv.includes(werte.startspiel)
      ? werte.startspiel
      : (aktiv.find((id) => id !== RITUALE) ?? werte.startspiel);
    setBestaetigt(false);
    beiAenderung({ ...werte, spiele_aktiv: aktiv, startspiel });
  }

  function aendereKnopf(
    nummer: number,
    aenderung: Partial<Einstellungen["knoepfe"][number]>,
  ) {
    setze(
      "knoepfe",
      werte.knoepfe.map((k) => (k.nummer === nummer ? { ...k, ...aenderung } : k)),
    );
  }

  function knopfDazu() {
    const belegt = new Set(werte.knoepfe.map((k) => k.nummer));
    const nummer = [1, 2, 3, 4, 5, 6, 7, 8].find((n) => !belegt.has(n));
    if (nummer === undefined) return;
    const farbe =
      FARBVORSCHLAEGE[werte.knoepfe.length % FARBVORSCHLAEGE.length] ?? "#FFB000";
    setze("knoepfe", [
      ...werte.knoepfe,
      { nummer, farbe, klang: null, stimme: null, symbol: null },
    ]);
  }

  async function mischen() {
    if (laeuft) return;
    setLaeuft(true);
    setBestaetigt(false);
    const geklappt = await onMischen();
    setLaeuft(false);
    setGemischt(geklappt);
  }

  async function absenden(ereignis: React.FormEvent) {
    ereignis.preventDefault();
    if (laeuft) return;
    setLaeuft(true);
    const geklappt = await onSpeichern(werte);
    setLaeuft(false);
    setBestaetigt(geklappt);
  }

  const klaenge: (readonly [string, string])[] = [
    [OHNE, "Kein Klang, nur Licht"],
    ...aufnahmen.map((a) => [a.id, a.titel] as const),
  ];
  const stimmen: (readonly [string, string])[] = [
    [OHNE, "Keine Stimme, nur Licht"],
    ...aufnahmen.map((a) => [a.id, a.titel] as const),
  ];
  // Ein Plättchen gibt es einmal: Was schon auf einem anderen Knopf klebt,
  // steht in der Liste nicht zur Wahl.
  const symbolwahl = (nummer: number): (readonly [string, string])[] => {
    const anderswo = new Set(
      werte.knoepfe.filter((k) => k.nummer !== nummer).map((k) => k.symbol),
    );
    return [
      [OHNE, "kein Symbol"],
      ...symbole.filter((s) => !anderswo.has(s.id)).map((s) => [s.id, s.name] as const),
    ];
  };
  const hatSymbole = werte.knoepfe.some((k) => k.symbol !== null);
  const lobe: (readonly [string, string])[] = [
    [OHNE, "Kein Lob, nur Licht"],
    ...aufnahmen.map((a) => [a.id, a.titel] as const),
  ];

  // Das letzte eingeschaltete Spiel bleibt an: Ohne Spiel hat das Gerät
  // nichts zu tun, und das Backend lehnte das Speichern ohnehin ab - nur
  // eben erst nach dem Klick auf „speichern", zwei Abschnitte weiter unten.
  const letztesSpiel = werte.spiele_aktiv.length === 1;

  return (
    <form onSubmit={(e) => void absenden(e)} className={stil.formular}>
      {!darfAendern && (
        <Hinweis>
          Ansehen geht, ändern darf nur, wer hier mindestens „nutzer“ ist.
        </Hinweis>
      )}

      <Abschnitt titel="Grenzen" regel>
        <div className={stil.formular}>
          <Regler
            beschriftung="Höchste Lautstärke"
            wert={werte.lautstaerke_max}
            min={5}
            max={100}
            einheit="%"
            hinweis="Kinderohren sind nah dran. Das Gerät wird nie lauter, auch nicht über seine eigenen Knöpfe. Fangt niedrig an."
            beiWechsel={(w) => setze("lautstaerke_max", w)}
            disabled={!darfAendern}
          />
          <Regler
            beschriftung="Höchste Helligkeit"
            wert={werte.helligkeit_max}
            min={5}
            max={100}
            einheit="%"
            hinweis="Das Licht blendet sanft über und blinkt nie."
            beiWechsel={(w) => setze("helligkeit_max", w)}
            disabled={!darfAendern}
          />
          <Regler
            beschriftung="Still nach"
            wert={werte.ruhe_nach_min}
            min={1}
            max={60}
            einheit="Min."
            hinweis="So lange ohne Knopfdruck oder Figur, dann wird das Gerät still. Es ruft nie von sich aus zum Spielen."
            beiWechsel={(w) => setze("ruhe_nach_min", w)}
            disabled={!darfAendern}
          />
        </div>
      </Abschnitt>

      <Abschnitt titel="Spiele am Gerät" regel>
        <div className={stil.formular}>
          <p className={stil.nebensache}>
            Was eingeschaltet ist, könnt ihr am Display auswählen. „Rituale“ steht dort
            nicht: Zahnbürste und Gute-Nacht-Figur spielen in jedem Spiel.
          </p>
          <Link to="/modul/kinderzimmer/spiele" className={stil.weiter}>
            Was jedes Spiel fördert, und die geplanten
            <span aria-hidden="true"> →</span>
          </Link>
          {bereit.map((spiel) => {
            const an = werte.spiele_aktiv.includes(spiel.id);
            return (
              // Der Schalter nennt sich nur dem Screenreader - fürs Auge steht
              // der Name daneben.
              <div key={spiel.id} className={stil.schalterzeile}>
                <span aria-hidden="true">{spiel.titel}</span>
                <Schalter
                  beschriftung={spiel.titel}
                  an={an}
                  disabled={!darfAendern || (an && letztesSpiel)}
                  beiWechsel={(nun) => schalte(spiel.id, nun)}
                />
              </div>
            );
          })}
          {letztesSpiel && (
            <p className={stil.nebensache}>
              Mindestens ein Spiel bleibt eingeschaltet – ohne eines hat das Gerät nichts
              zu tun.
            </p>
          )}
          <Auswahl
            beschriftung="Startet mit"
            wert={werte.startspiel}
            optionen={werte.spiele_aktiv
              .filter((id) => id !== RITUALE)
              .map((id) => [id, titel.get(id) ?? id] as const)}
            beiWahl={(w) => setze("startspiel", w)}
            disabled={!darfAendern}
          />
          {werte.spiele_aktiv.includes("finden") && (
            <div className={stil.klangwahl}>
              <Auswahl
                beschriftung="Lob bei „Hör und finde“"
                wert={werte.lob ?? OHNE}
                optionen={lobe}
                beiWahl={(w) => setze("lob", w === OHNE ? null : w)}
                disabled={!darfAendern}
              />
              <Hoerprobe aufnahme={werte.lob ?? null} was="Lob bei „Hör und finde“" />
            </div>
          )}
        </div>
      </Abschnitt>

      <Abschnitt titel="Knöpfe" beiwort="je Spiel belegt" regel>
        <div className={stil.formular}>
          <p className={stil.nebensache}>
            Jeder Knopf hat immer dieselbe Farbe und denselben Klang. Fangt mit einem an.
            Klebt ein Symbol auf dem Knopf, macht er das Geräusch des Symbols. Bei
            „Vertraute Stimmen“ sagt jeder Knopf, was ihr ihm als Stimme gebt. Am
            Elternpult lässt sich beides ebenso umstellen.
          </p>
          <ul className={stil.knoepfe} aria-label="Knöpfe">
            {werte.knoepfe.map((knopf) => (
              <li key={knopf.nummer} className={stil.knopfzeile}>
                <span className={stil.knopfname}>Knopf {knopf.nummer}</span>
                <label className={stil.farbfeld}>
                  Farbe
                  <Eingabe
                    type="color"
                    breite="inhalt"
                    value={knopf.farbe.toLowerCase()}
                    disabled={!darfAendern}
                    onChange={(e) =>
                      aendereKnopf(knopf.nummer, { farbe: e.target.value.toUpperCase() })
                    }
                  />
                </label>
                <div className={stil.knopfbelegung}>
                  <Auswahl
                    beschriftung={`Symbol auf Knopf ${knopf.nummer}`}
                    wert={knopf.symbol ?? OHNE}
                    optionen={symbolwahl(knopf.nummer)}
                    beiWahl={(w) =>
                      aendereKnopf(knopf.nummer, { symbol: w === OHNE ? null : w })
                    }
                    disabled={!darfAendern}
                  />
                  <div className={stil.klangwahl}>
                    {knopf.symbol !== null ? (
                      // Das Symbol bestimmt den Klang. Der eigene bleibt
                      // gespeichert und gilt wieder, sobald das Plättchen
                      // abgenommen wird.
                      <>
                        <span className={stil.nebensache}>
                          Geräusch von „{symbolVon.get(knopf.symbol)?.name ?? "?"}“
                        </span>
                        <Hoerprobe
                          aufnahme={symbolVon.get(knopf.symbol)?.klang ?? null}
                          was={`Klang für Knopf ${knopf.nummer}`}
                        />
                      </>
                    ) : (
                      <>
                        <Auswahl
                          beschriftung={`Klang für Knopf ${knopf.nummer}`}
                          wert={knopf.klang ?? OHNE}
                          optionen={klaenge}
                          beiWahl={(w) =>
                            aendereKnopf(knopf.nummer, { klang: w === OHNE ? null : w })
                          }
                          disabled={!darfAendern}
                        />
                        <Hoerprobe
                          aufnahme={knopf.klang}
                          was={`Klang für Knopf ${knopf.nummer}`}
                        />
                      </>
                    )}
                  </div>
                  <div className={stil.klangwahl}>
                    <Auswahl
                      beschriftung={`Stimme für Knopf ${knopf.nummer} bei „Vertraute Stimmen“`}
                      wert={knopf.stimme ?? OHNE}
                      optionen={stimmen}
                      beiWahl={(w) =>
                        aendereKnopf(knopf.nummer, { stimme: w === OHNE ? null : w })
                      }
                      disabled={!darfAendern}
                    />
                    <Hoerprobe
                      aufnahme={knopf.stimme}
                      was={`Stimme für Knopf ${knopf.nummer}`}
                    />
                  </div>
                </div>
                {darfAendern && werte.knoepfe.length > 1 && (
                  <Knopf
                    groesse="sm"
                    auspraegung="leise"
                    aria-label={`Knopf ${knopf.nummer} entfernen`}
                    onClick={() =>
                      setze(
                        "knoepfe",
                        werte.knoepfe.filter((k) => k.nummer !== knopf.nummer),
                      )
                    }
                  >
                    Entfernen
                  </Knopf>
                )}
              </li>
            ))}
          </ul>
          {darfAendern && werte.knoepfe.length < 8 && (
            <div>
              <Knopf groesse="sm" onClick={knopfDazu}>
                Knopf hinzufügen
              </Knopf>
            </div>
          )}
          {darfAendern && hatSymbole && (
            <div className={stil.mischen}>
              <p className={stil.nebensache}>
                Später schwieriger: Mischen verteilt die Symbole zufällig neu, und jedes
                landet auf einem anderen Knopf. So lernt sie das Bild statt der Stelle.
              </p>
              <div className={stil.handlungen}>
                <Knopf
                  groesse="sm"
                  onClick={() => void mischen()}
                  disabled={laeuft || geaendert}
                >
                  Symbole neu mischen
                </Knopf>
                {geaendert && (
                  <span className={stil.nebensache}>
                    Erst speichern oder verwerfen, dann mischen.
                  </span>
                )}
              </div>
              {gemischt && (
                <Hinweis ton="warnung">
                  Neu gemischt und gespeichert. Steckt die Plättchen jetzt so um, wie es
                  oben steht – bis dahin macht ein Knopf das Geräusch eines anderen
                  Bildes.
                </Hinweis>
              )}
            </div>
          )}
        </div>
      </Abschnitt>

      {darfAendern && (
        <div
          className={
            geaendert ? `${stil.formularfuss} ${stil.riegel}` : stil.formularfuss
          }
        >
          {geaendert ? (
            <>
              <span className={stil.nebensache} role="status">
                Nicht gespeichert – das Gerät kennt diese Werte noch nicht.
              </span>
              <Knopf auspraegung="leise" onClick={beiVerwerfen}>
                Verwerfen
              </Knopf>
            </>
          ) : (
            bestaetigt && (
              <span className={stil.nebensache} role="status">
                Gespeichert. Das Gerät übernimmt es, sobald gerade niemand spielt.
              </span>
            )
          )}
          <Knopf type="submit" auspraegung="primaer" disabled={laeuft}>
            {laeuft ? "Wird gespeichert …" : "Einstellungen speichern"}
          </Knopf>
        </div>
      )}
    </form>
  );
}
