import { useEffect, useState } from "react";

import { Eingabe, Etikett, Karte, Knopf, Wahl } from "../../ui";
import type * as api from "./api";
import stil from "./IhkSeite.module.css";
import { note, punkte } from "./zeit";

/**
 * Was vom Abgleich gerade zu sehen ist. Liegt beim Prüfling und nicht im
 * Formular: Wer die Spalten in der Dokumentation ausblendet, will sie in der
 * Präsentation nicht wieder vorfinden.
 */
export interface AbgleichSicht {
  spalten: boolean;
  nurAbweichungen: boolean;
  setze: (neu: { spalten: boolean; nurAbweichungen: boolean }) => void;
}

/** Wie der andere gegenüber mir liegt: −1 heißt, er gab einen Punkt weniger. */
export function Abweichung({
  eigene,
  andere,
  geklaert,
}: {
  eigene: number | undefined;
  andere: number | undefined;
  geklaert: boolean;
}) {
  if (eigene === undefined || andere === undefined || eigene === andere) return null;
  const um = andere - eigene;
  const text = `Abweichung ${um > 0 ? "+" : "−"}${Math.abs(um)}`;
  return (
    <Etikett ton={geklaert ? "neutral" : "warnung"}>
      {geklaert ? `${text} · geklärt` : text}
    </Etikett>
  );
}

interface FeldProps {
  beschriftung: string;
  wert: number | undefined;
  /** false heißt: Das Backend hat abgelehnt, es steht noch der alte Wert. */
  onSetzen: (wert: number | null) => Promise<boolean>;
}

/** Eine Zelle der Spalten „Anderer Prüfer“ und „Endgültig“. */
function Punktauswahl({
  beschriftung,
  wert,
  optionen,
  leer,
  onSetzen,
}: FeldProps & { optionen: number[]; leer: string }) {
  const gespeichert = wert === undefined ? "" : String(wert);
  // Ein eigener Entwurf, weil nacheinander gespeichert wird: Ohne ihn spränge
  // die Auswahl zurück, bis ihre Anfrage an der Reihe war.
  const [entwurf, setEntwurf] = useState(gespeichert);
  useEffect(() => setEntwurf(gespeichert), [gespeichert]);

  async function waehle(neu: string) {
    setEntwurf(neu);
    if (!(await onSetzen(neu === "" ? null : Number(neu)))) setEntwurf(gespeichert);
  }

  return (
    <Wahl
      groesse="sm"
      className={stil.abgleichfeld}
      aria-label={beschriftung}
      value={entwurf}
      onChange={(e) => void waehle(e.target.value)}
    >
      <option value="">{leer}</option>
      {optionen.map((o) => (
        <option key={o} value={String(o)}>
          {o}
        </option>
      ))}
    </Wahl>
  );
}

/** Sind sich beide einig, braucht es keine endgültige Punktzahl. */
function einig(eigene: number | undefined, andere: number | undefined): string {
  return eigene !== undefined && eigene === andere ? `${eigene} (einig)` : "–";
}

/** Die zwei Spalten neben den eigenen Punkten eines Kriteriums. */
export function AbgleichZellen({
  label,
  optionen,
  eigene,
  andere,
  endgueltig,
  onAndere,
  onEndgueltig,
}: {
  label: string;
  optionen: number[];
  eigene: number | undefined;
  andere: number | undefined;
  endgueltig: number | undefined;
  onAndere: FeldProps["onSetzen"];
  onEndgueltig: FeldProps["onSetzen"];
}) {
  return (
    <div className={stil.abgleichzellen}>
      <Punktauswahl
        beschriftung={`${label}: anderer Prüfer`}
        wert={andere}
        optionen={optionen}
        leer="–"
        onSetzen={onAndere}
      />
      <Punktauswahl
        beschriftung={`${label}: endgültig`}
        wert={endgueltig}
        optionen={optionen}
        leer={einig(eigene, andere)}
        onSetzen={onEndgueltig}
      />
    </div>
  );
}

/** Die Spaltenköpfe einer Sektion, jeweils mit ihrer Summe. */
export function AbgleichKopf({
  eigene,
  andere,
  endgueltig,
}: {
  eigene: number | null;
  andere: number | null;
  endgueltig: number | null;
}) {
  const spalte = (wort: string, wert: number | null) => (
    <span>
      {wort}
      <br />
      {punkte(wert)} P
    </span>
  );
  return (
    <div className={stil.abgleichkopf}>
      {spalte("Meine", eigene)}
      <div className={stil.abgleichzellen}>
        {spalte("Anderer", andere)}
        {spalte("Endgültig", endgueltig)}
      </div>
    </div>
  );
}

function Punktzahl({
  wort,
  beschriftung,
  wert,
  max,
  platzhalter = "",
  onSetzen,
}: FeldProps & { wort: string; max: number; platzhalter?: string }) {
  const gespeichert = wert === undefined ? "" : String(wert);
  const [entwurf, setEntwurf] = useState(gespeichert);
  useEffect(() => setEntwurf(gespeichert), [gespeichert]);

  // Lehnt das Backend ab, bleibt die Eingabe stehen - sie lässt sich so
  // berichtigen, und die Meldung sagt, was daran nicht passt.
  function uebernehmen() {
    const neu = entwurf.trim();
    if (neu !== gespeichert) void onSetzen(neu === "" ? null : Number(neu));
  }

  return (
    <label className={stil.auswahlgruppe}>
      <span className={stil.beschriftung}>{wort}</span>
      <Eingabe
        breite="zahl"
        groesse="sm"
        type="number"
        inputMode="numeric"
        aria-label={beschriftung}
        min={0}
        max={max}
        placeholder={platzhalter}
        value={entwurf}
        onChange={(e) => setEntwurf(e.target.value)}
        onBlur={uebernehmen}
        onKeyDown={(e) => e.key === "Enter" && uebernehmen()}
      />
    </label>
  );
}

/** Dasselbe für eine Sektion der Präsentation - bis 45 Punkte, also getippt. */
export function SektionsAbgleich({
  sektion,
  eigene,
  andere,
  endgueltig,
  onAndere,
  onEndgueltig,
}: {
  sektion: api.Sektion;
  eigene: number | undefined;
  andere: number | undefined;
  endgueltig: number | undefined;
  onAndere: FeldProps["onSetzen"];
  onEndgueltig: FeldProps["onSetzen"];
}) {
  return (
    <div className={stil.zeilenformular}>
      <Punktzahl
        wort="Anderer Prüfer"
        beschriftung={`${sektion.label}: anderer Prüfer`}
        wert={andere}
        max={sektion.max}
        onSetzen={onAndere}
      />
      <Punktzahl
        wort="Endgültig"
        beschriftung={`${sektion.label}: endgültig`}
        wert={endgueltig}
        max={sektion.max}
        platzhalter={eigene !== undefined && eigene === andere ? String(eigene) : ""}
        onSetzen={onEndgueltig}
      />
      <Abweichung eigene={eigene} andere={andere} geklaert={endgueltig !== undefined} />
    </div>
  );
}

function abweichungssatz(abgleich: api.Abgleich): string {
  const alle = abgleich.abweichend.length;
  const offen = abgleich.offen.length;
  if (alle === 0) return "Bisher keine Abweichung.";
  const wort = alle === 1 ? "Abweichung" : "Abweichungen";
  return offen === 0
    ? `${alle} ${wort}, alle geklärt.`
    : `${alle} ${wort}, davon ${offen} noch offen.`;
}

/** Die drei Ergebnisse nebeneinander - und der Weg zu dem, was abweicht. */
export function AbgleichKarte({
  titel,
  anzahl,
  gilt,
  abgleich,
  sicht,
}: {
  titel: string;
  /** Zahl der bewertbaren Zeilen dieses Teils. */
  anzahl: number;
  gilt: api.TeilErgebnis;
  abgleich: api.Abgleich;
  sicht: AbgleichSicht;
}) {
  const zeilen = [
    { wort: "Meine", ergebnis: abgleich.eigene },
    { wort: "Anderer Prüfer", ergebnis: abgleich.andere },
    { wort: "Endgültig", ergebnis: gilt },
  ];
  const { spalten, nurAbweichungen } = sicht;

  return (
    <Karte>
      <section aria-label="Abgleich" className={stil.sektion}>
        <div className={stil.summe}>
          <h3 className={stil.sektionstitel}>Abgleich</h3>
          <span className={stil.summeaktion}>
            <Knopf
              groesse="sm"
              auspraegung="leise"
              onClick={() => sicht.setze({ spalten: !spalten, nurAbweichungen: false })}
            >
              {spalten ? "Spalten ausblenden" : "Spalten einblenden"}
            </Knopf>
          </span>
        </div>
        {spalten && (
          <>
            <table className={stil.abgleichtabelle} aria-label={`Abgleich ${titel}`}>
              <thead>
                <tr>
                  <td />
                  <th scope="col">Punkte</th>
                  <th scope="col">Note</th>
                  <th scope="col">Bewertet</th>
                </tr>
              </thead>
              <tbody>
                {zeilen.map(({ wort, ergebnis }) => (
                  <tr key={wort}>
                    <th scope="row">{wort}</th>
                    <td>{punkte(ergebnis.gesamt)} P</td>
                    <td>{note(ergebnis.note)}</td>
                    <td>
                      {anzahl - ergebnis.fehlend.length} von {anzahl}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
            <p className={stil.leise}>
              {abweichungssatz(abgleich)} Ohne endgültige Punktzahl zählt deine.
            </p>
            {(abgleich.abweichend.length > 0 || nurAbweichungen) && (
              <div className={stil.knopfreihe}>
                <Knopf
                  groesse="sm"
                  onClick={() =>
                    sicht.setze({ spalten, nurAbweichungen: !nurAbweichungen })
                  }
                >
                  {nurAbweichungen ? "Alles zeigen" : "Nur Abweichungen"}
                </Knopf>
              </div>
            )}
          </>
        )}
      </section>
    </Karte>
  );
}
