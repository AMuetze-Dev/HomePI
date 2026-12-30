import { useState } from "react";
import { Navigate, useSearchParams } from "react-router-dom";

import { meldung } from "../../api/client";
import { QrKarte } from "../../seiten/QrKarte";
import {
  Abschnitt,
  Feld,
  Hinweis,
  Knopf,
  Knopfzeile,
  KnopfWeg,
  Ladefehler,
  Leerzustand,
  Platzhalter,
  Spielknopf,
  Tafel,
  useBestaetigung,
} from "../../ui";
import { useBasisAdresse } from "../gemeinsam/adresse";
import { useWachhalten } from "../gemeinsam/wachhalten";
import {
  gibAuf,
  setzeDich,
  verlasseTisch,
  waehleSpiel,
  ziehe,
  type Stufe,
  type Tischstand,
} from "./api";
import { SpielerAnsicht, TafelAnsicht } from "./katalog";
import {
  abendSatz,
  hinderungsgrund,
  istTagesspiel,
  paarDa,
  spieltMit,
  tischVoll,
  zufallsSpiel,
} from "./plaetze";
import stil from "./Spiele.module.css";
import { spielTitel, useSpiele } from "./spielinfo";
import { Anleitung } from "./Anleitung";
import { Spielesammlung } from "./Spielesammlung";
import { gemerkteStufe, stufenName, useStufenwahl } from "./Stufenwahl";
import { ErgebnisBanner, Sitze } from "./Teile";
import { NAMENSLAENGE, useSpielername } from "./useSpielername";
import { bilanzSatz, namenVon, tischAdresse, useTisch } from "./useTisch";

export function Laden() {
  return (
    <div role="status" aria-label="Wird geladen" className={stil.laden}>
      <Platzhalter breite="40%" hoehe="2rem" />
      <Platzhalter hoehe="16rem" />
    </div>
  );
}

/** Ohne Platz: hinsetzen, oder einen verwaisten Platz übernehmen. */
function PlatzNehmen({
  stand,
  uebernehmen,
}: {
  stand: Tischstand;
  uebernehmen: (s: Tischstand) => void;
}) {
  const [name, setName] = useSpielername();
  const [fehler, setFehler] = useState("");
  const [arbeitet, setArbeitet] = useState(false);
  const voll = tischVoll(stand);

  async function los(sitz: number | null) {
    setFehler("");
    setArbeitet(true);
    try {
      uebernehmen(await setzeDich(stand.code, name, sitz));
    } catch (f) {
      setFehler(meldung(f));
    } finally {
      setArbeitet(false);
    }
  }

  return (
    <Tafel titel="Platz nehmen" beiwort={`Tisch ${stand.code}`}>
      {voll ? (
        <>
          <Leerzustand titel="Der Tisch ist voll">
            An diesem Tisch sitzen schon vier. Ist ein Handy leer oder neu geladen, kannst
            du seinen Platz übernehmen, sobald es zwei Minuten weg war.
          </Leerzustand>
          <Knopfzeile>
            {stand.sitze
              .flatMap((s) => (s.name === null ? [] : [s]))
              .map((s) => (
                <Knopf
                  key={s.nummer}
                  disabled={arbeitet}
                  onClick={() => void los(s.nummer)}
                >
                  Als {s.name} weiterspielen
                </Knopf>
              ))}
          </Knopfzeile>
        </>
      ) : (
        <form
          className={stil.formular}
          aria-label="Platz nehmen"
          onSubmit={(e) => {
            e.preventDefault();
            void los(null);
          }}
        >
          <Feld
            beschriftung="Dein Name"
            value={name}
            onChange={(e) => setName(e.target.value)}
            maxLength={NAMENSLAENGE}
            required
          />
          <Knopfzeile>
            <Knopf
              type="submit"
              auspraegung="primaer"
              arbeitet={arbeitet}
              arbeitsText="Einen Moment …"
            >
              Platz nehmen
            </Knopf>
          </Knopfzeile>
        </form>
      )}
      {fehler && (
        <Hinweis ton="fehler" dringend>
          {fehler}
        </Hinweis>
      )}
    </Tafel>
  );
}

/**
 * Das Handy eines Spielers: der eigene Platz, das laufende Spiel aus
 * eigener Sicht, dazwischen die Auswahl des nächsten.
 */
export function TischSeite() {
  const [suche] = useSearchParams();
  const code = suche.get("code");
  const { abruf, uebernehmen, neuLaden, getrennt } = useTisch(code);
  const spiele = useSpiele();
  const basis = useBasisAdresse();
  const [fehler, setFehler] = useState("");
  const [arbeitet, setArbeitet] = useState(false);
  const [bestaetige, dialog] = useBestaetigung();
  const [frageStufe, stufenDialog] = useStufenwahl();
  const laeuft =
    abruf.phase === "fertig" && abruf.stand.partie !== null && !abruf.stand.ergebnis;
  useWachhalten(laeuft);

  if (!code) return <Navigate to="/modul/spiele/start" replace />;
  if (abruf.phase === "laedt") return <Laden />;
  if (abruf.phase === "fehler") {
    return abruf.unbekannt ? (
      <Tafel titel="Tisch unbekannt">
        <Leerzustand
          titel="Diesen Tisch gibt es nicht (mehr)"
          aktion={<KnopfWeg to="/modul/spiele/start">Neuen Tisch aufmachen</KnopfWeg>}
        >
          Tische ohne Bewegung werden nach drei Tagen abgeräumt. Die Bilanz bleibt.
        </Leerzustand>
      </Tafel>
    ) : (
      <Ladefehler meldung={abruf.nachricht} onErneut={() => void neuLaden()} />
    );
  }

  const stand = abruf.stand;
  if (stand.mein_sitz === null)
    return <PlatzNehmen stand={stand} uebernehmen={uebernehmen} />;

  async function los(arbeit: () => Promise<Tischstand>) {
    setFehler("");
    setArbeitet(true);
    try {
      uebernehmen(await arbeit());
    } catch (f) {
      setFehler(meldung(f));
    } finally {
      setArbeitet(false);
    }
  }

  const mit = spieltMit(stand);
  const paar = paarDa(stand);
  // Ein Spiel des Tages hält nichts fest: Der eigene Teil ist aufgehoben,
  // verglichen wird abends am gemeinsamen Tisch.
  const tagesspiel = istTagesspiel(spiele?.find((s) => s.kennung === stand.spiel));

  async function aufgeben() {
    const frage =
      stand.modus === "einzel"
        ? {
            titel: "Spiel beenden?",
            text: "Die Partie endet als nicht geschafft.",
            ja: "Beenden",
            nein: "Weiterspielen",
          }
        : stand.gemeinsam
          ? {
              titel: "Lösung aufdecken?",
              text: "Die Runde endet, und ihr seht beide die Lösung.",
              ja: "Aufdecken",
              nein: "Weiterknobeln",
            }
          : {
              titel: "Partie aufgeben?",
              text:
                stand.modus === "teams"
                  ? "Das andere Team gewinnt diese Partie."
                  : "Der andere gewinnt diese Partie.",
              ja: "Aufgeben",
              nein: "Weiterspielen",
              gefaehrlich: true,
            };
    if (await bestaetige(frage)) await los(() => gibAuf(stand.code));
  }

  async function verlassen() {
    const kostet = laeuft && mit && !tagesspiel;
    const ja = await bestaetige({
      titel: "Tisch verlassen?",
      text: kostet
        ? "Die laufende Partie gilt dann als aufgegeben."
        : "Dein Platz wird frei.",
      ja: "Verlassen",
      gefaehrlich: kostet,
    });
    if (ja) await los(() => verlasseTisch(stand.code));
  }

  function zufall(modus: Parameters<typeof hinderungsgrund>[0]) {
    const spiel = spiele ? zufallsSpiel(spiele, stand, modus) : null;
    if (spiel) starte(spiel.kennung, gemerkteStufe(spiel.kennung));
  }

  /** Ohne Stufe entscheidet der Server: mittel, wo es Stufen gibt. */
  function starte(kennung: string, stufe?: Stufe | null) {
    void los(() =>
      stufe ? waehleSpiel(stand.code, kennung, stufe) : waehleSpiel(stand.code, kennung),
    );
  }

  async function waehle(kennung: string) {
    const stufe = await frageStufe(spiele?.find((s) => s.kennung === kennung));
    if (stufe !== null) starte(kennung, stufe);
  }

  const namen = namenVon(stand);
  const titel = stand.partie ? spielTitel(spiele, stand.spiel) : "Spieltisch";
  const abend = abendSatz(stand);
  const revanche =
    !tagesspiel &&
    stand.partie !== null &&
    stand.modus !== null &&
    hinderungsgrund(stand.modus, stand) === null;
  const spielerNamen = stand.spieler.map((s) => namen[s - 1]).join(" und ");

  return (
    <Tafel
      titel={titel}
      beiwort={bilanzSatz(stand) ?? `Tisch ${stand.code}`}
      aktionen={
        stand.partie && (
          <Anleitung spiel={spiele?.find((s) => s.kennung === stand.spiel)} />
        )
      }
    >
      {/* Drei Teile: am Handy untereinander wie immer, am Rechner das
          Spiel groß links und Spieler, Einladung, Fernseher rechts daneben. */}
      <div className={stil.tisch}>
        <div className={stil.tischKopf}>
          <Sitze stand={stand} />
          {abend && <p className={stil.leise}>{abend}</p>}
          {stand.partie && stand.stufe && (
            <p className={stil.leise}>
              Schwierigkeit: {stufenName(stand.stufe).toLowerCase()}
            </p>
          )}
          {getrennt && (
            <Hinweis ton="warnung">
              Keine Verbindung - der Stand kommt, sobald das Netz wieder da ist.
            </Hinweis>
          )}

          {!paar && !laeuft && (
            <Abschnitt titel="Mitspieler einladen" id="spiele-einladen">
              <p className={stil.status}>
                Warte auf deinen Mitspieler … oder spiel solange allein.
              </p>
              <p className={stil.leise}>
                Code <strong className={stil.code}>{stand.code}</strong> - oder QR-Code
                scannen.
              </p>
              <div className={stil.qr}>
                <QrKarte url={basis === null ? null : tischAdresse(basis, stand.code)} />
              </div>
            </Abschnitt>
          )}
        </div>

        <div className={stil.tischHaupt}>
          {(stand.partie || fehler) && (
            <div className={stil.buehne}>
              <ErgebnisBanner stand={stand} />

              {stand.partie && !mit && (
                <>
                  {laeuft && (
                    <Hinweis ton="neutral">
                      Du schaust zu - diese Partie spielen {spielerNamen}. Danach könnt
                      ihr zusammen etwas wählen.
                    </Hinweis>
                  )}
                  <TafelAnsicht sicht={stand.partie} namen={namen} />
                </>
              )}
              {stand.partie && mit && (
                <SpielerAnsicht
                  sicht={stand.partie}
                  sitz={stand.mein_sitz}
                  namen={namen}
                  ziehe={async (zug) => uebernehmen(await ziehe(stand.code, zug))}
                />
              )}

              {fehler && (
                <Hinweis ton="fehler" dringend>
                  {fehler}
                </Hinweis>
              )}

              {laeuft && mit && tagesspiel && !paar && (
                <Hinweis
                  ton="neutral"
                  aktion={
                    <KnopfWeg to="/modul/spiele/heute" groesse="sm">
                      Rangliste des Tages
                    </KnopfWeg>
                  }
                >
                  Dein Ergebnis ist aufgehoben. Wie die anderen abgeschnitten haben, steht
                  in der Rangliste des Tages - egal, an welchem Tisch sie gespielt haben.
                </Hinweis>
              )}

              {laeuft && mit && !tagesspiel && (
                <Knopfzeile>
                  <Knopf auspraegung="leise" groesse="sm" onClick={() => void aufgeben()}>
                    {stand.modus === "einzel"
                      ? "Spiel beenden"
                      : stand.gemeinsam
                        ? "Lösung aufdecken"
                        : "Aufgeben"}
                  </Knopf>
                </Knopfzeile>
              )}
            </div>
          )}

          {(!laeuft || (tagesspiel && mit)) && (
            <Abschnitt
              titel={
                laeuft
                  ? "Anderes Spiel"
                  : stand.partie
                    ? "Nächste Partie"
                    : "Was spielen wir?"
              }
              id="spiele-wahl"
            >
              {revanche && stand.spiel && (
                <Knopfzeile>
                  <Spielknopf
                    groesse="md"
                    disabled={arbeitet}
                    onClick={() => starte(stand.spiel ?? "", stand.stufe)}
                  >
                    Revanche
                  </Spielknopf>
                </Knopfzeile>
              )}
              {spiele && (
                <Spielesammlung
                  spiele={spiele}
                  gesperrt={arbeitet}
                  vorschlag={paar ? "duell" : "einzel"}
                  grund={(s) => hinderungsgrund(s.modus, stand, s.tagesgebunden)}
                  onWahl={(k) => void waehle(k)}
                  onZufall={zufall}
                />
              )}
            </Abschnitt>
          )}
        </div>

        <div className={stil.tischFuss}>
          <Abschnitt titel="Fernseher" id="spiele-fernseher">
            <p className={stil.leise}>
              Auf dem Fernseher Spiele → Tafel öffnen und den Code{" "}
              <strong>{stand.code}</strong> eingeben - dort steht das ganze Spielfeld für
              alle.
            </p>
            {paar && !tischVoll(stand) && (
              <p className={stil.leise}>
                Für 2 gegen 2 setzen sich zwei weitere mit demselben Code dazu.
              </p>
            )}
            <Knopfzeile>
              <KnopfWeg to={`/modul/spiele/tafel?code=${stand.code}`} groesse="sm">
                Tafel hier öffnen
              </KnopfWeg>
              <Knopf auspraegung="leise" groesse="sm" onClick={() => void verlassen()}>
                Tisch verlassen
              </Knopf>
            </Knopfzeile>
          </Abschnitt>
        </div>
      </div>
      {dialog}
      {stufenDialog}
    </Tafel>
  );
}
