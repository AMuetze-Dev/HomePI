import { useState } from "react";

import { Feld, Knopf } from "../../ui";
import * as audio from "./audio";
import { Auswahl, Rueckfrage } from "./bausteine";
import { lesungAdresse, type Geschichte, type Lesung } from "./geschichtenApi";
import stil from "./KinderzimmerSeite.module.css";
import { spieldauer } from "./texte";
import { Tonaufnahme } from "./Tonaufnahme";

const JEMAND = "";

/** Wer die Geschichte schon vorgelesen hat - zum Anhören. */
export function Lesungen({
  geschichte,
  darfAendern,
  laeuft,
  onEntfernen,
}: {
  geschichte: Geschichte;
  darfAendern: boolean;
  laeuft: boolean;
  onEntfernen: (lesung: Lesung) => void;
}) {
  const [frage, setFrage] = useState<string | null>(null);
  if (geschichte.lesungen.length === 0) return null;

  return (
    <ul className={stil.lesungen} aria-label="Von der Familie vorgelesen">
      {geschichte.lesungen.map((l) => (
        <li key={l.id}>
          <span>
            {l.vorleser} liest vor{" "}
            <span className={stil.nebensache}>{spieldauer(l.dauer_ms)}</span>
          </span>
          <audio
            controls
            preload="none"
            src={lesungAdresse(geschichte.id, l.id)}
            aria-label={`${geschichte.titel}, vorgelesen von ${l.vorleser}`}
          />
          {darfAendern &&
            (frage === l.id ? (
              <Rueckfrage
                frage={`Die Aufnahme von ${l.vorleser} löschen? Sie lässt sich nicht wiederherstellen.`}
                bestaetigung="Ja, löschen"
                onJa={() => {
                  setFrage(null);
                  onEntfernen(l);
                }}
                onNein={() => setFrage(null)}
              />
            ) : (
              <div className={stil.handlungen}>
                <Knopf
                  groesse="sm"
                  auspraegung="leise"
                  disabled={laeuft}
                  onClick={() => setFrage(l.id)}
                >
                  Aufnahme von {l.vorleser} löschen …
                </Knopf>
              </div>
            ))}
        </li>
      ))}
    </ul>
  );
}

/**
 * Selbst vorlesen. Steht unter dem Text: Gelesen wird von oben, und der Knopf
 * zum Beenden bleibt solange am unteren Rand stehen.
 */
export function NeueLesung({
  vorleser,
  laeuft,
  onStart,
  onAbbrechen,
  onSpeichern,
}: {
  vorleser: readonly string[];
  laeuft: boolean;
  onStart: () => void;
  onAbbrechen: () => void;
  onSpeichern: (wer: string, wav: Blob) => void;
}) {
  const [wahl, setWahl] = useState(vorleser[0] ?? JEMAND);
  const [name, setName] = useState("");
  const [wav, setWav] = useState<Blob | null>(null);
  const wer = wahl === JEMAND ? name.trim() : wahl;
  const grund = !wav
    ? "Erst aufnehmen oder eine Datei wählen"
    : wer === ""
      ? "Der Name fehlt"
      : undefined;

  return (
    <form
      className={stil.formular}
      onSubmit={(e) => {
        e.preventDefault();
        if (wav && wer !== "" && !laeuft) onSpeichern(wer, wav);
      }}
    >
      <div className={stil.zweispaltig}>
        <Auswahl
          beschriftung="Wer liest vor?"
          wert={wahl}
          optionen={[
            ...vorleser.map((v) => [v, v] as const),
            [JEMAND, "jemand anderes …"] as const,
          ]}
          beiWahl={setWahl}
        />
        {wahl === JEMAND && (
          <Feld
            beschriftung="Name"
            value={name}
            maxLength={40}
            autoComplete="off"
            onChange={(e) => setName(e.target.value)}
          />
        )}
      </div>
      <Tonaufnahme format={audio.GESCHICHTE} onTon={setWav} onStart={onStart} />
      <div className={stil.formularfuss}>
        <Knopf auspraegung="leise" onClick={onAbbrechen}>
          Verwerfen
        </Knopf>
        <Knopf
          arbeitet={laeuft}
          arbeitsText="Wird gespeichert …"
          type="submit"
          auspraegung="primaer"
          disabled={grund !== undefined || laeuft}
          grund={grund}
        >
          Aufnahme speichern
        </Knopf>
      </div>
    </form>
  );
}
