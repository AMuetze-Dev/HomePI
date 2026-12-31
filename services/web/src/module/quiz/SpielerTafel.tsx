import { useEffect, useRef, useState, type FormEvent, type ReactNode } from "react";
import { Link, useNavigate, useSearchParams } from "react-router-dom";

import { istNetzfehler, meldung } from "../../api/client";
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
import { codeAusEingabe, codeGrund, useAbgelaufen, useRundenstand } from "./abruf";
import {
  antworte,
  buzzere,
  rundenbildAdresse,
  trittBei,
  type OeffentlicheFrage,
  type Rundenstand,
  rundenmediumAdresse,
  wechsleTeam,
  type AntwortEingabe,
  type TeamPlatz,
} from "./api";
import { tafelAdresse } from "./adresse";
import { Countdown } from "./Countdown";
import { Eingabe } from "./Eingabe";
import {
  alsEingabe,
  entwurfAus,
  leererEntwurf,
  merkbar,
  vollstaendig,
  type Entwurf,
} from "./entwurf";
import { Bilanz, Reaktionsleiste } from "./AbschlussTeile";
import { OhneLeitung } from "./OhneLeitung";
import { Rangliste } from "./Rangliste";
import { JokerHinweise, JokerKnopf } from "./JokerTeile";
import { gemerkteRunde, merkeRunde, vergissRunde } from "./merken";
import { Verbindung } from "./Verbindung";
import { useWachhalten } from "../gemeinsam/wachhalten";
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

  // Größere Schrift als im Rest der Anwendung: Hier spielt die ganze Familie.
  return (
    <div className={stil.leserlich}>
      {code === null ? (
        <Tafel titel="Mitspielen">
          <CodeFormular weiter={(neu) => setSuche({ code: neu })} />
        </Tafel>
      ) : (
        <Runde code={code} zurueck={() => setSuche({})} />
      )}
    </div>
  );
}

function CodeFormular({ weiter }: { weiter: (code: string) => void }) {
  const [eingabe, setEingabe] = useState("");
  const code = codeAusEingabe(eingabe);
  const [laufend] = useState(() => gemerkteRunde());
  const wechsle = useNavigate();

  function absenden(ereignis: FormEvent) {
    ereignis.preventDefault();
    if (code.length === 6) weiter(code);
  }

  return (
    <Karte>
      {laufend && (
        <div className={stil.laufend}>
          <p>Du spielst gerade in der Runde {laufend} mit.</p>
          <Knopf auspraegung="primaer" onClick={() => weiter(laufend)}>
            Zurück ins Spiel
          </Knopf>
        </div>
      )}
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
          hinweis={code.length > 0 ? codeGrund(code) : undefined}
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
        {/* Laptop am Fernseher: zeigt nur an, spielt nicht mit - und braucht
            dafür weder Konto noch Spielleitung. */}
        <Knopf
          type="button"
          auspraegung="sekundaer"
          disabled={code.length !== 6}
          onClick={() => void wechsle(tafelAdresse(code))}
        >
          Als Anzeigetafel öffnen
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
  const dabei = abruf.phase === "fertig" && abruf.stand.ich !== null;
  const laeuft = dabei && abruf.stand.status !== "beendet";
  const vorbei = abruf.phase === "fehler" ? abruf.unbekannt : dabei && !laeuft;
  useEffect(() => {
    if (laeuft) merkeRunde(code);
    if (vorbei) vergissRunde(code);
  }, [code, laeuft, vorbei]);
  useWachhalten(laeuft);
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

  const wer = (
    <>
      {stand.ich.name}
      {stand.ich.team ? ` (${stand.ich.team})` : ""} · {stand.ich.punkte}{" "}
      {stand.ich.punkte === 1 ? "Punkt" : "Punkte"} · Platz {stand.ich.rang}
    </>
  );
  // Steht eine Frage da, gehört der Platz ihr: Auf einem kleinen Handy lag
  // unter Titel und Frage sonst kein Antwortfeld mehr im Bild.
  if (stand.status !== "beendet" && stand.frage && stand.frage.text !== null) {
    return (
      <section className={stil.spielflaeche}>
        <h1 className="nur-vorlesen">{stand.titel}</h1>
        <p className={stil.nebensache}>{wer}</p>
        <Spiel stand={stand} versatz={versatz} uebernehmen={uebernehmen} />
        <Verbindung getrennt={getrennt} />
      </section>
    );
  }

  return (
    <Tafel titel={stand.titel} beiwort={wer}>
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
        <p className={`${stil.nebensache} ${stil.nurBreit}`}>
          Laptop am Fernseher?{" "}
          <Link to={tafelAdresse(code)}>Als Anzeigetafel öffnen</Link>
        </p>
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
  /** Seit der letzten Abgabe geändert - dann ist die Anzeige noch nicht abgegeben. */
  const [beruehrt, setBeruehrt] = useState(false);
  /** Was am Netz hängen blieb und nachgeschickt wird, sobald wieder ein Stand kommt. */
  const offengeblieben = useRef<{ schluessel: string; eingabe: AntwortEingabe } | null>(
    null,
  );
  const unterwegs = useRef<Promise<void>>(Promise.resolve());
  /** Zählt jede Abgabe - ein älterer Entwurf darf sie nicht überschreiben. */
  const fassung = useRef(0);
  /** Zählt jede Änderung am Feld - auch die, während eine Abgabe läuft. */
  const aenderung = useRef(0);
  /** Ob die letzte Änderung schon als Entwurf beim Server liegt. */
  const [gesichert, setGesichert] = useState(false);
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
    setBeruehrt(false);
    offengeblieben.current = null;
    fassung.current += 1;
    if (!frage || frage.text === null) {
      setEntwurf(null);
      return;
    }
    setEntwurf(ich?.antwort ? entwurfAus(frage, ich.antwort.wert) : leererEntwurf(frage));
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [schluessel]);

  // Eine Meldung gehört zu ihrer Phase: "Die Zeit ist abgelaufen" unter der
  // Lösung hilft niemandem mehr.
  useEffect(() => setFehler(""), [stand.phase]);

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

  async function abgeben(eingabe: AntwortEingabe) {
    fassung.current += 1;
    const abgeschickt = aenderung.current;
    setFehler("");
    setSendet(true);
    // Erst den Entwurf ankommen lassen, der vielleicht noch unterwegs ist -
    // käme er nach der Abgabe an, nähme er sie zurück.
    await unterwegs.current;
    try {
      const neu = await antworte(stand.code, eingabe);
      offengeblieben.current = null;
      if (aenderung.current === abgeschickt) setBeruehrt(false);
      uebernehmen(neu);
    } catch (grund) {
      if (istNetzfehler(grund)) offengeblieben.current = { schluessel, eingabe };
      setFehler(istNetzfehler(grund) ? WIRD_NACHGESCHICKT : meldung(grund));
    } finally {
      setSendet(false);
    }
  }

  // Getippt und nicht abgeschickt: Der Server merkt sich den Entwurf, und
  // beim Auflösen zählt er. Sonst stünde da "nicht geantwortet", obwohl die
  // richtige Antwort im Feld steht.
  const nimmtAn = stand.phase === "offen" && frage?.typ !== "buzzer";
  useEffect(() => {
    if (!beruehrt || !nimmtAn || !frage || !entwurf || !merkbar(frage, entwurf)) return;
    const meine = fassung.current;
    const stelle = aenderung.current;
    const uhr = window.setTimeout(
      () => {
        const eingabe = { ...alsEingabe(frage, entwurf), eingeloggt: false };
        unterwegs.current = unterwegs.current.then(async () => {
          if (fassung.current !== meine) return;
          try {
            const neu = await antworte(stand.code, eingabe);
            if (fassung.current !== meine) return;
            uebernehmen(neu);
            if (aenderung.current === stelle) setGesichert(true);
          } catch (grund) {
            // Leise: Der Knopf ist noch da, und dessen Fehler werden gezeigt.
            if (istNetzfehler(grund) && fassung.current === meine)
              offengeblieben.current = { schluessel, eingabe };
          }
        });
      },
      frage.typ === "freitext" || frage.typ === "bild" || frage.typ === "zahl"
        ? TIPPPAUSE
        : ANTIPPPAUSE,
    );
    return () => window.clearTimeout(uhr);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [entwurf, beruehrt, nimmtAn, schluessel]);

  // Ein frischer Stand heißt: Das Netz ist wieder da. Nur mit ihm steht auch
  // fest, dass noch dieselbe Frage offen ist.
  useEffect(() => {
    const rest = offengeblieben.current;
    if (!rest || rest.schluessel !== schluessel || !nimmtAn || sendet) return;
    offengeblieben.current = null;
    void abgeben(rest.eingabe);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [stand.jetzt]);

  const meins = ich?.joker;
  const zeitUm = useAbgelaufen(
    stand.phase === "offen" ? (meins?.frist ?? stand.frist) : null,
    versatz,
  );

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
            : stand.leitung
              ? "Starte, sobald alle da sind. Haben alle abgegeben, erscheint die Lösung."
              : stand.ohne_leitung
                ? "Sind alle da, geht es los. Die Frage erscheint hier von selbst."
                : "Die Spielleitung startet die nächste Frage. Sie erscheint hier von selbst."}
        </Leerzustand>
        <OhneLeitung stand={stand} uebernehmen={uebernehmen} />
        <Reaktionsleiste stand={stand} />
        <Rangliste plaetze={stand.rangliste} hervorheben={ich?.name} />
      </>
    );
  }

  // Nachspielzeit: nach dem Sperren noch kurz antworten duerfen.
  const nachspielzeit =
    meins?.nachspielzeit_bis != null && Date.parse(meins.nachspielzeit_bis) > Date.now();
  const offen =
    nachspielzeit && (stand.phase === "offen" || stand.phase === "gesperrt")
      ? true
      : stand.phase === "offen" && !zeitUm;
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
  const abgegeben = (ich?.antwort?.eingeloggt ?? false) && !beruehrt;
  const gemerkt = ich?.antwort != null && !abgegeben;
  // Ohne Moderator löst die letzte Abgabe sofort auf - da soll ein Tipp
  // daneben noch keine Abgabe sein.
  const sofort =
    (frage.typ === "auswahl" || frage.typ === "bildauswahl") &&
    !frage.mehrfach &&
    !stand.ohne_leitung;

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
          className={`${stil.bild} ${stil.bildUeberFeld}`}
          onLoad={() => setGeladen(bild)}
        />
      )}

      {stand.phase === "aufgeloest" ? (
        <Ergebnis
          stand={stand}
          bild={bild}
          weiter={<OhneLeitung stand={stand} uebernehmen={uebernehmen} />}
        />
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
              void abgeben(alsEingabe(frage, entwurf));
            }}
          >
            <Eingabe
              frage={sichtFrage}
              ausgeblendet={meins?.hilfe.weg}
              entwurf={entwurf}
              aendern={(neu) => {
                aenderung.current += 1;
                setGesichert(false);
                setEntwurf(neu);
                // Eine Antwort, ein Tipp: Bei der Einfachauswahl ist das
                // Antippen schon die Abgabe. Ein zweiter Tipp ändert sie.
                if (!sofort) setBeruehrt(true);
                else if (offen && !sendet && vollstaendig(frage, neu))
                  void abgeben(alsEingabe(frage, neu));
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
                  auspraegung={abgegeben ? "sekundaer" : "primaer"}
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
              {offen && gemerkt && (gesichert || !beruehrt) && !sofort && (
                <span className={stil.nebensache} role="status">
                  {stand.ohne_leitung
                    ? "Noch nicht abgegeben - die anderen warten auf dich."
                    : "Gemerkt - zählt auch so, wenn die Zeit um ist."}
                </span>
              )}
              {!offen && (
                <span className={stil.gesperrt} role="status">
                  <strong>{zeitUm ? "Die Zeit ist um." : "Eingabe gesperrt."}</strong>
                  {ich?.antwort ? " Deine Antwort ist angekommen." : ""}
                </span>
              )}
            </div>
          </form>
        )
      )}

      {fehler && (
        <Hinweis ton="fehler" dringend>
          {fehler}
        </Hinweis>
      )}
      {stand.phase === "offen" && <OhneLeitung stand={stand} uebernehmen={uebernehmen} />}
      <Reaktionsleiste stand={stand} />
    </div>
  );
}

/** So lange nach der letzten Änderung geht der Entwurf hinaus: Wer schreibt,
    macht Pausen, wer antippt, ist sofort fertig. */
const TIPPPAUSE = 600;
const ANTIPPPAUSE = 200;

const WIRD_NACHGESCHICKT =
  "Keine Verbindung. Deine Antwort wird automatisch gesendet, sobald das Netz wieder da ist.";

export function FrageKopf({ stand, versatz }: { stand: Rundenstand; versatz: number }) {
  const { frage } = stand;
  if (!frage) return null;
  return (
    <div className={stil.fragekopf}>
      <div className={stil.fragemeta}>
        <span>
          Frage {frage.laufend ?? frage.nummer} von {frage.anzahl}
        </span>
        {frage.kategorie && (
          <span className={stil.kategorie}>
            <Etikett>{frage.kategorie}</Etikett>
          </span>
        )}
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
  const freigabe = stand.buzzer_frei_seit;
  const kann = stand.phase === "offen" && freigabe !== null && position === null;

  // Ab wann dieses Handy den freien Buzzer zeigte - mit Bild erst, wenn es da
  // ist. An der Zeit der Freigabe hängt es, damit eine neue auch dann neu
  // misst, wenn das Sperren dazwischen auf dem Weg verloren ging.
  // Gemessen wird hier, ohne Netz: Wer schlechten Empfang hat, verliert
  // nicht, weil sein Druck länger unterwegs ist.
  const seit = useRef<number | null>(null);
  useEffect(() => {
    seit.current = null;
  }, [nummer, freigabe]);
  useEffect(() => {
    if (kann && bildDa) seit.current ??= performance.now();
  }, [kann, bildDa, nummer, freigabe]);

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
  } else if (freigabe === null) {
    status = "Noch zu - gleich gibt die Leitung ihn frei.";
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
      <Trostpunkt punkte={ich?.buzzer_trost} />
    </div>
  );
}

/** Jemand lag falsch: Der Punkt für alle anderen soll nicht still kommen. */
function Trostpunkt({ punkte = 0 }: { punkte: number | undefined }) {
  if (punkte <= 0) return null;
  return <Hinweis ton="gut">Falsch gebuzzert: +{punkte} für dich</Hinweis>;
}

function Ergebnis({
  stand,
  bild,
  weiter,
}: {
  stand: Rundenstand;
  bild: string | null;
  /** Vor der Rangliste - bei vielen Mitspielern läge es sonst unter dem Bildrand. */
  weiter: ReactNode;
}) {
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
  // Paare, Reihenfolge und Bild zeigen das Eigene schon in der Lösung.
  const inLoesung = ["zuordnen", "sortieren", "hotspot"].includes(frage?.typ ?? "");
  const eigene = antwort && !antwort.richtig && !inLoesung ? antwort.anzeige : "";
  return (
    <div className={stil.ergebnis}>
      {frage?.loesung && <Loesungszeile frage={frage} wert={antwort?.wert} bild={bild} />}
      {urteil}
      <Trostpunkt punkte={ich?.buzzer_trost} />
      {eigene && (
        <p className={stil.loesung}>
          <span className={stil.nebensache}>Deine Antwort</span>
          <span>{eigene}</span>
        </p>
      )}
      {weiter}
      <Rangliste plaetze={stand.rangliste} hervorheben={ich?.name} />
    </div>
  );
}

/**
 * Die Lösung so, dass man sie am Handy nachvollzieht: die Stelle im Bild,
 * Paare und Reihenfolge Zeile für Zeile mit Haken an dem, was gestimmt hat.
 */
function Loesungszeile({
  frage,
  wert,
  bild,
}: {
  frage: OeffentlicheFrage;
  wert: Record<string, unknown> | undefined;
  bild: string | null;
}) {
  const loesung = frage.loesung!;
  if (frage.typ === "hotspot" && bild) {
    const { x, y } = wert ?? {};
    return (
      <div className={stil.loesung}>
        <span className={stil.nebensache}>
          Lösung im Kreis{typeof x === "number" ? " - der Punkt ist deine Antwort" : ""}
        </span>
        <div className={`${stil.tafelbildrahmen} ${stil.mittig}`}>
          <img src={bild} alt="Bild zur Frage" className={stil.bild} />
          {loesung.ziele.map((ziel, index) => (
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
          {typeof x === "number" && typeof y === "number" && (
            <span
              className={stil.markierung}
              style={{ left: `${x}%`, top: `${y}%` }}
              aria-hidden="true"
            />
          )}
        </div>
      </div>
    );
  }

  const zeilen = loesungszeilen(frage, wert);
  if (zeilen.length > 0) {
    return (
      <div className={stil.loesung}>
        <span className={stil.nebensache}>Lösung</span>
        <ol className={stil.loesungsliste} aria-label="Lösung">
          {zeilen.map((zeile, index) => (
            <li key={index}>
              <strong>{zeile.text}</strong>
              {zeile.stimmt !== null && (
                <Etikett ton={zeile.stimmt ? "gut" : "neutral"}>
                  {zeile.stimmt ? "richtig" : "daneben"}
                </Etikett>
              )}
            </li>
          ))}
        </ol>
      </div>
    );
  }
  return (
    <p className={stil.loesung}>
      <span className={stil.nebensache}>Lösung</span>
      <strong>{loesung.anzeige}</strong>
    </p>
  );
}

function loesungszeilen(
  frage: OeffentlicheFrage,
  wert: Record<string, unknown> | undefined,
): { text: string; stimmt: boolean | null }[] {
  const loesung = frage.loesung!;
  if (frage.typ === "zuordnen") {
    const meine = wert?.zuordnung as Record<string, string> | undefined;
    return frage.links.map((links, i) => {
      const kennung = loesung.zuordnung[String(i)];
      const rechts = frage.rechts.find((r) => r.kennung === kennung)?.text ?? "?";
      return {
        text: `${links} → ${rechts}`,
        stimmt: meine ? meine[String(i)] === kennung : null,
      };
    });
  }
  if (frage.typ === "sortieren") {
    const meine = wert?.reihenfolge as string[] | undefined;
    return loesung.reihenfolge.map((kennung, i) => ({
      text: `${i + 1}. ${frage.elemente.find((e) => e.kennung === kennung)?.text ?? "?"}`,
      stimmt: meine ? meine[i] === kennung : null,
    }));
  }
  return [];
}
