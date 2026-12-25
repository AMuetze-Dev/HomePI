import { type FormEvent, type ReactNode, useState } from "react";

import { meldung } from "../../api/client";
import { Feld, Hinweis, Karte, Knopf, Knopfzeile } from "../../ui";
import stil from "./DfbnetZugang.module.css";

interface Props {
  /** Fehlt, wenn ein Abschnitt darüber schon „DFBnet-Zugang" sagt. */
  titel?: string;
  /** Wozu die Kennung dient und dass nur gelesen wird - je Artefakt ein Satz. */
  beschreibung: ReactNode;
  /** Was vor den Feldern stehen muss: fehlender Schlüssel, wer hinterlegt ist. */
  vorFeldern?: ReactNode;
  /** Vorbelegt beim Ändern. Das Passwort kommt nie zurück. */
  kennung?: string;
  passwortHinweis?: string | undefined;
  /** Gesperrt, solange Speichern nichts bewirken würde. */
  gesperrt?: boolean;
  knopf: string;
  /** Wirft bei Ablehnung; die Meldung erscheint wörtlich. */
  onSenden: (benutzer: string, passwort: string) => Promise<void>;
  onAbbrechen?: (() => void) | undefined;
  /** Weitere Knöpfe hinter dem Absenden, etwa „Entfernen". */
  weitere?: ReactNode;
  /** Nach dem Speichern bestätigen - nur, wo das Formular danach stehen bleibt. */
  bestaetigen?: boolean;
}

/**
 * Die Anmeldung bei DFBnet - eine für Schiri-Quittung, Spielrechtsprüfung und
 * StaffelPilot. Bis hierher hatte jedes Artefakt seine eigene Maske mit
 * eigenen Wörtern („Benutzerkennung", „DFBnet-Benutzername") und eigener
 * Knopfreihe.
 *
 * Die Felder verlangen ausdrücklich KEIN Ausfüllen aus dem Passwortspeicher:
 * Der Browser böte sonst die Anmeldung an HomePI an, und die gehört nicht
 * nach DFBnet.
 */
export function DfbnetZugang({
  titel,
  beschreibung,
  vorFeldern,
  kennung = "",
  passwortHinweis,
  gesperrt = false,
  knopf,
  onSenden,
  onAbbrechen,
  weitere,
  bestaetigen = false,
}: Props) {
  const [benutzer, setBenutzer] = useState(kennung);
  const [passwort, setPasswort] = useState("");
  const [fehler, setFehler] = useState("");
  const [sendet, setSendet] = useState(false);
  const [gespeichert, setGespeichert] = useState(false);

  async function absenden(e: FormEvent) {
    e.preventDefault();
    if (sendet) return;
    setFehler("");
    setGespeichert(false);
    setSendet(true);
    try {
      await onSenden(benutzer.trim(), passwort);
      // Was im Feld stünde, wäre ab jetzt eine Kopie von etwas, das
      // nirgends mehr im Klartext liegt.
      setPasswort("");
      setGespeichert(true);
    } catch (f) {
      setFehler(meldung(f));
    } finally {
      setSendet(false);
    }
  }

  return (
    <Karte>
      <form className={stil.formular} onSubmit={(e) => void absenden(e)}>
        <div className={stil.kopf}>
          {titel && <h2 className={stil.titel}>{titel}</h2>}
          <p className={stil.beschreibung}>{beschreibung}</p>
        </div>
        {vorFeldern}
        {fehler && (
          <Hinweis ton="fehler" dringend>
            {fehler}
          </Hinweis>
        )}
        <Feld
          beschriftung="Benutzerkennung"
          autoComplete="off"
          value={benutzer}
          onChange={(e) => {
            setBenutzer(e.target.value);
            setGespeichert(false);
          }}
          required
        />
        <Feld
          beschriftung="Passwort"
          type="password"
          autoComplete="new-password"
          hinweis={passwortHinweis}
          value={passwort}
          onChange={(e) => {
            setPasswort(e.target.value);
            setGespeichert(false);
          }}
          required
        />
        {bestaetigen && gespeichert && !fehler && (
          <Hinweis ton="neutral">Zugang hinterlegt.</Hinweis>
        )}
        <Knopfzeile>
          <Knopf
            type="submit"
            auspraegung="primaer"
            disabled={sendet || gesperrt || !benutzer.trim() || !passwort}
          >
            {sendet ? "Wird gespeichert …" : knopf}
          </Knopf>
          {onAbbrechen && (
            <Knopf auspraegung="leise" onClick={onAbbrechen} disabled={sendet}>
              Abbrechen
            </Knopf>
          )}
          {weitere}
        </Knopfzeile>
      </form>
    </Karte>
  );
}
