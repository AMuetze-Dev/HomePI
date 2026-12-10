import { useEffect, useLayoutEffect, useRef, useState } from "react";

import { Hinweis, Knopf, KnopfVerweis } from "../../ui";
import {
  einsatzuebersichtAdresse,
  ladeEinsatzuebersichten,
  type Einsatzuebersicht,
  type Seite,
  type SpielZeile,
} from "./api";
import { alsDatum } from "./datum";
import stil from "./Einsatzuebersicht.module.css";
import { pruefdienstSatz, wartesatz } from "./ergebnis";
import { mannschaftVon, type Uebersichtslauf } from "./useEinsatzuebersicht";

const SEITEN: readonly Seite[] = ["heim", "gast"];

/** Abstand zum Fensterrand, in Pixeln wie der Mauszeiger. */
const RAND = 8;

/**
 * Was ein Rechtsklick auf ein Spiel anbietet.
 *
 * Gewünscht am 10.12.2026: die Einsatzübersicht wird so selten gebraucht,
 * dass sie keinen Knopf bekommt. Das Menü liegt am Mauszeiger; mit der
 * Tastatur öffnet es die Menütaste (oder Umschalt+F10).
 *
 * Eine Ausklappung und kein ARIA-Menü, wie beim Konto: ein role="menu"
 * verspräche Pfeiltasten.
 */
export function EinsatzuebersichtMenue({
  spiel,
  x,
  y,
  onWahl,
  onZu,
}: {
  spiel: SpielZeile;
  x: number;
  y: number;
  onWahl: (seite: Seite) => void;
  onZu: () => void;
}) {
  const huelle = useRef<HTMLDivElement>(null);
  const [vorhanden, setVorhanden] = useState<Einsatzuebersicht[]>([]);
  // Wohin der Fokus zurueckgeht: auf das Spiel, zu dem das Menue gehoert.
  const herkunft = useRef(document.activeElement);
  const zurueck = () => {
    if (herkunft.current instanceof HTMLElement) herkunft.current.focus();
  };
  const onZuRef = useRef(onZu);
  onZuRef.current = onZu;

  // Am unteren und rechten Rand rückt es hinein, statt abgeschnitten zu sein.
  // Auch wenn es wächst, weil ein vorhandenes PDF dazukommt.
  useLayoutEffect(() => {
    const element = huelle.current;
    if (element === null) return;
    const masse = element.getBoundingClientRect();
    const links = Math.min(x, window.innerWidth - masse.width - RAND);
    const oben = Math.min(y, window.innerHeight - masse.height - RAND);
    element.style.left = `${Math.max(RAND, links)}px`;
    element.style.top = `${Math.max(RAND, oben)}px`;
  }, [x, y, vorhanden]);

  useEffect(() => {
    huelle.current?.querySelector("button")?.focus();
    // In der Einfangphase: Escape schließt hier das Menü und soll nicht
    // zugleich die Navigationsfläche aufziehen.
    const beiTaste = (e: KeyboardEvent) => {
      if (e.key !== "Escape") return;
      e.stopPropagation();
      onZuRef.current();
      zurueck();
    };
    const daneben = (e: Event) => {
      if (!huelle.current?.contains(e.target as Node)) onZuRef.current();
    };
    // Das Menü steht fest, die Liste darunter nicht: nach dem Scrollen
    // zeigte es auf ein anderes Spiel.
    const gescrollt = () => onZuRef.current();
    document.addEventListener("keydown", beiTaste, true);
    document.addEventListener("mousedown", daneben);
    window.addEventListener("scroll", gescrollt, true);
    return () => {
      document.removeEventListener("keydown", beiTaste, true);
      document.removeEventListener("mousedown", daneben);
      window.removeEventListener("scroll", gescrollt, true);
    };
  }, []);

  useEffect(() => {
    const controller = new AbortController();
    ladeEinsatzuebersichten(spiel.id, controller.signal)
      .then(setVorhanden)
      .catch(() => {
        // Erstellen geht trotzdem; es fehlt nur der Weg zum alten PDF.
      });
    return () => controller.abort();
  }, [spiel.id]);

  return (
    <div
      ref={huelle}
      role="group"
      aria-label={`Einsatzübersicht zu ${spiel.heim} – ${spiel.gast}`}
      className={stil.menue}
      style={{ left: x, top: y }}
    >
      <p className={stil.titel}>Einsatzübersicht als PDF</p>
      {SEITEN.map((seite) => {
        const fertig = vorhanden.find((v) => v.seite === seite);
        const mannschaft = mannschaftVon(spiel, seite);
        return (
          <div key={seite} className={stil.gruppe}>
            <button
              type="button"
              className={stil.eintrag}
              onClick={() => {
                zurueck();
                onWahl(seite);
              }}
            >
              Für {mannschaft} {fertig ? "neu erstellen" : "erstellen"}
            </button>
            {fertig && (
              <a
                className={stil.eintrag}
                href={einsatzuebersichtAdresse(spiel.id, seite)}
                target="_blank"
                rel="noreferrer"
                onClick={onZu}
              >
                Für {mannschaft} öffnen (Stand {alsDatum(fertig.erstellt)})
              </a>
            )}
          </div>
        );
      })}
    </div>
  );
}

/** Wie weit die angeforderte Übersicht ist — und am Ende der Weg zum PDF. */
export function EinsatzuebersichtStand({
  lauf,
  onNochmal,
  onAusblenden,
}: {
  lauf: Uebersichtslauf;
  onNochmal: () => void;
  onAusblenden: () => void;
}) {
  const { spiel, seite, auftrag, fehler } = lauf;
  const mannschaft = mannschaftVon(spiel, seite);
  const fertig = auftrag?.zustand === "fertig";
  const gescheitert =
    fehler !== "" ||
    auftrag?.zustand === "gescheitert" ||
    auftrag?.zustand === "abgebrochen";

  let text: string;
  if (fehler) text = fehler;
  else if (fertig) text = auftrag.meldung || `Einsatzübersicht ${mannschaft} erstellt`;
  else if (gescheitert)
    text = `Einsatzübersicht ${mannschaft}: ${auftrag?.meldung || "abgebrochen"}`;
  else if (auftrag?.zustand === "laeuft")
    text = `Einsatzübersicht ${mannschaft} · ${auftrag.fortschritt} % · ${auftrag.schritt || "Arbeitet"}`;
  else
    text = `Einsatzübersicht ${mannschaft} · ${
      (auftrag && pruefdienstSatz(auftrag.pruefdienst)) ||
      wartesatz(auftrag?.vor_dir ?? 0)
    }`;

  return (
    <div className={stil.stand}>
      <Hinweis
        ton={gescheitert ? "fehler" : fertig ? "gut" : "neutral"}
        beschriftung="Einsatzübersicht"
      >
        <span className={stil.zeile}>
          <span className={stil.text}>{text}</span>
          {fertig && (
            <KnopfVerweis
              groesse="sm"
              href={einsatzuebersichtAdresse(spiel.id, seite)}
              target="_blank"
              rel="noreferrer"
            >
              PDF öffnen
            </KnopfVerweis>
          )}
          {gescheitert && (
            <Knopf groesse="sm" onClick={onNochmal}>
              Noch einmal
            </Knopf>
          )}
          <Knopf groesse="sm" auspraegung="leise" onClick={onAusblenden}>
            Ausblenden
          </Knopf>
        </span>
      </Hinweis>
    </div>
  );
}
