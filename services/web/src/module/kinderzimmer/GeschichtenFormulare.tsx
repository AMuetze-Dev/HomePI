import { useRef, useState } from "react";

import { Feld, Karte, Knopf } from "../../ui";
import { Auswahl } from "./bausteine";
import {
  stimmprobeAdresse,
  type GeschichteEingabe,
  type GeschichtenArt,
  type Geschichteneinstellungen,
  type Geschichtenuebersicht,
  type Stimme,
  type Stimmwahl,
} from "./geschichtenApi";
import stil from "./KinderzimmerSeite.module.css";
import { anzahl, heute, stimmoptionen } from "./texte";

const LAENGEN = [1, 2, 3, 5, 8, 10];

/** Thema, Art, Länge, Stimme - mehr braucht es nicht. */
export function NeueGeschichte({
  stufe,
  arten,
  einstellungen,
  gesperrt,
  onAbbrechen,
  onBestellen,
}: {
  stufe: NonNullable<Geschichtenuebersicht["stufe"]>;
  arten: Geschichtenuebersicht["arten"];
  einstellungen: Geschichteneinstellungen;
  gesperrt: boolean;
  onAbbrechen: () => void;
  onBestellen: (werte: GeschichteEingabe) => Promise<void>;
}) {
  const [thema, setThema] = useState("");
  const [art, setArt] = useState<GeschichtenArt>("fantasie");
  const [laenge, setLaenge] = useState(stufe.laenge_min);
  const [stimme, setStimme] = useState<Stimmwahl>("a");
  const [laeuft, setLaeuft] = useState(false);

  const grund = gesperrt
    ? "Auf dem Server fehlt noch ein Schlüssel"
    : thema.trim().length < 2
      ? "Das Thema fehlt"
      : undefined;

  return (
    <Karte>
      <form
        className={stil.formular}
        onSubmit={(e) => {
          e.preventDefault();
          if (grund !== undefined || laeuft) return;
          setLaeuft(true);
          void onBestellen({
            thema: thema.trim(),
            art,
            laenge_min: laenge,
            stimme,
          }).finally(() => setLaeuft(false));
        }}
      >
        <Feld
          beschriftung="Thema"
          value={thema}
          onChange={(e) => setThema(e.target.value)}
          maxLength={80}
          placeholder="Delfine, Prinzessin, der erste Schnee"
          hinweis="Geht an Claude und Gemini. Bitte ohne den Namen eures Kindes."
          autoComplete="off"
          autoFocus
        />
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
        </div>
        <p className={stil.nebensache}>{arten.find((a) => a.id === art)?.beschreibung}</p>
        <p className={stil.nebensache}>
          Im Alter von{" "}
          {stufe.alter.replace("Monate", "Monaten").replace("Jahre", "Jahren")}:{" "}
          {stufe.empfehlung}
        </p>
        <div className={stil.formularfuss}>
          <Knopf auspraegung="leise" onClick={onAbbrechen}>
            Abbrechen
          </Knopf>
          <Knopf
            type="submit"
            auspraegung="primaer"
            disabled={grund !== undefined || laeuft}
            grund={grund}
          >
            Schreiben lassen
          </Knopf>
        </div>
      </form>
    </Karte>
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
            grund={stimmeFehlt ? "Der Schlüssel für die Stimmen fehlt noch" : undefined}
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
