import { useEffect, useState, type CSSProperties } from "react";
import { Link } from "react-router-dom";

import { fetchOeffentlicheUrl, type ModulEintrag } from "../api/client";
import { Anmeldeformular } from "../anmeldung/Anmeldeformular";
import { useAnmeldung } from "../anmeldung/kontext";
import { useModule } from "../module/useModule";
import { ArtefaktZeichen } from "../huelle/ArtefaktZeichen";
import { artefaktKuerzel } from "../huelle/kuerzel";
import { Etikett, Leerzustand, Platzhalter, Zeichen } from "../ui";
import { ErsteSchritte } from "./ErsteSchritte";
import { QrKarte } from "./QrKarte";
import stil from "./Start.module.css";

const QR_SCHLUESSEL = "homepi.qr-code";

function qrGemerkt(): boolean {
  try {
    return localStorage.getItem(QR_SCHLUESSEL) === "an";
  } catch {
    return false;
  }
}

/**
 * Ob der QR-Code steht, und für welche Adresse.
 *
 * Gemerkt im Browser, nicht im Konto: Er gehört zu dem Rechner, der bei
 * der Vorstellung am Beamer hängt, nicht zu dem, der dort angemeldet ist.
 * Die Adresse wird erst geholt, wenn der Code das erste Mal zu sehen ist.
 */
function useQrCode() {
  const [sichtbar, setSichtbar] = useState(qrGemerkt);
  const [url, setUrl] = useState<string | null>(null);

  useEffect(() => {
    if (!sichtbar || url !== null) return;
    const abbruch = new AbortController();
    // Kennt das Gateway keine öffentliche Adresse - oder antwortet es gar
    // nicht -, gilt die, unter der die Seite gerade läuft. Ein Code, der
    // im Heimnetz funktioniert, ist besser als eine Fehlermeldung.
    fetchOeffentlicheUrl(abbruch.signal)
      .then((oeffentlich) => setUrl(oeffentlich ?? window.location.origin))
      .catch(() => {
        if (!abbruch.signal.aborted) setUrl(window.location.origin);
      });
    return () => abbruch.abort();
  }, [sichtbar, url]);

  function umschalten() {
    const neu = !sichtbar;
    setSichtbar(neu);
    try {
      localStorage.setItem(QR_SCHLUESSEL, neu ? "an" : "aus");
    } catch {
      // Ohne Speicher steht er eben nach dem Neuladen nicht mehr da.
    }
  }

  return { sichtbar, url, umschalten };
}

/**
 * Die Startseite: ein Raster aus Zeichen, wie der Startbildschirm eines
 * Telefons.
 *
 * Jede Anwendung ist ein farbiges Zeichen mit ihrem Namen darunter, sonst
 * nichts. Vorher stand unter jedem Namen eine Zeile Erklärung - bei zwölf
 * Anwendungen eine Wand aus Text, die man nach dem zweiten Besuch nicht
 * mehr liest. Das Zeichen erkennt man schneller als jedes Wort, und wer
 * noch nicht lesen kann, erkennt es trotzdem.
 */
export function Start() {
  // Dieselbe Liste, die auch die Navigation zeigt - einmal geholt.
  const zustand = useModule();
  const { zustand: anmeldung, benutzer } = useAnmeldung();
  const qr = useQrCode();

  // Solange das Manifest unterwegs ist, steht noch nicht fest, ob diese
  // Seite eine Übersicht wird oder ein Anmeldeformular. Deshalb hier nur
  // ein neutraler Platzhalter: eine Begrüßung, die einen Wimpernschlag
  // später vom Anmeldeformular abgelöst wird, ist schlechter als keine.
  if (anmeldung === "laedt" || zustand.phase === "laedt") {
    return (
      <div className={stil.buehne}>
        <div className={stil.laden} role="status" aria-label="Wird geladen">
          <Platzhalter breite="12rem" hoehe="1rem" />
          <Platzhalter breite="22rem" hoehe="3rem" />
          <div className={stil.raster} aria-hidden="true">
            {Array.from({ length: 8 }, (_, i) => (
              <div key={i} className={stil.ladekachel}>
                <Platzhalter breite="4rem" hoehe="4rem" />
                <Platzhalter breite="5rem" hoehe="0.875rem" />
              </div>
            ))}
          </div>
        </div>
      </div>
    );
  }

  const module = zustand.phase === "fertig" ? zustand.module : [];
  const kuerzel = artefaktKuerzel(module.map((m) => m.titel));

  // Nichts zu sehen und niemand angemeldet: dann ist die Anmeldung das, was
  // hier hingehört - und nicht der Hinweis, es sei kein Artefakt vorhanden.
  //
  // Nur dann: Ein öffentliches Artefakt ist ohne Konto erreichbar, und wer
  // bloß das Turnier-Dashboard sehen will, soll nicht an einem
  // Anmeldeformular vorbei müssen.
  if (anmeldung === "abgemeldet" && module.length === 0) {
    return <Anmeldeformular />;
  }

  return (
    <div className={stil.buehne}>
      <div className={qr.sichtbar ? stil.inhaltMitQr : stil.inhalt}>
        <div className={stil.mitte}>
          <header className={stil.kopf}>
            <p className={stil.datum}>{heute()}</p>
            <h1 className={stil.gruss}>
              {begruessung()}
              {benutzer ? `, ${vorname(benutzer.anzeigename || benutzer.name)}` : ""}
            </h1>
          </header>

          {zustand.phase === "fehler" && (
            <Leerzustand titel="Verzeichnis nicht abrufbar">
              Das Gateway hat nicht geantwortet: {zustand.nachricht}
            </Leerzustand>
          )}

          {zustand.phase === "fertig" && module.length === 0 && (
            <Leerzustand titel="Noch keine Anwendung">
              Anlegen mit <code>homepi new &lt;name&gt;</code> - sie erscheint hier von
              selbst.
            </Leerzustand>
          )}

          {/* Über dem Raster, solange etwas offen ist: darunter stand es bei
              zwölf Anwendungen unter dem Rand, und niemand sah es. */}
          <ErsteSchritte />

          {module.length > 0 && (
            <ul className={stil.raster} aria-label="Anwendungen">
              {module.map((modul, i) => (
                <li
                  key={modul.id}
                  className={stil.eintrag}
                  style={{ "--reihe": i } as CSSProperties}
                >
                  <Kachel modul={modul} kuerzel={kuerzel[i] ?? "?"} />
                </li>
              ))}
            </ul>
          )}
        </div>
        {qr.sichtbar && <QrKarte url={qr.url} />}
      </div>

      <div className={stil.fuss}>
        <p className={stil.tastenhinweis}>
          <kbd className={stil.taste}>Esc</kbd> Navigation
        </p>
        <button
          type="button"
          className={stil.qrknopf}
          aria-label={qr.sichtbar ? "QR-Code ausblenden" : "QR-Code zeigen"}
          title={qr.sichtbar ? "QR-Code ausblenden" : "QR-Code zeigen"}
          aria-controls={qr.sichtbar ? "qr-code" : undefined}
          aria-pressed={qr.sichtbar}
          onClick={qr.umschalten}
        >
          <Zeichen name="qr" />
        </button>
      </div>
    </div>
  );
}

function Kachel({ modul, kuerzel }: { modul: ModulEintrag; kuerzel: string }) {
  // Ein defektes Artefakt bleibt stehen, wird aber kein Verweis: Dahinter
  // wartet nichts, was sich öffnen ließe, und ein Klick, der auf einer
  // Fehlerseite endet, ist eine Auskunft, die man auch hier geben kann.
  if (modul.status === "fehler") {
    return (
      <div className={stil.kachelGestoert}>
        <ArtefaktZeichen id={modul.id} kuerzel={kuerzel} groesse="lg" />
        <span className={stil.name}>{modul.titel}</span>
        <Etikett ton="fehler">Fehler</Etikett>
        {/* Die Meldung des Gateways wörtlich. Eine eigene Formulierung
            darüber wäre die eine Zeile, die beim Suchen fehlt. */}
        <p className={stil.grund} role="alert">
          {modul.beschreibung || "Die Anwendung konnte nicht geladen werden."}
        </p>
      </div>
    );
  }

  return (
    <Link to={`/modul/${modul.id}`} className={stil.kachel}>
      <ArtefaktZeichen
        id={modul.id}
        kuerzel={kuerzel}
        groesse="lg"
        className={stil.kachelzeichen}
      />
      <span className={stil.name}>{modul.titel}</span>
    </Link>
  );
}

/** „Mittwoch, 23. Dezember" - ohne Jahr, das weiß jeder. */
function heute(): string {
  return new Date().toLocaleDateString("de-DE", {
    weekday: "long",
    day: "numeric",
    month: "long",
  });
}

/** Nach Tageszeit. Ohne Namen bleibt es bei der Grußformel allein. */
function begruessung(): string {
  const stunde = new Date().getHours();
  if (stunde < 5) return "Gute Nacht";
  if (stunde < 11) return "Guten Morgen";
  if (stunde < 18) return "Guten Tag";
  return "Guten Abend";
}

/** „Andreas Mütze" → „Andreas". Wer sich selbst begrüßt, tut das nicht mit
 *  dem Nachnamen. */
function vorname(name: string): string {
  return name.trim().split(/\s+/)[0] ?? name;
}
