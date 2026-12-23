import { useRef, useState } from "react";

import { Feld, Hinweis, Knopf, Marke, Regel } from "../ui";
import { useAnmeldung } from "./kontext";
import stil from "./Anmeldeformular.module.css";

interface Props {
  titel?: string;
  beschreibung?: string;
}

/**
 * Das Anmeldeformular.
 *
 * Eine Spalte auf dem nackten Grund, keine Karte: Eine Karte setzt einen
 * Rahmen um etwas, das sich von seiner Umgebung abheben soll - hier ist
 * aber nichts drumherum, von dem es sich abheben könnte. Übrig blieb ein
 * Kasten, der auf einer leeren Seite schwebte.
 *
 * Bewusst ohne „Konto anlegen": es gibt keinen Registrierungs-Endpunkt.
 * Konten legt jemand an, der ohnehin Zugriff auf die Maschine hat - ein
 * offenes Anmeldeformular wäre auf einem selbst gehosteten Dienst die erste
 * Tür, die jemand eintritt.
 */
export function Anmeldeformular({
  titel = "Anmelden",
  beschreibung = "Diese Installation zeigt nur, wofür du berechtigt bist.",
}: Props) {
  const { anmelden } = useAnmeldung();
  const [name, setName] = useState("");
  const [passwort, setPasswort] = useState("");
  const [fehler, setFehler] = useState("");
  const [laeuft, setLaeuft] = useState(false);
  // Erst nach dem ersten Absenden sagen die Felder, was fehlt - nicht schon
  // beim Öffnen der Seite, wo noch niemand etwas falsch gemacht hat.
  const [geprueft, setGeprueft] = useState(false);
  const nameRef = useRef<HTMLInputElement>(null);
  const passwortRef = useRef<HTMLInputElement>(null);

  const nameFehlt = name.trim() === "";
  const passwortFehlt = passwort === "";

  function absenden(ereignis: React.FormEvent) {
    ereignis.preventDefault();
    if (laeuft) return;
    if (nameFehlt || passwortFehlt) {
      setGeprueft(true);
      (nameFehlt ? nameRef : passwortRef).current?.focus();
      return;
    }
    void versuchen();
  }

  async function versuchen() {
    setFehler("");
    setLaeuft(true);
    try {
      await anmelden(name.trim(), passwort);
    } catch (problem) {
      setFehler(problem instanceof Error ? problem.message : "Anmeldung fehlgeschlagen");
      // Nur das Passwort leeren. Den Namen stehen zu lassen, spart bei einem
      // Tippfehler im Passwort das erneute Eintippen.
      setPasswort("");
      // Das geleerte Passwort ist keine Lücke, die der Benutzer gelassen hat:
      // die Meldung des Backends steht schon da, eine zweite am Feld nicht.
      setGeprueft(false);
    } finally {
      setLaeuft(false);
    }
  }

  return (
    <div className={stil.buehne}>
      <div className={stil.schein} aria-hidden="true" />

      <div className={stil.saeule}>
        <span className={stil.zeichen}>
          <Marke gross />
        </span>

        <h1 className={stil.titel}>{titel}</h1>
        <p className={stil.beschreibung}>{beschreibung}</p>

        <form className={stil.formular} onSubmit={absenden} noValidate>
          <Feld
            ref={nameRef}
            beschriftung="Benutzername"
            fehler={
              geprueft && nameFehlt ? "Bitte den Benutzernamen eintragen" : undefined
            }
            name="benutzername"
            autoComplete="username"
            autoCapitalize="none"
            spellCheck={false}
            required
            value={name}
            onChange={(e) => setName(e.target.value)}
          />

          <Feld
            ref={passwortRef}
            beschriftung="Passwort"
            fehler={
              geprueft && passwortFehlt ? "Bitte das Passwort eintragen" : undefined
            }
            name="passwort"
            type="password"
            autoComplete="current-password"
            required
            value={passwort}
            onChange={(e) => setPasswort(e.target.value)}
          />

          {fehler && (
            <Hinweis ton="fehler" dringend>
              {fehler}
            </Hinweis>
          )}

          <Knopf
            type="submit"
            auspraegung="primaer"
            className={stil.knopf}
            aria-disabled={laeuft || undefined}
          >
            {laeuft ? "Einen Moment …" : "Anmelden"}
          </Knopf>
        </form>

        <Regel kurz className={stil.trenner} />

        <p className={stil.fuss}>
          Kein Konto? Es gibt keine Selbstregistrierung. Konten legt der Betreiber dieser
          Installation an.
        </p>
        <p className={stil.fuss}>
          Passwort vergessen? Wer dir das Konto gegeben hat, setzt es zurück - du bekommst
          dann ein neues Startpasswort.
        </p>
      </div>
    </div>
  );
}
