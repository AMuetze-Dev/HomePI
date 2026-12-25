import { useEffect, useRef, useState } from "react";

import { meldung } from "../../api/client";
import { Zeichenknopf } from "../../ui";
import { reagiere, urkundeAdresse, type Rundenstand, type Zusammenfassung } from "./api";
import { REAKTION_PAUSE, reaktionsname, type Schwebend } from "./reaktionen";
import stil from "./Quiz.module.css";

// ================================================================ Handy: Bilanz

/** "Dein Abend" - die eigene Bilanz, sobald die Runde vorbei ist. */
export function Bilanz({ z, code }: { z: Zusammenfassung; code: string }) {
  const quote = z.gespielt > 0 ? Math.round((z.richtig / z.gespielt) * 100) : 0;
  return (
    <section className={stil.bilanz} aria-labelledby="bilanz-titel">
      <h2 id="bilanz-titel" className={stil.bilanzTitel}>
        Dein Abend
      </h2>
      <p className={stil.bilanzPlatz}>
        <strong>Platz {z.platz}</strong>
        <span className={stil.nebensache}>
          {" "}
          von {z.von}
          {z.team ? ` · Team ${z.team}` : ""}
        </span>
      </p>
      <dl className={stil.bilanzZahlen}>
        <div>
          <dt>Punkte</dt>
          <dd>{z.punkte}</dd>
        </div>
        <div>
          <dt>Richtig</dt>
          <dd>
            {z.richtig} von {z.gespielt}
            {z.gespielt > 0 && <span className={stil.nebensache}> · {quote} %</span>}
          </dd>
        </div>
        {z.serie > 1 && (
          <div>
            <dt>Längste Serie</dt>
            <dd>{z.serie} am Stück</dd>
          </div>
        )}
        {z.beste_kategorie && (
          <div>
            <dt>Stärkste Kategorie</dt>
            <dd>{z.beste_kategorie}</dd>
          </div>
        )}
        {z.joker > 0 && (
          <div>
            <dt>Joker</dt>
            <dd>{z.joker} eingesetzt</dd>
          </div>
        )}
      </dl>
      {z.verlauf.length > 0 && (
        <ol className={stil.verlauf} aria-label="Verlauf">
          {z.verlauf.map((schritt, i) => (
            <li
              key={i}
              data-urteil={schritt}
              title={`Frage ${i + 1}: ${schritt}`}
              aria-label={`Frage ${i + 1}: ${schritt}`}
            />
          ))}
        </ol>
      )}
      <a className={stil.urkundenlink} href={urkundeAdresse(code)} download>
        <span aria-hidden="true">★</span> Urkunde als PDF
      </a>
    </section>
  );
}

// ================================================================ Handy: Reaktionen

/**
 * Eine Handvoll Zeichen, die kurz auf der Tafel aufsteigen. Still, solange
 * eine Frage läuft - dann soll niemand vom Antworten abgelenkt werden.
 */
export function Reaktionsleiste({ stand }: { stand: Rundenstand }) {
  const [pause, setPause] = useState(false);
  const [fehler, setFehler] = useState("");
  const uhr = useRef<number | undefined>(undefined);
  useEffect(() => () => window.clearTimeout(uhr.current), []);

  const auswahl = stand.reaktionen ?? [];
  if (!stand.reaktionen_an || auswahl.length === 0 || stand.phase === "offen")
    return null;

  async function schicken(zeichen: string) {
    setFehler("");
    setPause(true);
    window.clearTimeout(uhr.current);
    uhr.current = window.setTimeout(() => setPause(false), REAKTION_PAUSE);
    try {
      await reagiere(stand.code, zeichen);
    } catch (grund) {
      setFehler(meldung(grund));
    }
  }

  return (
    <div className={stil.reaktionen}>
      <div
        role="group"
        aria-label="Reaktion an die Tafel"
        className={stil.reaktionsleiste}
      >
        {auswahl.map((zeichen) => (
          <Zeichenknopf
            key={zeichen}
            className={stil.reaktionsknopf}
            auspraegung="getoent"
            zeichen={<span aria-hidden="true">{zeichen}</span>}
            beschriftung={reaktionsname(zeichen)}
            disabled={pause}
            onClick={() => void schicken(zeichen)}
          />
        ))}
      </div>
      {fehler && (
        <p className={stil.nebensache} role="status">
          {fehler}
        </p>
      )}
    </div>
  );
}

// ================================================================ Tafel: Reaktionen

/** Am Rand, klein, ohne Namen - ein Gruß aus dem Raum, keine Nachricht. */
export function Reaktionsflaeche({ schwebende }: { schwebende: Schwebend[] }) {
  if (schwebende.length === 0) return null;
  return (
    <div className={stil.schwebeflaeche} aria-hidden="true" data-testid="reaktionen">
      {schwebende.map((s) => (
        <span key={s.id} className={stil.schwebend} style={{ right: `${s.links}%` }}>
          {s.zeichen}
        </span>
      ))}
    </div>
  );
}
