import type { SechsSicht } from "../api";
import brett from "../Brettspiel.module.css";
import { FARBNAME, SYMBOL, anzahl } from "../karten/karten";
import { Karte } from "../karten/Karte";
import stil from "../karten/Karten.module.css";

function wer(p: number, sitz: number | null, namen: string[]) {
  return p === sitz ? "Du" : (namen[p - 1] ?? `Spieler ${p}`);
}

/** Spielpunkte, Augen und Stiche beider - was alle wissen dürfen. */
export function Sechsstand({
  sicht,
  sitz,
  namen,
}: {
  sicht: SechsSicht;
  sitz: number | null;
  namen: string[];
}) {
  return (
    <ul className={stil.zeile} aria-label="Stand">
      {[1, 2].map((p) => (
        <li key={p} className={stil.platz}>
          <strong>
            {wer(p, sitz, namen)}: {sicht.spielpunkte[p - 1]} von 7
          </strong>
          <span>
            {sicht.punkte[p - 1]} Augen, {sicht.stiche[p - 1]} Stiche
          </span>
        </li>
      ))}
    </ul>
  );
}

/** Talon mit offener Trumpfkarte, der laufende Stich, die letzte Meldung. */
export function Sechstisch({
  sicht,
  sitz,
  namen,
}: {
  sicht: SechsSicht;
  sitz: number | null;
  namen: string[];
}) {
  const meldung = sicht.meldungen.at(-1);
  const stich = sicht.stich.length ? sicht.stich : (sicht.letzter_stich ?? []);
  const alt = sicht.stich.length === 0 && stich.length > 0;
  return (
    <>
      <div className={stil.tisch}>
        <div className={stil.platz}>
          <span className={stil.zeile}>
            {sicht.talon > 0 && <Karte karte={null} groesse="lg" />}
            {sicht.trumpfkarte && <Karte karte={sicht.trumpfkarte} groesse="lg" />}
          </span>
          <span>
            Trumpf {SYMBOL[sicht.trumpf]} {FARBNAME[sicht.trumpf]}
            {sicht.talon > 0 ? ` - Talon ${anzahl(sicht.talon)}` : " - Talon zu"}
          </span>
        </div>
        <div
          className={stil.platz}
          role="group"
          aria-label={alt ? "Letzter Stich" : "Stich"}
        >
          <span className={stil.zeile}>
            {stich.map(([, k]) => (
              <Karte key={k} karte={k} groesse="lg" />
            ))}
          </span>
          <span>
            {alt && sicht.stichsieger !== null
              ? `Stich an ${wer(sicht.stichsieger, sitz, namen)}`
              : stich.length
                ? `${wer(stich[0]?.[0] ?? 1, sitz, namen)} spielt aus`
                : "Stich"}
          </span>
        </div>
      </div>
      {meldung && (
        <p className={brett.auftrag}>
          {wer(meldung[0], sitz, namen)} {meldung[0] === sitz ? "meldest" : "meldet"}{" "}
          {meldung[2]} in {FARBNAME[meldung[1]]}
        </p>
      )}
    </>
  );
}

/** Wer die Runde gewonnen hat und wie viele Spielpunkte das bringt. */
export function Rundenende({
  sicht,
  sitz,
  namen,
}: {
  sicht: SechsSicht;
  sitz: number | null;
  namen: string[];
}) {
  if (sicht.rundensieger === null) return null;
  const punkte = sicht.gewinn === 1 ? "1 Spielpunkt" : `${sicht.gewinn} Spielpunkte`;
  return (
    <p className={brett.auftrag} role="status">
      {sicht.rundensieger === sitz
        ? `Runde gewonnen: ${punkte}`
        : `${namen[sicht.rundensieger - 1]} gewinnt die Runde: ${punkte}`}
      {sicht.grund ? ` (${sicht.grund})` : ""}
    </p>
  );
}
