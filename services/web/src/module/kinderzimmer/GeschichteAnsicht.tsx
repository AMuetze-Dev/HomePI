import { useEffect, useRef, useState } from "react";

import { meldung } from "../../api/client";
import { Etikett, Feld, Hinweis, Knopf, Platzhalter } from "../../ui";
import { Auswahl, Rueckfrage, Textfeld } from "./bausteine";
import {
  aendereGeschichte,
  entferneGeschichte,
  entferneLesung,
  geschichteAdresse,
  gibFrei,
  inArbeit,
  ladeGeschichte,
  lasseGegenlesen,
  macheWeiter,
  speichereLesung,
  type Bericht,
  type Geschichte,
  type Geschichteneinstellungen,
  type Geschichtenzustand,
  type Stimmwahl,
} from "./geschichtenApi";
import stil from "./KinderzimmerSeite.module.css";
import { Lesungen, NeueLesung } from "./Lesungen";
import { NACHFRAGE_MS, stimmoptionen } from "./texte";

const FORTSCHRITT: Partial<Record<Geschichtenzustand, string>> = {
  wartet: "Die Geschichte steht in der Warteschlange und kommt von selbst dran.",
  schreiben: "Die Geschichte wird geschrieben. Ihr könnt die Seite schließen.",
  pruefen: "Gemini liest gegen.",
  ueberarbeiten: "Überarbeitet wird, was beim Gegenlesen aufgefallen ist.",
  vertonen: "Die Geschichte wird vertont.",
};

/**
 * Eine Geschichte: lesen, was beim Gegenlesen auffiel, ändern, freigeben,
 * anhören.
 *
 * Der Text steht vor dem Urteil: Freigeben sollt ihr, was ihr gelesen habt,
 * nicht, was jemand gelobt hat.
 */
export function GeschichteAnsicht({
  id,
  stand,
  einstellungen,
  darfAendern,
  onGeaendert,
}: {
  id: string;
  /** Zustand aus der Liste. Ändert er sich, wird neu geladen. */
  stand: Geschichtenzustand;
  einstellungen: Geschichteneinstellungen;
  darfAendern: boolean;
  onGeaendert: () => void;
}) {
  const [geschichte, setGeschichte] = useState<Geschichte | null>(null);
  const [fehler, setFehler] = useState("");
  const [laeuft, setLaeuft] = useState(false);
  const [bearbeiten, setBearbeiten] = useState(false);
  const [loeschfrage, setLoeschfrage] = useState(false);
  const [liestEin, setLiestEin] = useState(false);
  const textanfang = useRef<HTMLDivElement>(null);
  const arbeitet = geschichte !== null && inArbeit(geschichte);

  // Fragt selbst nach, solange gearbeitet wird. Nur auf `stand` zu hören
  // genügt nicht: Geht ein Schritt schneller als die Liste nachfragt, stehen
  // dort vorher und nachher dieselben Wörter, und hier bliebe "wird
  // gegengelesen" für immer stehen.
  useEffect(() => {
    const controller = new AbortController();
    const hole = () =>
      ladeGeschichte(id, controller.signal).then(
        (g) => {
          setGeschichte(g);
          setFehler("");
        },
        (grund: unknown) => {
          if (!controller.signal.aborted) setFehler(meldung(grund));
        },
      );
    // Läuft gerade etwas, stammt der angezeigte Stand aus einer Antwort von
    // eben - die nächste Frage hat Zeit.
    if (!arbeitet) void hole();
    const takt = arbeitet ? setInterval(() => void hole(), NACHFRAGE_MS) : undefined;
    return () => {
      controller.abort();
      clearInterval(takt);
    };
  }, [id, stand, arbeitet]);

  async function tue(was: () => Promise<Geschichte | void>): Promise<boolean> {
    setFehler("");
    setLaeuft(true);
    try {
      const neu = await was();
      if (neu) setGeschichte(neu);
      onGeaendert();
      return true;
    } catch (grund) {
      setFehler(meldung(grund));
      return false;
    } finally {
      setLaeuft(false);
    }
  }

  const fehlerband = fehler && (
    <Hinweis ton="fehler" dringend>
      {fehler}
    </Hinweis>
  );

  if (geschichte === null) {
    return (
      <div className={`${stil.ausklappung} ${stil.geschichte}`}>
        {fehlerband || <Platzhalter breite="100%" hoehe="8rem" />}
      </div>
    );
  }

  const g = geschichte;
  const bericht = g.berichte.at(-1);
  const gescheitert = g.zustand === "gescheitert";

  return (
    <div className={`${stil.ausklappung} ${stil.geschichte}`}>
      {fehlerband}
      {arbeitet &&
        (g.hindernis ? (
          <Hinweis ton="warnung">{g.hindernis} Es geht von selbst weiter.</Hinweis>
        ) : (
          <Hinweis>{FORTSCHRITT[g.zustand]}</Hinweis>
        ))}
      {gescheitert && <Hinweis ton="fehler">{g.fehler}</Hinweis>}
      {gescheitert && darfAendern && (
        <div className={stil.handlungen}>
          <Knopf
            groesse="sm"
            disabled={laeuft}
            onClick={() => void tue(() => macheWeiter(g.id))}
          >
            Dort weitermachen
          </Knopf>
        </div>
      )}

      {g.zustand === "fertig" && g.lesungen.length > 0 && (
        <span>
          {einstellungen[g.stimme === "a" ? "stimme_a" : "stimme_b"].name} (Google) liest
          vor
        </span>
      )}
      {g.zustand === "fertig" && (
        <audio
          controls
          preload="none"
          src={geschichteAdresse(g.id)}
          aria-label={`${g.titel} anhören`}
        />
      )}
      <Lesungen
        geschichte={g}
        darfAendern={darfAendern && !bearbeiten}
        laeuft={laeuft}
        onEntfernen={(lesung) =>
          void tue(async () => {
            await entferneLesung(g.id, lesung.id);
            return ladeGeschichte(g.id);
          })
        }
      />

      {g.text !== null && bearbeiten && (
        <Textformular
          geschichte={g}
          laeuft={laeuft}
          onAbbrechen={() => setBearbeiten(false)}
          onSpeichern={async (werte) => {
            if (await tue(() => aendereGeschichte(g.id, werte))) setBearbeiten(false);
          }}
        />
      )}

      {g.text !== null && !bearbeiten && (
        <>
          <div className={stil.geschichtentext} ref={textanfang}>
            {g.text.split(/\n\s*\n/).map((absatz, i) => (
              <p key={i}>{absatz}</p>
            ))}
          </div>
          {g.botschaft && (
            <p className={stil.nebensache}>Was hängen bleiben kann: {g.botschaft}</p>
          )}
          {bericht && !liestEin && <Pruefbericht geschichte={g} bericht={bericht} />}
        </>
      )}

      {liestEin && (
        <NeueLesung
          vorleser={einstellungen.vorleser}
          laeuft={laeuft}
          onStart={() => textanfang.current?.scrollIntoView({ block: "start" })}
          onAbbrechen={() => setLiestEin(false)}
          onSpeichern={(wer, wav) =>
            void tue(() => speichereLesung(g.id, wer, wav)).then((geklappt) => {
              if (geklappt) setLiestEin(false);
            })
          }
        />
      )}

      {darfAendern && !arbeitet && !bearbeiten && !liestEin && g.text !== null && (
        <>
          {bericht && (
            <Freigabe
              geschichte={g}
              einstellungen={einstellungen}
              laeuft={laeuft}
              onFreigeben={(stimme) => void tue(() => gibFrei(g.id, stimme))}
            />
          )}
          <div className={stil.handlungen}>
            <Knopf groesse="sm" disabled={laeuft} onClick={() => setLiestEin(true)}>
              Selbst vorlesen
            </Knopf>
            <Knopf groesse="sm" disabled={laeuft} onClick={() => setBearbeiten(true)}>
              Text ändern
            </Knopf>
            {g.zustand === "entwurf" && !g.geprueft && (
              <Knopf
                groesse="sm"
                disabled={laeuft}
                onClick={() => void tue(() => lasseGegenlesen(g.id))}
              >
                Noch einmal gegenlesen
              </Knopf>
            )}
          </div>
        </>
      )}

      {darfAendern && !bearbeiten && !liestEin && loeschfrage && (
        <Rueckfrage
          frage={`„${g.titel ?? g.thema}“ löschen? Text und Ton sind danach weg${g.vorleser.length > 0 ? `, auch was ${g.vorleser.join(", ")} vorgelesen hat` : ""}.`}
          bestaetigung="Ja, löschen"
          onJa={() => void tue(() => entferneGeschichte(g.id))}
          onNein={() => setLoeschfrage(false)}
        />
      )}
      {darfAendern && !bearbeiten && !liestEin && !loeschfrage && (
        <div className={stil.handlungen}>
          <Knopf
            groesse="sm"
            auspraegung="leise"
            disabled={laeuft}
            onClick={() => setLoeschfrage(true)}
          >
            Geschichte löschen …
          </Knopf>
        </div>
      )}
    </div>
  );
}

function Textformular({
  geschichte,
  laeuft,
  onAbbrechen,
  onSpeichern,
}: {
  geschichte: Geschichte;
  laeuft: boolean;
  onAbbrechen: () => void;
  onSpeichern: (werte: { titel: string; text: string }) => Promise<void>;
}) {
  const [titel, setTitel] = useState(geschichte.titel ?? "");
  const [text, setText] = useState(geschichte.text ?? "");
  const leer = titel.trim() === "" || text.trim() === "";

  return (
    <form
      className={stil.formular}
      onSubmit={(e) => {
        e.preventDefault();
        if (!leer) void onSpeichern({ titel: titel.trim(), text: text.trim() });
      }}
    >
      <Feld
        beschriftung="Titel"
        value={titel}
        maxLength={120}
        autoComplete="off"
        onChange={(e) => setTitel(e.target.value)}
      />
      <Textfeld
        beschriftung="Text"
        rows={14}
        value={text}
        onChange={(e) => setText(e.target.value)}
      />
      {geschichte.zustand === "fertig" && (
        <p className={stil.nebensache}>
          Der Ton gehört zum alten Text und fällt mit dem Speichern weg.
        </p>
      )}
      {geschichte.lesungen.length > 0 && (
        <p className={stil.nebensache}>
          Was ihr selbst vorgelesen habt, bleibt, auch wenn der Text sich ändert.
        </p>
      )}
      <div className={stil.formularfuss}>
        <Knopf auspraegung="leise" onClick={onAbbrechen}>
          Verwerfen
        </Knopf>
        <Knopf
          type="submit"
          auspraegung="primaer"
          disabled={leer || laeuft}
          grund={leer ? "Titel und Text dürfen nicht leer sein" : undefined}
        >
          Speichern
        </Knopf>
      </div>
    </form>
  );
}

function Pruefbericht({
  geschichte,
  bericht,
}: {
  geschichte: Geschichte;
  bericht: Bericht;
}) {
  const offen = bericht.kriterien.filter((k) => !k.ok).length;
  const mal = geschichte.ueberarbeitungen;

  return (
    // Ist alles in Ordnung, genügt die Zeile. Ist etwas offen, steht es da.
    <details className={stil.bericht} open={!bericht.bestanden}>
      <summary>
        Gegengelesen von {bericht.pruefer}:{" "}
        {bericht.bestanden
          ? "nichts zu beanstanden"
          : offen === 0
            ? "Änderungen vorgeschlagen"
            : `${offen} von ${bericht.kriterien.length} Punkten offen`}
      </summary>
      {!geschichte.geprueft && (
        <p className={stil.nebensache}>
          Das Urteil gilt für die vorige Fassung, nicht für eure Änderung.
        </p>
      )}
      <p className={stil.nebensache}>
        {bericht.fazit}
        {mal > 0 &&
          ` Nach dem Gegenlesen wurde der Text ${mal === 1 ? "einmal" : "zweimal"} überarbeitet.`}
      </p>
      <ul className={stil.kriterien} aria-label="Prüfpunkte">
        {bericht.kriterien.map((k) => (
          <li key={k.id}>
            <span className={stil.kriterium}>
              {k.titel}
              <Etikett ton={k.ok ? "gut" : "warnung"}>{k.ok ? "passt" : "offen"}</Etikett>
            </span>
            <span className={stil.nebensache}>{k.anmerkung}</span>
          </li>
        ))}
      </ul>
      {bericht.aenderungen.length > 0 && (
        <>
          <p className={stil.nebensache}>Vorgeschlagene Änderungen:</p>
          <ul className={stil.tatsachen}>
            {bericht.aenderungen.map((a) => (
              <li key={a}>{a}</li>
            ))}
          </ul>
        </>
      )}
      {geschichte.tatsachen.length > 0 && (
        <>
          <p className={stil.nebensache}>Das behauptet der Text über die Welt:</p>
          <ul className={stil.tatsachen}>
            {geschichte.tatsachen.map((t) => (
              <li key={t}>{t}</li>
            ))}
          </ul>
        </>
      )}
    </details>
  );
}

function Freigabe({
  geschichte,
  einstellungen,
  laeuft,
  onFreigeben,
}: {
  geschichte: Geschichte;
  einstellungen: Geschichteneinstellungen;
  laeuft: boolean;
  onFreigeben: (stimme: Stimmwahl) => void;
}) {
  const [stimme, setStimme] = useState<Stimmwahl>(geschichte.stimme);
  const fertig = geschichte.zustand === "fertig";

  return (
    <div className={stil.freigabe}>
      <Auswahl
        beschriftung="Stimme"
        wert={stimme}
        optionen={stimmoptionen(einstellungen)}
        beiWahl={setStimme}
      />
      <Knopf
        auspraegung={fertig ? "sekundaer" : "primaer"}
        disabled={laeuft}
        onClick={() => onFreigeben(stimme)}
      >
        {fertig ? "Neu vertonen" : "Freigeben und vertonen"}
      </Knopf>
    </div>
  );
}
