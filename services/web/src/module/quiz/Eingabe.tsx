import { useState, type MouseEvent } from "react";

import { Feld, Knopf } from "../../ui";
import type { Element, OeffentlicheFrage } from "./api";
import { leseZahl, type Entwurf } from "./entwurf";
import stil from "./Quiz.module.css";

interface Props {
  frage: OeffentlicheFrage;
  entwurf: Entwurf;
  aendern: (entwurf: Entwurf) => void;
  bildAdresse: string | null;
  gesperrt: boolean;
  /** Adresse eines Mediums der gezeigten Frage, etwa "option-0". */
  medienAdresse?: ((schluessel: string) => string) | undefined;
  /** Antworten, die ein Joker weggenommen hat (50:50). */
  ausgeblendet?: number[] | undefined;
}

export function Eingabe({
  frage,
  entwurf,
  aendern,
  bildAdresse,
  gesperrt,
  medienAdresse,
  ausgeblendet,
}: Props) {
  switch (frage.typ) {
    case "zuordnen":
      return (
        <Zuordnen frage={frage} entwurf={entwurf} aendern={aendern} gesperrt={gesperrt} />
      );
    case "bildauswahl":
      return (
        <Auswahl
          frage={frage}
          entwurf={entwurf}
          aendern={aendern}
          gesperrt={gesperrt}
          medienAdresse={medienAdresse}
          ausgeblendet={ausgeblendet}
        />
      );
    case "zahl":
      return (
        <Feld
          beschriftung={frage.einheit ? `Deine Zahl (${frage.einheit})` : "Deine Zahl"}
          inputMode="decimal"
          value={entwurf.zahl}
          disabled={gesperrt}
          autoComplete="off"
          hinweis={
            entwurf.zahl.trim() !== "" && leseZahl(entwurf.zahl) === null
              ? "Schreib die Zahl in Ziffern, zum Beispiel 12."
              : undefined
          }
          onChange={(e) => aendern({ ...entwurf, zahl: e.target.value })}
        />
      );
    case "schaetzung":
      return (
        <Schaetzung
          frage={frage}
          entwurf={entwurf}
          aendern={aendern}
          gesperrt={gesperrt}
        />
      );
    case "auswahl":
      return (
        <Auswahl
          frage={frage}
          entwurf={entwurf}
          aendern={aendern}
          gesperrt={gesperrt}
          ausgeblendet={ausgeblendet}
        />
      );
    case "hotspot":
      return (
        <Hotspot
          bildAdresse={bildAdresse}
          entwurf={entwurf}
          aendern={aendern}
          gesperrt={gesperrt}
        />
      );
    case "sortieren":
      return (
        <Sortieren
          frage={frage}
          entwurf={entwurf}
          aendern={aendern}
          gesperrt={gesperrt}
        />
      );
    default:
      return (
        <Feld
          beschriftung="Deine Antwort"
          value={entwurf.text}
          maxLength={200}
          autoComplete="off"
          disabled={gesperrt}
          onChange={(e) => aendern({ ...entwurf, text: e.target.value })}
        />
      );
  }
}

type TeilProps = Omit<Props, "bildAdresse" | "medienAdresse">;

function Zuordnen({ frage, entwurf, aendern, gesperrt }: TeilProps) {
  const vergeben = new Set(Object.values(entwurf.zuordnung));
  return (
    <fieldset className={stil.optionen} disabled={gesperrt}>
      <legend className={stil.nebensache}>Wähle zu jedem Eintrag das Gegenstück.</legend>
      {frage.links.map((links, index) => {
        const gewaehlt = entwurf.zuordnung[String(index)] ?? "";
        return (
          <label key={index} className={stil.zuordnung}>
            <span className={stil.zuordnungLinks}>{links}</span>
            <select
              value={gewaehlt}
              aria-label={`Gegenstück zu ${links}`}
              onChange={(e) => {
                const neu = { ...entwurf.zuordnung };
                if (e.target.value) neu[String(index)] = e.target.value;
                else delete neu[String(index)];
                aendern({ ...entwurf, zuordnung: neu });
              }}
            >
              <option value="">– wählen –</option>
              {frage.rechts.map((rechts) => (
                <option
                  key={rechts.kennung}
                  value={rechts.kennung}
                  disabled={vergeben.has(rechts.kennung) && rechts.kennung !== gewaehlt}
                >
                  {rechts.text}
                </option>
              ))}
            </select>
          </label>
        );
      })}
    </fieldset>
  );
}

function Schaetzung({ frage, entwurf, aendern, gesperrt }: TeilProps) {
  const einheit = frage.einheit ? ` ${frage.einheit}` : "";
  return (
    <div className={stil.schaetzung}>
      <label className={stil.regler}>
        <span className={stil.schaetzwert}>
          Deine Schätzung: <strong>{entwurf.zahl.replace(".", ",") + einheit}</strong>
        </span>
        <input
          type="range"
          min={frage.minimum ?? 0}
          max={frage.maximum ?? 100}
          step={frage.schritt ?? 1}
          value={entwurf.zahl}
          disabled={gesperrt}
          onChange={(e) => aendern({ ...entwurf, zahl: e.target.value })}
        />
      </label>
      <div className={stil.reglerGrenzen} aria-hidden="true">
        <span>{String(frage.minimum).replace(".", ",") + einheit}</span>
        <span>{String(frage.maximum).replace(".", ",") + einheit}</span>
      </div>
    </div>
  );
}

function Auswahl({
  frage,
  entwurf,
  aendern,
  gesperrt,
  medienAdresse,
  ausgeblendet = [],
}: TeilProps & {
  medienAdresse?: ((schluessel: string) => string) | undefined;
  ausgeblendet?: number[] | undefined;
}) {
  const mitBild = frage.typ === "bildauswahl";
  const optionen = mitBild ? frage.bildoptionen : frage.optionen;
  function waehle(index: number) {
    if (!frage.mehrfach) {
      aendern({ ...entwurf, auswahl: [index] });
      return;
    }
    const drin = entwurf.auswahl.includes(index);
    aendern({
      ...entwurf,
      auswahl: drin
        ? entwurf.auswahl.filter((i) => i !== index)
        : [...entwurf.auswahl, index].sort((a, b) => a - b),
    });
  }

  return (
    <fieldset className={mitBild ? stil.bildoptionen : stil.optionen} disabled={gesperrt}>
      <legend className={stil.nebensache}>
        {frage.mehrfach
          ? "Wähle alle richtigen Antworten - es sind mehrere."
          : "Wähle eine Antwort."}
      </legend>
      {optionen.map((option, index) => {
        if (ausgeblendet.includes(index)) return null;
        // Ohne Alternativtext waere das Bild fuer einen Screenreader stumm.
        const name = option || `Bild ${index + 1}`;
        return (
          <label
            key={index}
            className={mitBild ? stil.bildoption : stil.option}
            data-gewaehlt={entwurf.auswahl.includes(index)}
          >
            <input
              type={frage.mehrfach ? "checkbox" : "radio"}
              name="auswahl"
              checked={entwurf.auswahl.includes(index)}
              onChange={() => waehle(index)}
              aria-label={mitBild ? name : undefined}
            />
            {mitBild && medienAdresse ? (
              <img
                src={medienAdresse(`option-${index}`)}
                alt={name}
                className={stil.optionsbild}
              />
            ) : (
              <span>{option}</span>
            )}
          </label>
        );
      })}
    </fieldset>
  );
}

function Hotspot({ bildAdresse, entwurf, aendern, gesperrt }: Omit<Props, "frage">) {
  function tippen(ereignis: MouseEvent<HTMLButtonElement>) {
    const rahmen = ereignis.currentTarget.getBoundingClientRect();
    // Ein Bild, das noch nicht geladen ist, hat keine Fläche - ein Tipp
    // darauf ergäbe keine Stelle, sondern NaN.
    if (!rahmen.width || !rahmen.height) return;
    const x = ((ereignis.clientX - rahmen.left) / rahmen.width) * 100;
    const y = ((ereignis.clientY - rahmen.top) / rahmen.height) * 100;
    aendern({
      ...entwurf,
      x: Math.round(Math.min(100, Math.max(0, x)) * 10) / 10,
      y: Math.round(Math.min(100, Math.max(0, y)) * 10) / 10,
    });
  }

  if (bildAdresse === null) {
    return (
      <p className={stil.nebensache}>Das Bild erscheint, sobald die Leitung es zeigt.</p>
    );
  }
  return (
    <div className={stil.hotspot}>
      <p className={stil.nebensache} role="status">
        {entwurf.x === null
          ? "Tippe auf die Stelle im Bild."
          : "Gesetzt - tippe erneut zum Ändern."}
      </p>
      <button
        type="button"
        className={stil.hotspotFlaeche}
        onClick={tippen}
        disabled={gesperrt}
        aria-label="Auf die Stelle im Bild tippen"
      >
        <img src={bildAdresse} alt="Bild zur Frage" className={stil.bild} />
        {entwurf.x !== null && entwurf.y !== null && (
          <span
            className={stil.markierung}
            style={{ left: `${entwurf.x}%`, top: `${entwurf.y}%` }}
            aria-hidden="true"
          />
        )}
      </button>
    </div>
  );
}

function Sortieren({ frage, entwurf, aendern, gesperrt }: TeilProps) {
  const texte = new Map<string, Element>(frage.elemente.map((e) => [e.kennung, e]));
  const [bewegt, setBewegt] = useState<string | null>(null);

  function schiebe(index: number, richtung: -1 | 1) {
    const ziel = index + richtung;
    if (ziel < 0 || ziel >= entwurf.reihenfolge.length) return;
    const neu = [...entwurf.reihenfolge];
    [neu[index], neu[ziel]] = [neu[ziel]!, neu[index]!];
    setBewegt(neu[ziel] ?? null);
    aendern({ ...entwurf, reihenfolge: neu });
  }

  return (
    <>
      <p className={stil.nebensache}>
        Schieb die Zeilen mit den Pfeilen, bis die Reihenfolge stimmt. Das Erste steht
        oben.
      </p>
      <ol className={stil.sortierliste}>
        {entwurf.reihenfolge.map((kennung, index) => (
          <li
            key={kennung}
            className={stil.sortierzeile}
            data-bewegt={bewegt === kennung}
          >
            <span className={stil.sortiernummer}>{index + 1}</span>
            <span className={stil.sortiertext}>{texte.get(kennung)?.text ?? "?"}</span>
            <span className={stil.sortierknoepfe}>
              <Knopf
                auspraegung="leise"
                groesse="sm"
                disabled={gesperrt || index === 0}
                onClick={() => schiebe(index, -1)}
                aria-label={`${texte.get(kennung)?.text ?? ""} nach oben`}
              >
                ↑
              </Knopf>
              <Knopf
                auspraegung="leise"
                groesse="sm"
                disabled={gesperrt || index === entwurf.reihenfolge.length - 1}
                onClick={() => schiebe(index, 1)}
                aria-label={`${texte.get(kennung)?.text ?? ""} nach unten`}
              >
                ↓
              </Knopf>
            </span>
          </li>
        ))}
      </ol>
    </>
  );
}
