import { useRef, useState } from "react";

import { meldung } from "../../api/client";
import { Feld, Hinweis, Karte, Knopf } from "../../ui";
import { Auswahl, Kopierknopf, Textfeld } from "./bausteine";
import {
  holeAuftrag,
  stimmprobeAdresse,
  type GeschichteEingabe,
  type GeschichtenArt,
  type Geschichteneinstellungen,
  type Geschichtenuebersicht,
  type Geschichtenwunsch,
  type Stimme,
  type Stimmwahl,
} from "./geschichtenApi";
import stil from "./KinderzimmerSeite.module.css";
import { anzahl, heute, stimmoptionen } from "./texte";

type Schreiber = "gemini" | "chat";
const SCHREIBER: readonly (readonly [Schreiber, string])[] = [
  ["gemini", "Gemini, von selbst"],
  ["chat", "Copilot, zum Einfügen"],
];

const LAENGEN = [1, 2, 3, 5, 8, 10];

/**
 * Thema, Art, Länge, Stimme - mehr braucht es nicht.
 *
 * Bleibt nach dem Einreihen offen: Wer für die Woche vorsorgt, gibt gleich das
 * nächste Thema ein. Nur das Thema wird leer, der Rest passt meist wieder.
 */
export function NeueGeschichte({
  stufe,
  arten,
  einstellungen,
  gesperrt,
  onSchliessen,
  onEinreihen,
}: {
  stufe: NonNullable<Geschichtenuebersicht["stufe"]>;
  arten: Geschichtenuebersicht["arten"];
  einstellungen: Geschichteneinstellungen;
  gesperrt: boolean;
  onSchliessen: () => void;
  /** true, wenn die Geschichte in der Warteschlange steht. */
  onEinreihen: (werte: GeschichteEingabe) => Promise<boolean>;
}) {
  const [thema, setThema] = useState("");
  const [art, setArt] = useState<GeschichtenArt>("fantasie");
  const [laenge, setLaenge] = useState(stufe.laenge_min);
  const [stimme, setStimme] = useState<Stimmwahl>("a");
  const [eingereiht, setEingereiht] = useState("");
  const [schreiber, setSchreiber] = useState<Schreiber>("gemini");
  const [text, setText] = useState("");
  const themenfeld = useRef<HTMLDivElement>(null);
  const [laeuft, setLaeuft] = useState(false);

  const selbst = schreiber === "chat";
  const ohneThema = thema.trim().length < 2;
  const grund = gesperrt
    ? "Der Schlüssel für Gemini fehlt noch"
    : ohneThema
      ? "Das Thema fehlt"
      : selbst && text.trim() === ""
        ? "Die Geschichte fehlt"
        : undefined;
  const wunsch = { thema: thema.trim(), art, laenge_min: laenge };

  return (
    <Karte>
      <form
        className={stil.formular}
        onSubmit={(e) => {
          e.preventDefault();
          if (grund !== undefined || laeuft) return;
          setLaeuft(true);
          void onEinreihen({ ...wunsch, stimme, ...(selbst && { text: text.trim() }) })
            .then((geklappt) => {
              if (!geklappt) return;
              setEingereiht(wunsch.thema);
              setThema("");
              setText("");
              themenfeld.current?.querySelector("input")?.focus();
            })
            .finally(() => setLaeuft(false));
        }}
      >
        <div ref={themenfeld}>
          <Feld
            beschriftung="Thema"
            value={thema}
            onChange={(e) => setThema(e.target.value)}
            maxLength={80}
            placeholder="Delfine, Prinzessin, der erste Schnee"
            hinweis="Bitte ohne den Namen eures Kindes."
            autoComplete="off"
            autoFocus
          />
        </div>
        <div className={stil.zweispaltig}>
          <Auswahl
            beschriftung="Art"
            wert={art}
            optionen={arten.map((a) => [a.id, a.titel] as const)}
            beiWahl={setArt}
          />
          <Auswahl
            beschriftung="Länge"
            wert={String(laenge)}
            optionen={LAENGEN.map(
              (m) =>
                [
                  String(m),
                  `${anzahl(m, "Minute", "Minuten")}${m === stufe.laenge_min ? " (passt zum Alter)" : ""}`,
                ] as const,
            )}
            beiWahl={(wert) => setLaenge(Number(wert))}
          />
          <Auswahl
            beschriftung="Stimme"
            wert={stimme}
            optionen={stimmoptionen(einstellungen)}
            beiWahl={setStimme}
          />
          <Auswahl
            beschriftung="Wer schreibt"
            wert={schreiber}
            optionen={SCHREIBER}
            beiWahl={setSchreiber}
          />
        </div>
        <p className={stil.nebensache}>{arten.find((a) => a.id === art)?.beschreibung}</p>
        <p className={stil.nebensache}>
          Im Alter von{" "}
          {stufe.alter.replace("Monate", "Monaten").replace("Jahre", "Jahren")}:{" "}
          {stufe.empfehlung}
        </p>
        {selbst && (
          <AusDemChat
            // Anderer Wunsch, anderer Auftrag: Der alte verschwindet.
            key={JSON.stringify(wunsch)}
            wunsch={wunsch}
            ohneThema={ohneThema}
          />
        )}
        {selbst && (
          <Textfeld
            beschriftung="Geschichte, mit dem Titel in der ersten Zeile"
            rows={8}
            maxLength={20_000}
            value={text}
            onChange={(e) => setText(e.target.value)}
          />
        )}
        <p className={stil.nebensache} role="status">
          {eingereiht &&
            `„${eingereiht}“ ist eingereiht. Ihr könnt gleich das nächste Thema eingeben.`}
        </p>
        <div className={stil.formularfuss}>
          <Knopf auspraegung="leise" onClick={onSchliessen}>
            Schließen
          </Knopf>
          <Knopf
            type="submit"
            auspraegung="primaer"
            disabled={grund !== undefined || laeuft}
            grund={grund}
          >
            Einreihen
          </Knopf>
        </div>
      </form>
    </Karte>
  );
}

/**
 * Der Umweg über Copilot: Auftrag mitnehmen, Geschichte zurückbringen.
 *
 * Von Hand, weil Copilot für Privatkonten keine Schnittstelle hat und
 * Programme dort nicht erlaubt sind.
 */
function AusDemChat({
  wunsch,
  ohneThema,
}: {
  wunsch: Geschichtenwunsch;
  ohneThema: boolean;
}) {
  const [auftrag, setAuftrag] = useState("");
  const [fehler, setFehler] = useState("");

  if (auftrag === "") {
    return (
      <>
        <p className={stil.nebensache}>
          Holt euch den Auftrag, fügt ihn in Copilot ein und bringt die Geschichte hierher
          zurück. Gemini liest sie gegen, und vertont wird wie sonst auch.
        </p>
        {fehler && (
          <Hinweis ton="fehler" dringend>
            {fehler}
          </Hinweis>
        )}
        <div className={stil.handlungen}>
          <Knopf
            disabled={ohneThema}
            grund={ohneThema ? "Das Thema fehlt" : undefined}
            onClick={() => {
              setFehler("");
              holeAuftrag(wunsch).then(
                (a) => setAuftrag(a.text),
                (grund: unknown) => setFehler(meldung(grund)),
              );
            }}
          >
            Auftrag holen
          </Knopf>
        </div>
      </>
    );
  }
  return (
    <>
      <Textfeld beschriftung="Auftrag für Copilot" rows={5} readOnly value={auftrag} />
      <div className={stil.handlungen}>
        <Kopierknopf was="Auftrag" wert={auftrag} />
        <a
          className={stil.verweis}
          href="https://copilot.microsoft.com/"
          target="_blank"
          rel="noreferrer"
        >
          Copilot öffnen
        </a>
      </div>
    </>
  );
}

/** Geburtsdatum und die beiden Stimmen mit Hörprobe. */
export function AlterUndStimmen({
  werte,
  angebot,
  stimmeFehlt,
  onAbbrechen,
  onSpeichern,
}: {
  werte: Geschichteneinstellungen;
  angebot: Geschichtenuebersicht["stimmenangebot"];
  stimmeFehlt: boolean;
  onAbbrechen: (() => void) | undefined;
  onSpeichern: (werte: Geschichteneinstellungen) => Promise<void>;
}) {
  const [entwurf, setEntwurf] = useState(werte);
  const [laeuft, setLaeuft] = useState(false);

  const grund =
    entwurf.geburtsdatum === null
      ? "Das Geburtsdatum fehlt"
      : entwurf.stimme_a.name.trim() === "" || entwurf.stimme_b.name.trim() === ""
        ? "Jede Stimme braucht einen Namen"
        : undefined;

  return (
    <Karte>
      <form
        className={stil.formular}
        onSubmit={(e) => {
          e.preventDefault();
          if (grund !== undefined || laeuft) return;
          setLaeuft(true);
          void onSpeichern(entwurf).finally(() => setLaeuft(false));
        }}
      >
        <div className={stil.zweispaltig}>
          <Feld
            beschriftung="Geburtsdatum"
            type="date"
            max={heute()}
            value={entwurf.geburtsdatum ?? ""}
            onChange={(e) =>
              setEntwurf({ ...entwurf, geburtsdatum: e.target.value || null })
            }
          />
        </div>
        <Stimmfeld
          wort="Erste Stimme"
          stimme={entwurf.stimme_a}
          angebot={angebot}
          stimmeFehlt={stimmeFehlt}
          beiAenderung={(stimme_a) => setEntwurf({ ...entwurf, stimme_a })}
        />
        <Stimmfeld
          wort="Zweite Stimme"
          stimme={entwurf.stimme_b}
          angebot={angebot}
          stimmeFehlt={stimmeFehlt}
          beiAenderung={(stimme_b) => setEntwurf({ ...entwurf, stimme_b })}
        />
        <p className={stil.nebensache}>
          Jede Hörprobe zählt im Tageskontingent bei Google. Alle Stimmen in Ruhe
          durchhören könnt ihr auf aistudio.google.com.
        </p>
        <div className={stil.formularfuss}>
          {onAbbrechen && (
            <Knopf auspraegung="leise" onClick={onAbbrechen}>
              Abbrechen
            </Knopf>
          )}
          <Knopf
            type="submit"
            auspraegung="primaer"
            disabled={grund !== undefined || laeuft}
            grund={grund}
          >
            Speichern
          </Knopf>
        </div>
      </form>
    </Karte>
  );
}

function Stimmfeld({
  wort,
  stimme,
  angebot,
  stimmeFehlt,
  beiAenderung,
}: {
  wort: string;
  stimme: Stimme;
  angebot: Geschichtenuebersicht["stimmenangebot"];
  stimmeFehlt: boolean;
  beiAenderung: (stimme: Stimme) => void;
}) {
  const klang = useRef<HTMLAudioElement>(null);
  // Die erste Probe einer Stimme entsteht erst beim Drücken und dauert ein,
  // zwei Sekunden - ohne Rückmeldung drückt man noch einmal.
  const [probe, setProbe] = useState<"bereit" | "laedt" | "geht-nicht">("bereit");

  async function spiele() {
    const element = klang.current;
    if (element === null) return;
    setProbe("laedt");
    try {
      element.currentTime = 0;
      await element.play();
      setProbe("bereit");
    } catch {
      setProbe("geht-nicht");
    }
  }

  return (
    <div className={stil.zweispaltig}>
      <Feld
        beschriftung={`${wort}: Name`}
        value={stimme.name}
        maxLength={30}
        autoComplete="off"
        onChange={(e) => beiAenderung({ ...stimme, name: e.target.value })}
      />
      <div className={stil.klangwahl}>
        <Auswahl
          beschriftung={`${wort}: Google-Stimme`}
          wert={stimme.google}
          optionen={angebot.map(
            (a) => [a.google, `${a.google} (${a.geschlecht})`] as const,
          )}
          beiWahl={(google) => {
            setProbe("bereit");
            beiAenderung({ ...stimme, google });
          }}
        />
        <div className={stil.hoerprobe}>
          <Knopf
            aria-label={`${wort} probehören`}
            disabled={stimmeFehlt || probe === "laedt"}
            grund={stimmeFehlt ? "Der Schlüssel für Gemini fehlt noch" : undefined}
            onClick={() => void spiele()}
          >
            {probe === "laedt" ? "Lädt …" : "Probehören"}
          </Knopf>
          <audio ref={klang} preload="none" src={stimmprobeAdresse(stimme.google)} />
        </div>
      </div>
      {probe === "geht-nicht" && (
        <p className={stil.nebensache} role="status">
          Die Probe von {stimme.google} ließ sich nicht abspielen.
        </p>
      )}
    </div>
  );
}
