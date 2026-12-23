import { type ReactNode, useEffect, useRef, useState } from "react";

import { Abschnitt, Hinweis, Knopf, Platzhalter, Tafel, useBestaetigung } from "../../ui";
import { DfbnetZugang } from "../gemeinsam/DfbnetZugang";
import { type ZugangStand, ladeZugang, loescheZugang, speichereZugang } from "./api";
import { meldung } from "../../api/client";

/**
 * Die Anmeldedaten, mit denen der Prüfdienst nach DFBnet geht.
 *
 * Das Passwort wird verschlüsselt abgelegt und kommt **nie** zurück — auch
 * nicht in dieses Formular. Wer es ändern will, tippt es neu; wer nur den
 * Benutzernamen sehen will, liest ihn oben.
 *
 * Fehlt der Schlüssel in der Umgebung, sagt die Karte das, bevor jemand
 * tippt. Gespeichert würde dann nämlich nichts.
 */
export function ZugangKarte({
  eingebettet = false,
  anspringen = false,
}: {
  eingebettet?: boolean;
  anspringen?: boolean;
} = {}) {
  const [stand, setStand] = useState<ZugangStand | null>(null);
  const [fehler, setFehler] = useState("");
  // Nach dem Entfernen beginnt das Formular von vorn - mit leerer Kennung.
  const [runde, setRunde] = useState(0);
  const [bestaetige, bestaetigung] = useBestaetigung();

  useEffect(() => {
    const controller = new AbortController();
    ladeZugang(controller.signal)
      .then(setStand)
      .catch((f: unknown) => {
        if (!controller.signal.aborted) setFehler(meldung(f));
      });
    return () => controller.abort();
  }, []);

  async function entfernen() {
    const ja = await bestaetige({
      titel: "DFBnet-Zugang löschen?",
      text: "Der Prüfdienst kann sich danach nicht mehr bei DFBnet anmelden.",
      ja: "Zugang löschen",
      gefaehrlich: true,
    });
    if (!ja) return;
    setFehler("");
    try {
      await loescheZugang();
      setStand(await ladeZugang());
      setRunde((r) => r + 1);
    } catch (f) {
      setFehler(meldung(f));
    }
  }

  if (stand === null && !fehler) {
    // Erst laden, dann tippen lassen. Vorher stand das Formular schon da, und
    // die Antwort des Servers setzte den Benutzernamen auf den gespeicherten
    // Wert zurück — bei einer frischen Installation also auf leer. Wer schnell
    // war, tippte seinen Namen ins Nichts und fand danach einen Knopf, der
    // sich nicht drücken ließ.
    return (
      <Huelle eingebettet={eingebettet} anspringen={anspringen}>
        <div role="status" aria-label="DFBnet-Zugang wird geladen">
          <Platzhalter breite="100%" hoehe="12rem" />
        </div>
      </Huelle>
    );
  }

  return (
    <Huelle eingebettet={eingebettet} anspringen={anspringen}>
      {bestaetigung}
      <DfbnetZugang
        key={runde}
        beschreibung="Damit meldet sich der Prüfdienst an, wenn du etwas anforderst oder zur Übertragung freigibst. Das Passwort wird verschlüsselt abgelegt und kommt nie wieder heraus — auch nicht in dieses Formular."
        vorFeldern={
          <>
            {stand !== null && !stand.schluessel_vorhanden && (
              <Hinweis ton="warnung" dringend>
                Es ist kein Schlüssel hinterlegt (<code>STAFFELPILOT_SCHLUESSEL</code>).
                Ohne ihn wird hier nichts gespeichert — lieber gar nicht als im Klartext.
              </Hinweis>
            )}
            {stand?.gespeichert && (
              <Hinweis ton="neutral">
                Hinterlegt für <strong>{stand.benutzer}</strong>.
              </Hinweis>
            )}
            {fehler && (
              <Hinweis ton="fehler" dringend>
                {fehler}
              </Hinweis>
            )}
          </>
        }
        kennung={stand?.benutzer ?? ""}
        passwortHinweis={
          stand?.gespeichert ? "Leer lassen ändert nichts am Passwort." : undefined
        }
        gesperrt={stand?.schluessel_vorhanden === false}
        knopf="Zugang hinterlegen"
        bestaetigen
        onSenden={async (benutzer, passwort) => {
          setFehler("");
          await speichereZugang(benutzer, passwort);
          // Den Benutzernamen im Feld lässt das Formular stehen: Dort steht,
          // was der Staffelleiter gerade getippt hat.
          setStand(await ladeZugang());
        }}
        weitere={
          stand?.gespeichert && (
            <Knopf auspraegung="leise" onClick={() => void entfernen()}>
              Entfernen
            </Knopf>
          )
        }
      />
    </Huelle>
  );
}

/**
 * Eigene Seite oder Abschnitt einer anderen. Seit dem 30.11.2026 steht
 * DFBnet-Zugang unter „Einstellungen“ -- die alte Adresse springt dorthin (`anspringen`).
 */
function Huelle({
  eingebettet,
  anspringen,
  children,
}: {
  eingebettet: boolean;
  anspringen: boolean;
  children: ReactNode;
}) {
  const ort = useRef<HTMLDivElement>(null);
  useEffect(() => {
    if (!anspringen) return;
    // Nachfassen: was darueber steht, laedt eigenstaendig und schiebt den
    // Abschnitt nach unten, nachdem er schon angesprungen war.
    const springen = () => ort.current?.scrollIntoView?.({ block: "start" });
    const zeiten = [0, 400, 1200, 2500].map((ms) => window.setTimeout(springen, ms));
    return () => zeiten.forEach((z) => window.clearTimeout(z));
  }, [anspringen]);
  if (!eingebettet) return <Tafel titel="DFBnet-Zugang">{children}</Tafel>;
  return (
    <div ref={ort} id="dfbnet-zugang">
      <Abschnitt titel="DFBnet-Zugang" regel>
        {children}
      </Abschnitt>
    </div>
  );
}
