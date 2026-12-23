import { useEffect, useRef, useState, type FormEvent } from "react";
import { Link, useSearchParams } from "react-router-dom";

import { meldung } from "../../api/client";
import {
  Etikett,
  Feld,
  Hinweis,
  Kaestchen,
  Karte,
  Knopf,
  Leerzustand,
  Platzhalter,
  Spielknopf,
  Tafel,
} from "../../ui";
import { codeAusEingabe, codeGrund, useRundenstand } from "./abruf";
import {
  antworte,
  buzzere,
  rundenbildAdresse,
  trittBei,
  type Rundenstand,
  rundenmediumAdresse,
  wechsleTeam,
  type TeamPlatz,
} from "./api";
import { Countdown } from "./Countdown";
import { Eingabe } from "./Eingabe";
import {
  alsEingabe,
  entwurfAus,
  leererEntwurf,
  vollstaendig,
  type Entwurf,
} from "./entwurf";
import { Bilanz, Reaktionsleiste } from "./AbschlussTeile";
import { Rangliste } from "./Rangliste";
import { JokerHinweise, JokerKnopf } from "./JokerTeile";
import { Verbindung } from "./Verbindung";
import { useEntsperrt, useVorrat, useVorratKontext, VorratKontext } from "./vorrat";
import stil from "./Quiz.module.css";

/**
 * Die Fläche für Mitspieler - ohne Konto.
 *
 * Drei Schritte, jeder mit eigener Adresse über `?code=`: Code eintippen,
 * Namen wählen, spielen. Wer die Seite neu lädt, landet wieder im Spiel: der
 * Code steht in der Adresse, das Token im Cookie.
 */
export function SpielerTafel() {
  const [suche, setSuche] = useSearchParams();
  const code = suche.get("code") ? codeAusEingabe(suche.get("code") ?? "") : null;

  if (code === null) {
    return (
      <Tafel titel="Mitspielen">
        <CodeFormular weiter={(neu) => setSuche({ code: neu })} />
      </Tafel>
    );
  }
  return <Runde code={code} zurueck={() => setSuche({})} />;
}

function CodeFormular({ weiter }: { weiter: (code: string) => void }) {
  const [eingabe, setEingabe] = useState("");
  const code = codeAusEingabe(eingabe);

  function absenden(ereignis: FormEvent) {
    ereignis.preventDefault();
    if (code.length === 6) weiter(code);
  }

  return (
    <Karte>
      <form className={stil.formular} onSubmit={absenden}>
        <p>
          Die Spielleitung zeigt einen Code aus sechs Zeichen - am Beamer oder als
          QR-Code. Ein Konto brauchst du nicht.
        </p>
        <Feld
          beschriftung="Rundencode"
          value={eingabe}
          onChange={(e) => setEingabe(e.target.value)}
          autoComplete="off"
          autoCapitalize="characters"
          maxLength={9}
          className={stil.codefeld}
        />
        <Knopf
          type="submit"
          auspraegung="primaer"
          disabled={code.length !== 6}
          grund={codeGrund(code)}
        >
          Weiter
        </Knopf>
        <p className={stil.nebensache}>
          Du willst selbst ein Quiz leiten?{" "}
          <Link to="/modul/quiz/leiten">Runde starten</Link>
        </p>
      </form>
    </Karte>
  );
}

function Runde({ code, zurueck }: { code: string; zurueck: () => void }) {
  const { abruf, uebernehmen, getrennt } = useRundenstand(code);
  // Die Bilder der Runde schon vorab holen - verschlüsselt, mit der Frage
  // kommt der Schlüssel. Pausiert, solange eine Frage offen ist.
  const vorrat = useVorrat(
    code,
    abruf.phase === "fertig" && abruf.stand.phase === "offen",
  );

  if (abruf.phase === "laedt") {
    return (
      <Tafel titel="Mitspielen">
        <div className={stil.laden} role="status" aria-label="Runde wird geladen">
          <Platzhalter breite="60%" hoehe="1.5rem" />
          <Platzhalter hoehe="10rem" />
        </div>
      </Tafel>
    );
  }

  if (abruf.phase === "fehler") {
    return (
      <Tafel titel="Mitspielen">
        <Hinweis ton="fehler" dringend>
          {abruf.nachricht}
        </Hinweis>
        <div>
          <Knopf auspraegung="sekundaer" onClick={zurueck}>
            Anderen Code eingeben
          </Knopf>
        </div>
      </Tafel>
    );
  }

  const { stand, versatz } = abruf;
  if (stand.ich === null) {
    return (
      <Tafel titel={stand.titel} beiwort={`Runde ${stand.code}`}>
        {stand.status === "beendet" ? (
          <>
            <Leerzustand titel="Diese Runde ist vorbei">
              Hier tritt niemand mehr bei. Der Endstand steht darunter.
            </Leerzustand>
            <Rangliste plaetze={stand.rangliste} />
          </>
        ) : (
          <NamensFormular
            code={code}
            teams={stand.teams}
            offen={stand.beitritt_offen}
            uebernehmen={uebernehmen}
          />
        )}
      </Tafel>
    );
  }

  return (
    <Tafel
      titel={stand.titel}
      beiwort={
        <>
          {stand.ich.name}
          {stand.ich.team ? ` (${stand.ich.team})` : ""} · {stand.ich.punkte}{" "}
          {stand.ich.punkte === 1 ? "Punkt" : "Punkte"} · Platz {stand.ich.rang}
        </>
      }
    >
      <VorratKontext.Provider value={vorrat}>
        <Spiel stand={stand} versatz={versatz} uebernehmen={uebernehmen} />
      </VorratKontext.Provider>
      <Verbindung getrennt={getrennt} />
    </Tafel>
  );
}

function NamensFormular({
  code,
  teams,
  offen,
  uebernehmen,
}: {
  code: string;
  teams: TeamPlatz[];
  offen: boolean;
  uebernehmen: (stand: Rundenstand) => void;
}) {
  const [name, setName] = useState("");
  const [team, setTeam] = useState("");
  // Ist der Beitritt zu, bleibt nur der Weg zurueck - also gleich dorthin.
  const [wiederkehr, setWiederkehr] = useState(!offen);
  const [wiederkehrcode, setWiederkehrcode] = useState("");
  const [fehler, setFehler] = useState("");
  const [sendet, setSendet] = useState(false);

  async function absenden(ereignis: FormEvent) {
    ereignis.preventDefault();
    setFehler("");
    setSendet(true);
    try {
      uebernehmen(
        await trittBei(
          code,
          name,
          wiederkehr ? wiederkehrcode : undefined,
          wiederkehr ? undefined : team || undefined,
        ),
      );
    } catch (grund) {
      // Die Eingabe bleibt stehen - wer "Anna" tippt und hört, dass es Anna
      // schon gibt, ändert einen Buchstaben und tippt nicht alles neu.
      setFehler(meldung(grund));
    } finally {
      setSendet(false);
    }
  }

  return (
    <Karte>
      <form className={stil.formular} onSubmit={(e) => void absenden(e)}>
        {offen ? (
          <p>
            Wähle deinen Namen für diese Runde. Er gehört dann dir: Nur dieses Gerät kann
            unter ihm antworten.
          </p>
        ) : (
          <Hinweis>
            Die Spielleitung hat den Beitritt geschlossen. Wer schon dabei war, kommt mit
            seinem Wiederkehrcode zurück.
          </Hinweis>
        )}
        <Feld
          beschriftung="Dein Name"
          value={name}
          onChange={(e) => setName(e.target.value)}
          maxLength={24}
          autoComplete="nickname"
          required
        />
        {!wiederkehr && teams.length > 0 && (
          <Teamwahl teams={teams} gewaehlt={team} waehlen={setTeam} />
        )}
        {wiederkehr && (
          <Feld
            beschriftung="Wiederkehrcode"
            hinweis="Bekommst du von der Spielleitung, wenn dein altes Gerät weg ist."
            value={wiederkehrcode}
            onChange={(e) => setWiederkehrcode(e.target.value)}
            autoComplete="off"
            autoCapitalize="characters"
            required
          />
        )}
        {fehler && (
          <Hinweis ton="fehler" dringend>
            {fehler}
          </Hinweis>
        )}
        <div className={stil.knopfzeile}>
          <Knopf
            type="submit"
            auspraegung="primaer"
            disabled={
              sendet ||
              name.trim() === "" ||
              (!wiederkehr && teams.length > 0 && team === "")
            }
          >
            {wiederkehr ? "Zurück ins Spiel" : "Mitspielen"}
          </Knopf>
          {offen && (
            <Knopf
              auspraegung="leise"
              type="button"
              onClick={() => setWiederkehr(!wiederkehr)}
            >
              {wiederkehr ? "Neu beitreten" : "Ich war schon dabei"}
            </Knopf>
          )}
        </div>
      </form>
    </Karte>
  );
}

function Teamwahl({
  teams,
  gewaehlt,
  waehlen,
  gesperrt = false,
}: {
  teams: TeamPlatz[];
  gewaehlt: string;
  waehlen: (team: string) => void;
  gesperrt?: boolean;
}) {
  return (
    <fieldset className={stil.optionen} disabled={gesperrt}>
      <legend className={stil.nebensache}>Dein Team</legend>
      {teams.map((t) => (
        <Kaestchen
          key={t.id}
          className={stil.option}
          art="punkt"
          name="team"
          checked={gewaehlt === t.id}
          onChange={() => waehlen(t.id)}
        >
          <span>
            {t.name}
            <span className={stil.nebensache}>
              {" "}
              · {t.mitglieder} {t.mitglieder === 1 ? "Person" : "Personen"}
            </span>
          </span>
        </Kaestchen>
      ))}
    </fieldset>
  );
}

function Spiel({
  stand,
  versatz,
  uebernehmen,
}: {
  stand: Rundenstand;
  versatz: number;
  uebernehmen: (stand: Rundenstand) => void;
}) {
  const { frage, ich } = stand;
  const [entwurf, setEntwurf] = useState<Entwurf | null>(null);
  const [fehler, setFehler] = useState("");
  const [sendet, setSendet] = useState(false);
  const schluessel = frage ? `${frage.nummer}:${frage.text ?? ""}` : "";
  const entsperrt = useEntsperrt(
    useVorratKontext(),
    frage && frage.text !== null ? frage.nummer : null,
    stand.schluessel,
  );
  // Welches Bild schon zu sehen ist - ab dann misst der Buzzer.
  const [geladen, setGeladen] = useState<string | null>(null);

  // Neue Frage, neuer Entwurf - aus der gespeicherten Antwort, falls es eine
  // gibt. Am Schlüssel und nicht an jedem Abruf, sonst überschriebe der
  // Takt das Tippen.
  useEffect(() => {
    setFehler("");
    if (!frage || frage.text === null) {
      setEntwurf(null);
      return;
    }
    setEntwurf(ich?.antwort ? entwurfAus(frage, ich.antwort.wert) : leererEntwurf(frage));
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [schluessel]);

  async function handeln(aktion: () => Promise<Rundenstand>) {
    setFehler("");
    setSendet(true);
    try {
      uebernehmen(await aktion());
    } catch (grund) {
      setFehler(meldung(grund));
    } finally {
      setSendet(false);
    }
  }

  if (stand.status === "beendet") {
    return (
      <>
        <Hinweis ton="gut">Die Runde ist vorbei - danke fürs Mitspielen!</Hinweis>
        {ich?.zusammenfassung && <Bilanz z={ich.zusammenfassung} code={stand.code} />}
        <Reaktionsleiste stand={stand} />
        <Rangliste plaetze={stand.rangliste} hervorheben={ich?.name} />
      </>
    );
  }

  if (!frage || frage.text === null) {
    const meinTeam = stand.teams.find((t) => t.name === ich?.team)?.id ?? "";
    return (
      <>
        {stand.status === "lobby" && stand.teams.length > 0 && (
          <Teamwahl
            teams={stand.teams}
            gewaehlt={meinTeam}
            gesperrt={sendet}
            waehlen={(team) => void handeln(() => wechsleTeam(stand.code, team))}
          />
        )}
        {fehler && (
          <Hinweis ton="fehler" dringend>
            {fehler}
          </Hinweis>
        )}
        <Leerzustand
          titel={frage ? `Frage ${frage.nummer} kommt gleich` : "Gleich geht es los"}
        >
          {frage?.kategorie
            ? `Kategorie: ${frage.kategorie}. Die Frage erscheint hier von selbst.`
            : "Die Spielleitung startet die nächste Frage. Sie erscheint hier von selbst."}
        </Leerzustand>
        <Reaktionsleiste stand={stand} />
        <Rangliste plaetze={stand.rangliste} hervorheben={ich?.name} />
      </>
    );
  }

  const meins = ich?.joker;
  // Nachspielzeit: nach dem Sperren noch kurz antworten duerfen.
  const nachspielzeit =
    meins?.nachspielzeit_bis != null && Date.parse(meins.nachspielzeit_bis) > Date.now();
  const offen = stand.phase === "offen" || (stand.phase === "gesperrt" && nachspielzeit);
  // Freilos und Abschreiben ersetzen die eigene Antwort - kein Feld anbieten.
  const ohneEingabe = Boolean(meins?.hilfe.freilos || meins?.hilfe.abschreiben);
  const bereich = meins?.hilfe.bereich;
  const sichtFrage =
    bereich && bereich.length === 2
      ? { ...frage, minimum: bereich[0]!, maximum: bereich[1]! }
      : frage;
  // Aus dem Vorrat, sonst die kleine Fassung übers Netz. Solange noch
  // entschlüsselt wird (Millisekunden), keinen Abruf anstoßen.
  const bild =
    stand.bild_sichtbar && frage.hat_bild && entsperrt.bereit
      ? (entsperrt.urls.bild ?? rundenbildAdresse(stand.code, frage.nummer, "klein"))
      : null;
  const abgegeben = ich?.antwort?.eingeloggt ?? false;
  const sofort =
    (frage.typ === "auswahl" || frage.typ === "bildauswahl") && !frage.mehrfach;

  return (
    <div className={stil.spiel}>
      <FrageKopf stand={stand} versatz={versatz} />
      {meins && stand.phase !== "aufgeloest" && (
        <>
          <JokerHinweise frage={frage} meins={meins} />
          <JokerKnopf stand={stand} uebernehmen={uebernehmen} />
        </>
      )}
      {bild && frage.typ !== "hotspot" && (
        <img
          src={bild}
          alt="Bild zur Frage"
          className={stil.bild}
          onLoad={() => setGeladen(bild)}
        />
      )}

      {stand.phase === "aufgeloest" ? (
        <Ergebnis stand={stand} />
      ) : frage.typ === "buzzer" ? (
        <Buzzer
          stand={stand}
          sendet={sendet}
          bildDa={
            !stand.bild_sichtbar || !frage.hat_bild || (bild !== null && geladen === bild)
          }
          druecken={(reaktion) => void handeln(() => buzzere(stand.code, reaktion))}
        />
      ) : (
        entwurf &&
        !ohneEingabe &&
        entsperrt.bereit && (
          <form
            className={stil.formular}
            onSubmit={(e) => {
              e.preventDefault();
              void handeln(() => antworte(stand.code, alsEingabe(frage, entwurf)));
            }}
          >
            <Eingabe
              frage={sichtFrage}
              ausgeblendet={meins?.hilfe.weg}
              entwurf={entwurf}
              aendern={(neu) => {
                setEntwurf(neu);
                // Eine Antwort, ein Tipp: Bei der Einfachauswahl ist das
                // Antippen schon die Abgabe. Ein zweiter Tipp ändert sie.
                if (sofort && offen && !sendet && vollstaendig(frage, neu))
                  void handeln(() => antworte(stand.code, alsEingabe(frage, neu)));
              }}
              bildAdresse={bild}
              gesperrt={!offen}
              medienAdresse={(schluessel) =>
                entsperrt.urls[schluessel] ??
                rundenmediumAdresse(
                  stand.code,
                  schluessel,
                  frage.nummer,
                  schluessel.startsWith("option-") ? "klein" : "voll",
                )
              }
            />
            <div className={stil.abgabeleiste}>
              {!sofort && (
                <Knopf
                  type="submit"
                  auspraegung="primaer"
                  className={stil.abgabeknopf}
                  disabled={!offen || sendet || !vollstaendig(frage, entwurf)}
                >
                  {abgegeben ? "Antwort ändern" : "Antwort abgeben"}
                </Knopf>
              )}
              {abgegeben && <Etikett ton="gut">Abgegeben</Etikett>}
              {sofort && offen && (
                <span className={stil.nebensache}>
                  {abgegeben
                    ? "Tippe eine andere, um zu ändern."
                    : "Tippe deine Antwort an."}
                </span>
              )}
              {!offen && <Etikett ton="warnung">Eingabe gesperrt</Etikett>}
            </div>
          </form>
        )
      )}

      {fehler && (
        <Hinweis ton="fehler" dringend>
          {fehler}
        </Hinweis>
      )}
      <Reaktionsleiste stand={stand} />
    </div>
  );
}

export function FrageKopf({ stand, versatz }: { stand: Rundenstand; versatz: number }) {
  const { frage } = stand;
  if (!frage) return null;
  return (
    <div className={stil.fragekopf}>
      <div className={stil.fragemeta}>
        <span>
          Frage {frage.nummer} von {frage.anzahl}
        </span>
        {frage.kategorie && <Etikett>{frage.kategorie}</Etikett>}
        <Etikett ton="akzent">
          {frage.punkte} {frage.punkte === 1 ? "Punkt" : "Punkte"}
        </Etikett>
        {(stand.ich?.joker.frist ?? stand.frist) && stand.phase === "offen" && (
          <Countdown frist={(stand.ich?.joker.frist ?? stand.frist)!} versatz={versatz} />
        )}
      </div>
      <h2 className={stil.fragetext}>{frage.text}</h2>
    </div>
  );
}

/** Mehr glaubt der Server ohnehin nicht (zehn Minuten). */
const LAENGSTE_REAKTION = 600_000;

function Buzzer({
  stand,
  sendet,
  bildDa,
  druecken,
}: {
  stand: Rundenstand;
  sendet: boolean;
  /** Ist das Bild zur Frage schon zu sehen (oder gibt es keins)? */
  bildDa: boolean;
  druecken: (reaktionMs: number | undefined) => void;
}) {
  const ich = stand.ich;
  const position = ich?.buzzer_position ?? null;
  const nummer = stand.frage?.nummer ?? null;
  const kann = stand.phase === "offen" && position === null;

  // Ab wann dieses Handy die Frage zeigte - mit Bild erst, wenn es da ist.
  // Gemessen wird hier, ohne Netz: Wer schlechten Empfang hat, verliert
  // nicht, weil sein Druck länger unterwegs ist.
  const seit = useRef<number | null>(null);
  useEffect(() => {
    seit.current = null;
  }, [nummer]);
  useEffect(() => {
    if (kann && bildDa) seit.current ??= performance.now();
  }, [kann, bildDa, nummer]);

  function drueckenGemessen() {
    const start = seit.current;
    const dauer = start === null ? undefined : Math.round(performance.now() - start);
    druecken(
      dauer !== undefined && dauer >= 0 && dauer <= LAENGSTE_REAKTION ? dauer : undefined,
    );
  }

  let status = "Wer zuerst drückt, antwortet.";
  if (position !== null && stand.buzzer_wertet) {
    status = "Gedrückt - wird ausgewertet …";
  } else if (position !== null) {
    status =
      ich?.buzzer_urteil === "falsch"
        ? "Leider falsch."
        : stand.buzzer === ich?.name
          ? "Du bist dran - antworte laut!"
          : `Du bist auf Platz ${position} in der Reihe.`;
  } else if (stand.buzzer) {
    status = `${stand.buzzer} ist dran. Stell dich an, falls die Antwort falsch ist.`;
  }
  // Ist schon jemand dran, ist Drücken nur noch Anstellen - das soll man
  // dem Knopf ansehen, nicht erst nach dem Drücken lesen.
  const nachruecken = stand.buzzer !== null && position === null;

  return (
    <div className={stil.buzzerbereich}>
      <Spielknopf
        ton="fehler"
        groesse="xl"
        className={stil.buzzer}
        data-nachruecken={nachruecken || undefined}
        onClick={drueckenGemessen}
        disabled={sendet || !kann}
      >
        {nachruecken ? "Anstellen" : "Buzzer"}
      </Spielknopf>
      <p role="status" className={stil.buzzerstatus}>
        {stand.phase === "offen" ? status : "Der Buzzer ist gesperrt."}
      </p>
    </div>
  );
}

function Ergebnis({ stand }: { stand: Rundenstand }) {
  const { frage, ich } = stand;
  const antwort = ich?.antwort;
  let urteil = <Hinweis>Du hast bei dieser Frage nicht geantwortet.</Hinweis>;
  if (frage?.typ === "buzzer") {
    urteil =
      ich?.buzzer_urteil === "richtig" ? (
        <Hinweis ton="gut">Richtig - die Punkte gehören dir.</Hinweis>
      ) : (
        <Hinweis>Diese Frage ist entschieden.</Hinweis>
      );
  } else if (antwort) {
    if (antwort.richtig === null) {
      urteil = <Hinweis>Die Spielleitung bewertet deine Antwort.</Hinweis>;
    } else if (antwort.richtig) {
      urteil = <Hinweis ton="gut">Richtig! +{antwort.punkte ?? 0}</Hinweis>;
    } else {
      urteil = (
        <Hinweis ton={antwort.punkte ? "neutral" : "fehler"}>
          {antwort.punkte ? `Teilweise richtig: +${antwort.punkte}` : "Leider daneben."}
        </Hinweis>
      );
    }
  }
  return (
    <div className={stil.ergebnis}>
      {frage?.loesung && (
        <p className={stil.loesung}>
          <span className={stil.nebensache}>Lösung</span>
          <strong>{frage.loesung.anzeige}</strong>
        </p>
      )}
      {urteil}
      <Rangliste plaetze={stand.rangliste} hervorheben={ich?.name} />
    </div>
  );
}
