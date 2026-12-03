import { useEffect, useId, useRef, useState } from "react";
import { Link, useLocation, useNavigate } from "react-router-dom";

import { useAnmeldung } from "../anmeldung/kontext";
import { Monogramm } from "../ui";
import stil from "./Benutzerleiste.module.css";

/**
 * Wer angemeldet ist - und der Weg hinein.
 *
 * Ein Kürzel und sonst nichts. Der volle Name stand vorher in der
 * Kopfzeile, wurde dort aber bei jedem zweiten Konto abgeschnitten und sagte
 * dem, der ohnehin weiß, wer er ist, nichts Neues.
 *
 * Das Kürzel öffnet ein kleines Kontomenü: wer angemeldet ist, die
 * Einstellungen, Abmelden. Vorher führte es geradewegs in die Einstellungen,
 * und Abmelden stand nur in der Navigationsfläche - im Rundgang am
 * 03.12.2026 fand es niemand, und auf einem Familien-Tablet blieb so
 * angemeldet, wer zuletzt dran war. Dauerhaft neben dem Kürzel steht es
 * trotzdem nicht: es bleibt die seltenste Handlung.
 *
 * Während der erste Abruf läuft, bleibt der Platz leer statt „Anmelden" zu
 * zeigen: sonst blitzt bei jedem Seitenaufruf kurz auf, man sei abgemeldet.
 */
export function Benutzerleiste() {
  const { zustand, benutzer } = useAnmeldung();
  const ort = useLocation();

  if (zustand === "laedt") {
    return <span className={stil.platz} aria-hidden="true" />;
  }

  if (zustand === "abgemeldet") {
    // Die Einstellungen auch ohne Konto: Farbschema und Bewegung gehören
    // dem Gerät, nicht dem Konto. Wer noch keins hat, sitzt sonst vor einem
    // hellen Anmeldeformular und kommt nicht in den Dunkelmodus.
    // Wo man schon ist, steht der Verweis nicht noch einmal: Der Pfad links
    // nennt die Seite bereits.
    return (
      <span className={stil.ohneKonto}>
        {ort.pathname !== "/einstellungen" && (
          <Link to="/einstellungen" className={stil.leise}>
            Einstellungen
          </Link>
        )}
        {ort.pathname !== "/anmelden" && (
          <Link to="/anmelden" className={stil.anmelden}>
            Anmelden
          </Link>
        )}
      </span>
    );
  }

  return <Kontomenue name={benutzer?.anzeigename || benutzer?.name || ""} />;
}

/**
 * Eine Ausklappung und kein ARIA-Menü: zwei Einträge brauchen keine
 * Pfeiltasten, und ein role="menu" verspräche sie.
 */
function Kontomenue({ name }: { name: string }) {
  const { benutzer, abmelden } = useAnmeldung();
  const navigiere = useNavigate();
  const [offen, setOffen] = useState(false);
  const huelle = useRef<HTMLDivElement>(null);
  const knopf = useRef<HTMLButtonElement>(null);
  const flaecheId = useId();

  useEffect(() => {
    if (!offen) return undefined;
    // In der Einfangphase: Escape schließt hier das Menü und soll nicht
    // zugleich die Navigationsfläche aufziehen, die auch auf Escape hört.
    const beiTaste = (e: KeyboardEvent) => {
      if (e.key !== "Escape") return;
      e.stopPropagation();
      setOffen(false);
      knopf.current?.focus();
    };
    const beiKlick = (e: MouseEvent) => {
      if (!huelle.current?.contains(e.target as Node)) setOffen(false);
    };
    document.addEventListener("keydown", beiTaste, true);
    document.addEventListener("mousedown", beiKlick);
    return () => {
      document.removeEventListener("keydown", beiTaste, true);
      document.removeEventListener("mousedown", beiKlick);
    };
  }, [offen]);

  return (
    <div className={stil.menuehuelle} ref={huelle}>
      <button
        ref={knopf}
        type="button"
        className={stil.konto}
        aria-label={`Konto von ${name}`}
        aria-expanded={offen}
        aria-controls={offen ? flaecheId : undefined}
        title={name}
        onClick={() => setOffen((alt) => !alt)}
      >
        <Monogramm name={name} betont />
      </button>

      {offen && (
        <div id={flaecheId} role="group" aria-label="Konto" className={stil.menue}>
          <p className={stil.wer}>
            Angemeldet als <strong>{name}</strong>
            {benutzer && benutzer.name !== name && (
              <span className={stil.kennung}> ({benutzer.name})</span>
            )}
          </p>
          <Link
            to="/einstellungen"
            className={stil.eintrag}
            onClick={() => setOffen(false)}
          >
            Einstellungen
          </Link>
          <button
            type="button"
            className={stil.eintrag}
            onClick={() => {
              setOffen(false);
              void abmelden().then(() => navigiere("/"));
            }}
          >
            Abmelden
          </button>
        </div>
      )}
    </div>
  );
}
