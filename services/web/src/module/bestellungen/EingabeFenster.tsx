import { useId, useState, type ChangeEvent } from "react";

import { meldung } from "../../api/client";
import { Eingabe, Hinweis, Mehrzeiler } from "../../ui";
import stil from "./Bestellungen.module.css";
import { Fenster } from "./Fenster";
import { Taste } from "./Taste";

export interface Angabe {
  id: string;
  beschriftung: string;
  wert?: string;
  pflicht?: boolean;
  mehrzeilig?: boolean;
  hoechstens?: number;
  /** Zum Antippen statt Tippen. */
  vorschlaege?: string[];
}

/** Ein Formular im Fenster. Schlägt das Speichern fehl, bleibt es offen und
 *  behält, was eingetippt ist. */
export function EingabeFenster({
  titel,
  angaben,
  onSpeichern,
  schliessen,
}: {
  titel: string;
  angaben: Angabe[];
  onSpeichern: (werte: Record<string, string>) => Promise<unknown>;
  schliessen: () => void;
}) {
  const kennung = useId();
  const [werte, setWerte] = useState<Record<string, string>>(() =>
    Object.fromEntries(angaben.map((a) => [a.id, a.wert ?? ""])),
  );
  const [laeuft, setLaeuft] = useState(false);
  const [fehler, setFehler] = useState("");
  const unvollstaendig = angaben.some((a) => a.pflicht && !werte[a.id]?.trim());

  const setze = (id: string, wert: string) => setWerte((alt) => ({ ...alt, [id]: wert }));

  async function absenden(ereignis: React.FormEvent) {
    ereignis.preventDefault();
    if (unvollstaendig || laeuft) return;
    setLaeuft(true);
    setFehler("");
    try {
      await onSpeichern(werte);
      schliessen();
    } catch (e) {
      setFehler(meldung(e));
      setLaeuft(false);
    }
  }

  return (
    <Fenster titel={titel} schliessen={schliessen}>
      <form className={stil.formular} onSubmit={(e) => void absenden(e)}>
        {angaben.map((a) => {
          const feld = {
            id: `${kennung}-${a.id}`,
            className: stil.eingabe,
            value: werte[a.id] ?? "",
            required: a.pflicht,
            maxLength: a.hoechstens ?? 200,
            autoComplete: "off",
            spellCheck: false,
            onChange: (e: ChangeEvent<HTMLInputElement | HTMLTextAreaElement>) =>
              setze(a.id, e.target.value),
          };
          return (
            <div key={a.id} className={stil.angabe}>
              <label htmlFor={feld.id}>{a.beschriftung}</label>
              {a.mehrzeilig ? (
                <Mehrzeiler rows={3} {...feld} />
              ) : (
                <Eingabe type="text" {...feld} />
              )}
              {a.vorschlaege && a.vorschlaege.length > 0 && (
                <div className={stil.vorschlaege}>
                  {a.vorschlaege.map((v) => (
                    <Taste key={v} onClick={() => setze(a.id, v)}>
                      {v}
                    </Taste>
                  ))}
                </div>
              )}
            </div>
          );
        })}
        {fehler && (
          <Hinweis ton="fehler" dringend>
            {fehler}
          </Hinweis>
        )}
        <div className={stil.antworten}>
          <Taste onClick={schliessen}>Abbrechen</Taste>
          <Taste type="submit" art="haupt" disabled={unvollstaendig || laeuft}>
            Speichern
          </Taste>
        </div>
      </form>
    </Fenster>
  );
}
