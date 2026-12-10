import { useEffect, useState } from "react";

import { meldung } from "../../api/client";
import { Hinweis, Platzhalter } from "../../ui";
import * as api from "./api";
import stil from "./Bestellungen.module.css";
import { EingabeFenster } from "./EingabeFenster";
import { Kopf } from "./Kopf";
import { Taste, TasteVerweis } from "./Taste";

const FELDER: { id: keyof api.Zugangsdaten; wort: string }[] = [
  { id: "kundennummer", wort: "Kundennummer" },
  { id: "telefon", wort: "Telefon" },
  { id: "benutzername", wort: "Benutzername" },
  { id: "passwort", wort: "Passwort" },
  { id: "webadresse", wort: "Webadresse" },
  { id: "notiz", wort: "Notiz" },
];

/** Immer http(s): Aus dem Feld wird ein Verweis, und was darin steht, hat
 *  jemand eingetippt. */
const alsVerweis = (adresse: string) =>
  /^https?:\/\//i.test(adresse) ? adresse : `https://${adresse}`;

export function Zugang({
  verkaeufer,
  onZurueck,
  onGespeichert,
}: {
  verkaeufer: api.Verkaeufer;
  onZurueck: () => void;
  onGespeichert: () => Promise<unknown>;
}) {
  const [daten, setDaten] = useState<api.Zugangsdaten | null>(null);
  const [fehler, setFehler] = useState("");
  const [aendern, setAendern] = useState(false);
  const [kopiert, setKopiert] = useState("");

  useEffect(() => {
    const steuerung = new AbortController();
    api
      .ladeZugang(verkaeufer.id, steuerung.signal)
      .then(setDaten)
      .catch((e: unknown) => {
        if (!steuerung.signal.aborted) setFehler(meldung(e));
      });
    return () => steuerung.abort();
  }, [verkaeufer.id]);

  async function speichern(werte: Record<string, string>) {
    await api.speichereZugang(verkaeufer.id, werte as unknown as api.Zugangsdaten);
    setDaten(await api.ladeZugang(verkaeufer.id));
    await onGespeichert();
  }

  async function kopiere(feld: keyof api.Zugangsdaten, wert: string) {
    try {
      await navigator.clipboard.writeText(wert);
      setKopiert(feld);
    } catch {
      setFehler("Kopieren erlaubt dieser Browser hier nicht.");
    }
  }

  const gefuellt = daten ? FELDER.filter((f) => daten[f.id]) : [];

  return (
    <div className={stil.seite}>
      <Kopf titel="Zugangsdaten" unter={verkaeufer.name} onZurueck={onZurueck}>
        {gefuellt.length > 0 && <Taste onClick={() => setAendern(true)}>Ändern</Taste>}
      </Kopf>

      {fehler && (
        <Hinweis ton="fehler" dringend>
          {fehler}
        </Hinweis>
      )}
      {!fehler && !daten && (
        <div role="status" aria-label="Wird geladen">
          <Platzhalter hoehe="16rem" />
        </div>
      )}
      {daten && gefuellt.length === 0 && (
        <div className={stil.erstes}>
          <p>Hier ist noch nichts hinterlegt.</p>
          <Taste art="haupt" onClick={() => setAendern(true)}>
            Zugangsdaten eintragen
          </Taste>
        </div>
      )}
      {daten && gefuellt.length > 0 && (
        <dl className={stil.angaben}>
          {gefuellt.map((f) => (
            <div key={f.id} className={stil.angabezeile}>
              <dt className={stil.leise}>{f.wort}</dt>
              <dd>{daten[f.id]}</dd>
              {f.id === "webadresse" && (
                <TasteVerweis href={alsVerweis(daten.webadresse)}>Öffnen</TasteVerweis>
              )}
              {f.id !== "notiz" && (
                <Taste
                  aria-label={`${f.wort} kopieren`}
                  onClick={() => void kopiere(f.id, daten[f.id])}
                >
                  {kopiert === f.id ? "Kopiert" : "Kopieren"}
                </Taste>
              )}
            </div>
          ))}
        </dl>
      )}

      {aendern && daten && (
        <EingabeFenster
          titel={`Zugangsdaten ${verkaeufer.name}`}
          angaben={FELDER.map((f) => ({
            id: f.id,
            beschriftung: f.wort,
            wert: daten[f.id],
            hoechstens: f.id === "notiz" ? 2000 : 300,
            mehrzeilig: f.id === "notiz",
          }))}
          onSpeichern={speichern}
          schliessen={() => setAendern(false)}
        />
      )}
    </div>
  );
}
