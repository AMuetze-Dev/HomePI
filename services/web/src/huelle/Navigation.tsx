import { useEffect, useRef, useState } from "react";
import { NavLink, useMatch, useNavigate } from "react-router-dom";

import type { ModulEintrag } from "../api/client";
import { useAnmeldung } from "../anmeldung/kontext";
import { sichtbareUnterseiten } from "../module/register";
import { useModule } from "../module/useModule";
import { Marke, Platzhalter, Regel, Zeichen } from "../ui";
import { ArtefaktZeichen } from "./ArtefaktZeichen";
import { artefaktKuerzel } from "./kuerzel";
import stil from "./Navigation.module.css";
import { anfangDerBewegung, type Spurpunkt, zieltAuf } from "./zielen";

/** Mehr Punkte braucht die Richtung nicht - der Rest wäre Ballast. */
const SPURLAENGE = 32;
/** Wie lange die rechte Spalte wartet, ob der Zeiger dort ankommt. */
const WARTEZEIT_MS = 300;
/** So lange ohne Bewegung, und der Zeiger gilt als angekommen. */
const STILLSTAND_MS = 100;
/** Etwas über die Spalte hinaus: Niemand zielt pixelgenau auf ihre Ecke. */
const ZIELSPIELRAUM = 48;

interface Props {
  beiSchliessen: () => void;
}

/**
 * Die Navigation als Fläche über der Seite - beide Ebenen nebeneinander.
 *
 * Vorher standen Artefakte und ihre Bereiche eingerückt untereinander in
 * einer Leiste am Rand. Das funktionierte, solange ein Artefakt drei
 * Bereiche hatte; bei neun wurde aus der Leiste eine Liste, in der man
 * sucht statt findet - und sie stand dabei dauerhaft im Bild.
 *
 * Hier liegen links die Artefakte und rechts die Bereiche des geöffneten.
 * Beide Ebenen sind gleichzeitig zu sehen, und zwar in Wortgrößen, die man
 * aus zwei Metern liest. Der Preis ist, dass die Fläche gerufen werden
 * muss - mit Escape oder dem Zeichen oben links.
 *
 * Die Seite darunter bleibt schemenhaft sichtbar. Nicht als Effekt: Sie ist
 * die Antwort auf „wohin komme ich zurück, wenn ich das hier wegklicke".
 */
export function Navigation({ beiSchliessen }: Props) {
  const zustand = useModule();
  const { benutzer, abmelden } = useAnmeldung();
  const navigate = useNavigate();
  const treffer = useMatch("/modul/:id/*");
  const offenesModul = treffer?.params.id ?? "";

  const flaeche = useRef<HTMLDivElement>(null);
  const vorherFokussiert = useRef<Element | null>(null);

  // Fokus hinein und am Ende zurück. Ohne das steht der Schreibpunkt
  // weiterhin auf der Seite DAHINTER: Tabulator wandert dann durch Dinge,
  // die gerade niemand sieht.
  useEffect(() => {
    vorherFokussiert.current = document.activeElement;
    flaeche.current?.focus();

    return () => {
      if (vorherFokussiert.current instanceof HTMLElement) {
        vorherFokussiert.current.focus();
      }
    };
  }, []);

  const module = zustand.phase === "fertig" ? zustand.module : [];
  const kuerzel = artefaktKuerzel(module.map((m) => m.titel));

  /*
   * Welches Artefakt rechts aufgeschlagen ist.
   *
   * Voreinstellung ist das geöffnete. Zeigt man aber auf ein anderes, zeigt
   * die rechte Spalte dessen Bereiche — und man kann von hier aus direkt
   * dorthin springen. Vorher führte der Weg zu „Haushaltsbuch · Posten"
   * über drei Schritte: Artefakt anklicken, warten, Fläche noch einmal
   * aufziehen, Bereich anklicken. Dabei stand die Liste der Bereiche die
   * ganze Zeit zwei Zentimeter daneben.
   */
  const [vorschau, setVorschau] = useState<string | null>(null);
  const gezeigt = module.find((m) => m.id === (vorschau ?? offenesModul));
  const bereiche = gezeigt ? sichtbareUnterseiten(gezeigt.id) : [];

  /*
   * Der Weg hinüber zu den Bereichen.
   *
   * Schräg nach rechts streift der Zeiger andere Artefakte. Zielt er dabei
   * erkennbar auf die rechte Spalte, schlägt sie nicht sofort um, sondern
   * wartet einen Moment: Kommt er dort an, war es nur Weg. Bleibt er
   * stehen, war es gemeint - dann schlägt sie um.
   */
  const bereichsspalte = useRef<HTMLDivElement>(null);
  const spur = useRef<Spurpunkt[]>([]);
  const warten = useRef<number | undefined>(undefined);

  useEffect(() => () => window.clearTimeout(warten.current), []);

  function aufhoerenZuWarten() {
    window.clearTimeout(warten.current);
  }

  function zeigen(id: string) {
    window.clearTimeout(warten.current);
    const vorher = anfangDerBewegung(spur.current);
    const jetzt = spur.current.at(-1);
    const kasten = bereichsspalte.current?.getBoundingClientRect();
    // Ruht der Zeiger, ist er angekommen - dann gilt das Artefakt unter
    // ihm, egal wohin er vorher zielte.
    const steht = jetzt !== undefined && performance.now() - jetzt.t > STILLSTAND_MS;

    if (
      bereiche.length > 0 &&
      kasten &&
      vorher &&
      jetzt &&
      !steht &&
      zieltAuf(vorher, jetzt, {
        links: kasten.left,
        oben: kasten.top - ZIELSPIELRAUM,
        unten: kasten.bottom + ZIELSPIELRAUM,
      })
    ) {
      warten.current = window.setTimeout(() => zeigen(id), WARTEZEIT_MS);
      return;
    }
    setVorschau(id);
  }

  return (
    <div className={stil.schleier}>
      {/* Der Hintergrund schliesst, ist aber kein Ziel fuer die Tastatur -
          dafuer gibt es Escape und den Knopf. Ein fokussierbarer, leerer
          Bereich waere eine Station auf dem Weg, die nichts sagt. */}
      <div
        className={stil.hinterklick}
        aria-hidden="true"
        onClick={beiSchliessen}
        role="presentation"
      />

      <div
        ref={flaeche}
        className={stil.flaeche}
        role="dialog"
        aria-modal="true"
        aria-label="Navigation"
        tabIndex={-1}
        onKeyDown={(e) => {
          if (e.key === "Tab") halteFokus(e, flaeche.current);
        }}
      >
        <div className={stil.kopf}>
          <Marke aktiv />
          <span className={stil.wortmarke}>HomePI</span>
          {/* Der Name steht im aria-label und nicht im Text: Sichtbar steht
              hier auf einer Tastatur „Esc schließt" und auf einem Telefon
              „Schließen" - zwei Beschriftungen für eine Handlung, weil es
              auf einem Telefon keine Escape-Taste gibt. Für einen
              Screenreader wäre beides zusammen ein Satz ohne Sinn. */}
          <button
            type="button"
            className={stil.schliessen}
            aria-label="Navigation schließen"
            onClick={beiSchliessen}
          >
            <span className={stil.mitTaste} aria-hidden="true">
              <span className={stil.taste}>Esc</span>
              schließt
            </span>
            <span className={stil.ohneTaste} aria-hidden="true">
              Schließen
            </span>
          </button>
        </div>

        <div
          className={stil.spalten}
          onMouseMove={(e) => {
            spur.current = [
              ...spur.current,
              { x: e.clientX, y: e.clientY, t: e.timeStamp },
            ].slice(-SPURLAENGE);
          }}
          /* Zurück auf das geöffnete Artefakt erst, wenn der Zeiger BEIDE
             Spalten verlässt. Vorher hing das an der Artefaktliste - und
             schlug genau auf dem Weg zu den Bereichen zurück, die man
             anklicken wollte. Bei der Tastatur passiert das nicht: Dort
             bleibt stehen, was zuletzt den Fokus hatte, und von dort geht
             es mit dem Tabulator in die Bereiche daneben. */
          onMouseLeave={() => {
            aufhoerenZuWarten();
            spur.current = [];
            setVorschau(null);
          }}
        >
          <div className={stil.artefakte}>
            <NavLink
              to="/"
              end
              className={({ isActive }) =>
                isActive ? stil.uebersichtHier : stil.uebersicht
              }
            >
              <span className={stil.uebersichtzeichen} aria-hidden="true">
                <Zeichen name="haus" />
              </span>
              Übersicht
            </NavLink>

            <Regel className={stil.regel} />

            {zustand.phase === "laedt" && (
              <div className={stil.laden} aria-hidden="true">
                <Platzhalter breite="60%" hoehe="2rem" />
                <Platzhalter breite="45%" hoehe="2rem" />
                <Platzhalter breite="55%" hoehe="2rem" />
              </div>
            )}

            {zustand.phase === "fehler" && (
              <p className={stil.leer} role="alert">
                Das Gateway hat das Verzeichnis nicht geliefert: {zustand.nachricht}
              </p>
            )}

            {zustand.phase === "fertig" && module.length === 0 && (
              <p className={stil.leer}>Noch keine Anwendung freigeschaltet.</p>
            )}

            {/* Die Liste bleibt bewusst OHNE aria-label: Die Startseite
                darunter hat bereits eine namens „Anwendungen". Zwei
                gleichnamige Listen sagt ein Screenreader zweimal an, und
                jede Suche nach einem Eintrag trifft doppelt. Den Namen
                trägt hier der Dialog darum herum. */}
            {module.length > 0 && (
              <ul className={stil.liste}>
                {module.map((modul, i) => (
                  <li key={modul.id}>
                    <Artefakt
                      modul={modul}
                      kuerzel={kuerzel[i] ?? "?"}
                      offen={modul.id === offenesModul}
                      gezeigt={modul.id === gezeigt?.id}
                      beiZeigen={() => zeigen(modul.id)}
                      beiFokus={() => {
                        aufhoerenZuWarten();
                        setVorschau(modul.id);
                      }}
                    />
                  </li>
                ))}
              </ul>
            )}
          </div>

          <div
            ref={bereichsspalte}
            className={stil.bereichsspalte}
            // Angekommen: Was unterwegs gestreift wurde, schlägt nicht mehr um.
            onMouseEnter={aufhoerenZuWarten}
          >
            {gezeigt && bereiche.length > 0 && (
              <>
                <p className={stil.gruppe}>Bereiche in {gezeigt.titel}</p>
                <ul
                  className={stil.bereiche}
                  aria-label={`Bereiche von ${gezeigt.titel}`}
                >
                  {bereiche.map((bereich) => (
                    <li key={bereich.id}>
                      <NavLink
                        to={`/modul/${gezeigt.id}/${bereich.id}`}
                        className={({ isActive }) =>
                          isActive ? stil.bereichHier : stil.bereich
                        }
                      >
                        {bereich.wort}
                      </NavLink>
                    </li>
                  ))}
                </ul>
                <Regel kurz className={stil.regel} />
              </>
            )}

            {/* Konto ist keine Ebene des Artefakts: eigene Überschrift, damit
                „Einstellungen" nicht aussieht wie ein weiterer Bereich. */}
            <div className={stil.konto}>
              <p className={stil.gruppe}>Konto</p>
              <NavLink
                to="/einstellungen"
                className={({ isActive }) => (isActive ? stil.bereichHier : stil.bereich)}
              >
                <Zeichen name="regler" />
                Einstellungen
              </NavLink>
              {benutzer && (
                <button
                  type="button"
                  className={stil.bereich}
                  onClick={() => {
                    void abmelden().then(() => navigate("/"));
                  }}
                >
                  <Zeichen name="abmelden" />
                  Abmelden
                </button>
              )}
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}

function Artefakt({
  modul,
  kuerzel,
  offen,
  gezeigt,
  beiZeigen,
  beiFokus,
}: {
  modul: ModulEintrag;
  kuerzel: string;
  /** Dieses Artefakt ist gerade aufgeschlagen. */
  offen: boolean;
  /** Seine Bereiche stehen gerade rechts. */
  gezeigt: boolean;
  beiZeigen: () => void;
  beiFokus: () => void;
}) {
  return (
    <NavLink
      to={`/modul/${modul.id}`}
      className={(offen || gezeigt ? stil.artefaktHier : stil.artefakt) ?? ""}
      onMouseEnter={beiZeigen}
      onFocus={beiFokus}
    >
      {/* Dasselbe Zeichen wie auf der Startseite: Man erkennt ein Artefakt
          hier an derselben Farbe wieder. Wo man wirklich ist, sagt die
          Markierung der Zeile (aria-current kommt von NavLink). */}
      <ArtefaktZeichen id={modul.id} kuerzel={kuerzel} groesse="sm" />
      <span className={stil.titel}>{modul.titel}</span>
      {/* Der Punkt ist Dekoration, das Wort traegt die Bedeutung. Nur farbig
          markiert kaeme die Stoerung weder bei einem Screenreader noch bei
          Farbenblindheit an. */}
      {modul.status === "fehler" && (
        <>
          <span className={stil.stoerung} aria-hidden="true" />
          <span className="nur-vorlesen">Nicht erreichbar</span>
        </>
      )}
    </NavLink>
  );
}

/**
 * Tabulator bleibt in der Fläche.
 *
 * Ohne das wandert der Fokus hinter die Fläche und bedient eine Seite, die
 * niemand sieht - für Tastatur- und Screenreader-Benutzer ist das Overlay
 * dann nur eine Farbe, kein Zustand.
 */
function halteFokus(ereignis: React.KeyboardEvent, flaeche: HTMLElement | null) {
  if (!flaeche) return;

  const ziele = flaeche.querySelectorAll<HTMLElement>(
    'a[href], button:not(:disabled), input:not(:disabled), [tabindex]:not([tabindex="-1"])',
  );
  if (ziele.length === 0) return;

  const erstes = ziele[0];
  const letztes = ziele[ziele.length - 1];
  if (!erstes || !letztes) return;

  const aktiv = document.activeElement;

  if (ereignis.shiftKey && (aktiv === erstes || aktiv === flaeche)) {
    ereignis.preventDefault();
    letztes.focus();
  } else if (!ereignis.shiftKey && aktiv === letztes) {
    ereignis.preventDefault();
    erstes.focus();
  }
}
