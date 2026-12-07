import { useId, useRef, useState, type TextareaHTMLAttributes } from "react";

import { Etikett, Knopf } from "../../ui";
import { aufnahmeAdresse, type Geraet } from "./api";
import stil from "./KinderzimmerSeite.module.css";

/**
 * Was dieses Artefakt mehrfach braucht und `src/ui` nicht hat.
 *
 * Drei Eingaben - Auswahlliste, mehrzeiliger Text, Schieberegler mit Zahl.
 * Sie sehen aus wie `Feld` und sind wie dort über die Beschriftung
 * erreichbar. Dazu drei kleine Flächen, die an mehreren Stellen gleich
 * aussehen müssen: Hörprobe, Rückfrage, Kopierknopf - und der Stand eines
 * Geräts, den die Übersicht und die Geräteliste beide zeigen.
 */

export function Auswahl<W extends string>({
  beschriftung,
  wert,
  optionen,
  beiWahl,
  disabled,
}: {
  beschriftung: string;
  wert: W;
  optionen: readonly (readonly [W, string])[];
  beiWahl: (wert: W) => void;
  disabled?: boolean;
}) {
  const id = useId();
  return (
    <div className={stil.auswahl}>
      <label htmlFor={id}>{beschriftung}</label>
      <select
        id={id}
        value={wert}
        disabled={disabled}
        onChange={(e) => beiWahl(e.target.value as W)}
      >
        {optionen.map(([w, wort]) => (
          <option key={w} value={w}>
            {wort}
          </option>
        ))}
      </select>
    </div>
  );
}

export function Textfeld({
  beschriftung,
  ...rest
}: { beschriftung: string } & Omit<TextareaHTMLAttributes<HTMLTextAreaElement>, "id">) {
  const id = useId();
  return (
    <div className={stil.textfeld}>
      <label htmlFor={id}>{beschriftung}</label>
      <textarea id={id} {...rest} />
    </div>
  );
}

export function Regler({
  beschriftung,
  wert,
  min,
  max,
  einheit,
  hinweis,
  beiWechsel,
  disabled,
}: {
  beschriftung: string;
  wert: number;
  min: number;
  max: number;
  einheit: string;
  hinweis?: string;
  beiWechsel: (wert: number) => void;
  disabled?: boolean;
}) {
  const id = useId();
  return (
    <div className={stil.regler}>
      <label htmlFor={id}>{beschriftung}</label>
      <div className={stil.reglerzeile}>
        <input
          id={id}
          type="range"
          min={min}
          max={max}
          value={wert}
          disabled={disabled}
          onChange={(e) => beiWechsel(Number(e.target.value))}
        />
        <output htmlFor={id}>
          {wert} {einheit}
        </output>
      </div>
      {hinweis && <p className={stil.nebensache}>{hinweis}</p>}
    </div>
  );
}

function spiele(element: HTMLAudioElement | null): void {
  if (element === null) return;
  try {
    element.currentTime = 0;
    void element.play()?.catch(() => {});
  } catch {
    // Ein Browser, der nicht abspielen will, bleibt eben still. Eine
    // Fehlermeldung hilft hier niemandem weiter.
  }
}

/**
 * Den gewählten Klang hören, ohne die Fläche zu verlassen.
 *
 * Eine Auswahlliste aus Titeln ist bei siebzig Clips kein Wiedererkennen
 * mehr - und der Weg zum Anhören führte bis hierher über die Aufnahmen und
 * damit aus dem halb gefüllten Formular heraus.
 *
 * Ohne gewählte Aufnahme gibt es nichts zu hören und deshalb auch keinen
 * Knopf: ein Knopf, der nichts tut, ist schlimmer als keiner.
 */
export function Hoerprobe({ aufnahme, was }: { aufnahme: string | null; was: string }) {
  const klang = useRef<HTMLAudioElement>(null);

  if (aufnahme === null) return null;

  return (
    <div className={stil.hoerprobe}>
      <Knopf
        groesse="sm"
        aria-label={`${was} anhören`}
        onClick={() => spiele(klang.current)}
      >
        Anhören
      </Knopf>
      {/* Ohne `controls` zeichnet der Browser hier nichts - die Leiste wäre
          in einer Formularzeile dreimal so hoch wie die Zeile selbst. */}
      <audio ref={klang} preload="none" src={aufnahmeAdresse(aufnahme)} />
    </div>
  );
}

/**
 * Die Rückfrage vor etwas, das sich nicht zurücknehmen lässt.
 *
 * Sie sagt die Folge in einem Satz und benennt beide Knöpfe mit der
 * Handlung, nicht mit „OK" und „Abbrechen": Wer nur die Knöpfe liest, soll
 * trotzdem wissen, was gleich passiert.
 */
export function Rueckfrage({
  frage,
  bestaetigung,
  abbruch = "Doch behalten",
  onJa,
  onNein,
}: {
  frage: string;
  bestaetigung: string;
  abbruch?: string;
  onJa: () => void;
  onNein: () => void;
}) {
  return (
    <div className={stil.rueckfrage}>
      <p className={stil.nebensache} role="status">
        {frage}
      </p>
      <div className={stil.handlungen}>
        <Knopf groesse="sm" onClick={onJa}>
          {bestaetigung}
        </Knopf>
        <Knopf groesse="sm" auspraegung="leise" onClick={onNein}>
          {abbruch}
        </Knopf>
      </div>
    </div>
  );
}

type Kopierstand = "bereit" | "kopiert" | "geht-nicht";

const KOPIERWORT: Record<Kopierstand, string> = {
  bereit: "Kopieren",
  kopiert: "Kopiert",
  "geht-nicht": "Von Hand markieren",
};

/**
 * Einen Wert in die Zwischenablage legen.
 *
 * Für das Gerätetoken: 43 Zeichen, die genau einmal dastehen und in eine
 * Datei gehören. Die von Hand zu markieren ist am Telefon eine Zumutung.
 *
 * Die Beschriftung wechselt, der Name bleibt - sonst heißt der Knopf nach
 * dem ersten Druck anders, als er angesagt wurde. Ohne HTTPS gibt es keine
 * Zwischenablage; dann sagt der Knopf das, statt stumm zu scheitern.
 */
export function Kopierknopf({ was, wert }: { was: string; wert: string }) {
  const [stand, setStand] = useState<Kopierstand>("bereit");

  async function kopiere() {
    try {
      await navigator.clipboard.writeText(wert);
      setStand("kopiert");
    } catch {
      setStand("geht-nicht");
    }
  }

  return (
    <Knopf
      groesse="sm"
      aria-label={`${was} kopieren`}
      onClick={() => void kopiere()}
      disabled={stand === "geht-nicht"}
    >
      {KOPIERWORT[stand]}
    </Knopf>
  );
}

/**
 * Hat das Gerät den Stand, der hier gespeichert ist?
 *
 * In Worten und nicht als Prüfsumme: Die Eltern wollen wissen, ob ihre
 * Änderung angekommen ist, nicht welchen Hashwert sie hat.
 */
export function GeraeteStand({ geraet }: { geraet: Geraet }) {
  if (geraet.stand_aktuell === null) return <Etikett>noch nie abgeglichen</Etikett>;
  if (geraet.stand_aktuell) return <Etikett ton="gut">aktuell</Etikett>;
  return <Etikett ton="warnung">übernimmt beim nächsten Abgleich</Etikett>;
}
